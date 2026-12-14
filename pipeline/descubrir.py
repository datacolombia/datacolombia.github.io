"""Descubrimiento automático de temas en todo el catálogo de datos.gov.co (≈8.500 conjuntos).

1. Recorre el catálogo con la API de descubrimiento de Socrata (más vistos del mes y más recientes)
   y las búsquedas fijas de config/temas.json.
2. Descarta lo administrativo (inventarios, activos de información…), lo desactualizado y lo que no tiene fecha.
3. Puntúa por frescura, interés del tema, popularidad y estructura (fecha + categorías + números).
4. Perfila los mejores con consultas agregadas automáticas: serie mensual de 25 meses, variación
   interanual de los últimos 3 meses cerrados, mes atípico y principal categoría.
   Bases anuales (desde el 14 dic. 2026): si no hay columna de fecha pero sí una de año (año, anio,
   vigencia, periodo) y el conjunto llegó por una búsqueda fija o es de una categoría de
   temas["categorias_anuales"], entra con frescura temas["frescura_maxima_dias_anual"] y se perfila
   con serie anual (filas por año, variación del último año completo frente al anterior).
5. Escribe datos/_candidatos.json (ranking con señales) y datos/descubrimiento/<id>.json (series).
"""
import datetime as dt, json, math, os, re, statistics, sys, time, urllib.parse, urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
CAT = "https://api.us.socrata.com/api/catalog/v1"
DOM = "www.datos.gov.co"
HOY = dt.datetime.now(dt.timezone.utc)


def get(url, timeout=90, intentos=2):
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "datacolombia-pipeline", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            if i == intentos - 1:
                raise
            time.sleep(8)


def catalogo(_max=1000, **kw):
    params = {"domains": DOM, "search_context": DOM, "limit": 100, **kw}
    out, offset = [], 0
    while True:
        params["offset"] = offset
        j = get(CAT + "?" + urllib.parse.urlencode(params))
        if "results" not in j:
            print("respuesta inesperada del catálogo:", str(j)[:300])
        out += j.get("results", [])
        offset += 100
        if offset >= min(j.get("resultSetSize", 0), _max) or not j.get("results"):
            break
    return out


def norm(s):
    return (s or "").lower()


RE_ANIO = re.compile(r"^(a[ñn_]o|anio|ano|vigencia|periodo|year)(_|$)|(^|_)(a[ñn_]o|anio|vigencia)$")  # Socrata escribe «Año» como a_o


def columnas_anio(tipos):
    return [c for c, t in tipos.items() if t in ("number", "Number", "text", "Text") and RE_ANIO.search(c.lower())
            and not re.search(r"nacim|edad|ingreso|graduac|fundac|creaci", c.lower())]


def puntuar(x, temas):
    r = x["resource"]; cl = x.get("classification", {})
    nombre = norm(r.get("name")); desc = norm(r.get("description"))
    texto = nombre + " " + desc + " " + " ".join(cl.get("domain_tags") or [])
    if any(p in nombre for p in temas["palabras_descarte"]):
        return None, "administrativo"
    tipos = dict(zip(r.get("columns_field_name") or [], r.get("columns_datatype") or []))
    fechas = [c for c, t in tipos.items() if t in ("calendar_date", "Calendar date", "date")]
    cat = cl.get("domain_category") or ""
    anual, anios = False, []
    if not fechas:
        anios = columnas_anio(tipos)
        if anios and (x.get("_busqueda") or cat in temas.get("categorias_anuales", [])):
            anual = True
        else:
            return None, "sin columna de fecha"
    upd = r.get("data_updated_at") or r.get("updatedAt")
    try:
        dias = (HOY - dt.datetime.fromisoformat(upd.replace("Z", "+00:00"))).days
    except Exception:  # noqa: BLE001
        return None, "sin fecha de actualización"
    limite = temas.get("frescura_maxima_dias_anual", 400) if anual else temas["frescura_maxima_dias"]
    if dias > limite:
        return None, f"desactualizado ({dias} días)"
    vistas = (r.get("page_views") or {}).get("page_views_last_month", 0) or 0
    p = 1.0
    p *= temas["categorias"].get(cat, 0.9)
    for k, w in temas["palabras_interes"].items():
        if k in texto:
            p *= w
    p *= 1 + math.log10(1 + vistas) / 3
    p *= 1.3 if dias <= 14 else (1.1 if dias <= 35 else 0.9)
    n_txt = sum(1 for t in tipos.values() if t in ("text", "Text"))
    n_num = sum(1 for t in tipos.values() if t in ("number", "Number", "money"))
    p *= 1.1 if (n_txt >= 2 and n_num >= 1) else 1.0
    info = {"dias_desde_actualizacion": dias, "vistas_mes": vistas, "categoria": cat, "fechas": fechas, "tipos": tipos}
    if anual:
        info.update({"anual": True, "anios": anios})
    return round(p, 3), info


def elegir_fecha(fechas):
    orden = ["hecho", "ocurr", "suces", "firma", "publicac", "registro", "fecha_corte", "corte", "inicio", "fecha"]
    for k in orden:
        for f in fechas:
            if k in f:
                return f
    return fechas[0]


def elegir_categoria(tipos):
    orden = ["departamento", "municipio", "ciudad", "sexo", "genero", "tipo", "modalidad", "clase", "categoria", "estado", "entidad"]
    txt = [c for c, t in tipos.items() if t in ("text", "Text")]
    for k in orden:
        for c in txt:
            if k in c and "codigo" not in c and "nit" not in c and "id_" not in c:
                return c
    return None


def soql(ds, **p):
    return get(f"https://{DOM}/resource/{ds}.json?" + urllib.parse.urlencode({k: str(v) for k, v in p.items()}), timeout=120)


def a_anio(v):
    m = re.match(r"\s*(\d{4})", str(v or ""))
    return int(m.group(1)) if m else None


def perfilar_anual(ds, info):
    """Bases sin fecha pero con columna de año: filas por año y variación del último año completo."""
    a = sorted(info["anios"], key=lambda c: (0 if re.match(r"^a[ñn_]o|^anio", c.lower()) else 1, len(c)))[0]
    filas = soql(ds, **{"$select": f"{a} as anio, count(*) as n", "$group": "anio", "$order": "anio", "$limit": 200})
    s, crudo = {}, {}
    for r in filas:
        y = a_anio(r.get("anio"))
        if y and 1990 <= y <= HOY.year:
            s[y] = s.get(y, 0) + int(float(r["n"]))
            crudo.setdefault(y, r.get("anio"))
    out = {"columna_anio": a, "serie_anual": {str(y): s[y] for y in sorted(s)}}
    anios = sorted(s)
    if anios:
        out["ultimo_anio"] = anios[-1]
    cerrados = [y for y in anios if y < HOY.year]
    if len(cerrados) >= 2 and s[cerrados[-2]] > 0:
        out["variacion_ultimo_anio"] = round((s[cerrados[-1]] / s[cerrados[-2]] - 1) * 100, 1)
        out["periodo_variacion"] = f"{cerrados[-1]} vs {cerrados[-2]}"
    if len(anios) >= 4:
        vals = [s[y] for y in anios]
        if statistics.pstdev(vals) > 0:
            mu, sd = statistics.mean(vals), statistics.pstdev(vals)
            z = max(((s[y] - mu) / sd, y) for y in anios)
            out["anio_atipico"] = {"anio": z[1], "z": round(z[0], 2)}
    c = elegir_categoria(info["tipos"])
    if c and anios:
        v = crudo[anios[-1]]
        cond = f"{a} = {v}" if info["tipos"].get(a) in ("number", "Number") else f"{a} = '{v}'"
        top = soql(ds, **{"$select": f"{c} as cat, count(*) as n", "$where": cond, "$group": "cat", "$order": "n desc", "$limit": 8})
        out["categoria"] = c
        out["top_ultimo_anio"] = [[r.get("cat"), int(float(r["n"]))] for r in top]
    total = soql(ds, **{"$select": "count(*) as n"})
    out["filas_total"] = int(float(total[0]["n"])) if total else None
    return out


def perfilar(ds, info):
    if info.get("anual"):
        return perfilar_anual(ds, info)
    f = elegir_fecha(info["fechas"])
    desde = (HOY.replace(day=1) - dt.timedelta(days=760)).strftime("%Y-%m-01T00:00:00")
    hasta = (HOY + dt.timedelta(days=1)).strftime("%Y-%m-%dT00:00:00")
    serie = soql(ds, **{"$select": f"date_trunc_ym({f}) as mes, count(*) as n", "$where": f"{f} >= '{desde}' and {f} < '{hasta}'",
                        "$group": "mes", "$order": "mes", "$limit": 100})
    s = {r["mes"][:7]: int(float(r["n"])) for r in serie if r.get("mes")}
    out = {"columna_fecha": f, "serie_mensual": s}
    meses = sorted(s)
    if len(meses) >= 15:
        cerrados = [m for m in meses if m < HOY.strftime("%Y-%m")][-3:]
        prev = [f"{int(m[:4]) - 1}{m[4:]}" for m in cerrados]
        a, b = sum(s.get(m, 0) for m in cerrados), sum(s.get(m, 0) for m in prev)
        if b > 0:
            out["variacion_interanual_3m"] = round((a / b - 1) * 100, 1)
            out["periodo_variacion"] = f"{cerrados[0]}…{cerrados[-1]} vs {prev[0]}…{prev[-1]}"
        vals = [s[m] for m in meses[:-1]]
        if len(vals) >= 6 and statistics.pstdev(vals) > 0:
            mu, sd = statistics.mean(vals), statistics.pstdev(vals)
            z = max(((s[m] - mu) / sd, m) for m in meses[:-1])
            out["mes_atipico"] = {"mes": z[1], "z": round(z[0], 2)}
        ult = meses[-1]
        mismo = f"{int(ult[:4]) - 1}{ult[4:]}"
        if s.get(mismo):
            out["ultimo_mes_vs_anio_anterior_pct"] = round((s[ult] / s[mismo] - 1) * 100, 1)
            out["ultimo_mes_posible_preliminar"] = s[ult] < 0.7 * s[mismo]
    c = elegir_categoria(info["tipos"])
    if c:
        hace12 = (HOY - dt.timedelta(days=365)).strftime("%Y-%m-%dT00:00:00")
        top = soql(ds, **{"$select": f"{c} as cat, count(*) as n", "$where": f"{f} >= '{hace12}'", "$group": "cat", "$order": "n desc", "$limit": 8})
        out["categoria"] = c
        out["top_12_meses"] = [[r.get("cat"), int(float(r["n"]))] for r in top]
    total = soql(ds, **{"$select": "count(*) as n"})
    out["filas_total"] = int(float(total[0]["n"])) if total else None
    return out


def main():
    temas = json.load(open(os.path.join(RAIZ, "config", "temas.json")))
    catal = {c["id"] for c in json.load(open(os.path.join(RAIZ, "config", "catalogo.json")))}
    vistos = {}
    for orden in ("page_views_last_month", "updatedAt"):
        for x in catalogo(only="dataset", order=orden, _max=1000):
            vistos[x["resource"]["id"]] = x
        print(f"catálogo por {orden}: {len(vistos)} acumulados")
    for q in temas["busquedas"]:
        for x in catalogo(q=q, _max=100):
            if x["resource"].get("type") in ("dataset", "filter"):
                x["_busqueda"] = q
                vistos[x["resource"]["id"]] = x
    print(f"total revisados: {len(vistos)}")
    puntuados, descartes = [], {}
    for ds, x in vistos.items():
        p, info = puntuar(x, temas)
        if p is None:
            descartes[info.split(" (")[0]] = descartes.get(info.split(" (")[0], 0) + 1
            continue
        if x.get("_busqueda"):
            p *= 1.15
        r = x["resource"]
        puntuados.append({"id": ds, "nombre": r.get("name"), "entidad": r.get("attribution"), "puntaje": p,
                          "en_catalogo": ds in catal, "busqueda": x.get("_busqueda"), "url": f"https://{DOM}/d/{ds}",
                          "descripcion": (r.get("description") or "")[:300], **{k: v for k, v in info.items() if k not in ("tipos", "anios")}, "_tipos": info["tipos"], "_anios": info.get("anios", [])})
    puntuados.sort(key=lambda d: -d["puntaje"])
    # diversidad: máximo 4 por familia (búsqueda o tema de contratación) y 5 por categoría
    def familia(c):
        n = norm(c["nombre"])
        if "secop" in n or "contrat" in n or "proceso" in n:
            return "contratación"
        return c.get("busqueda") or c.get("categoria") or "otra"
    elegidos, por_fam, por_cat = [], {}, {}
    for c in puntuados:
        f, k = familia(c), c.get("categoria") or "otra"
        if por_fam.get(f, 0) >= 4 or por_cat.get(k, 0) >= 5:
            continue
        por_fam[f] = por_fam.get(f, 0) + 1; por_cat[k] = por_cat.get(k, 0) + 1
        c["familia"] = f
        elegidos.append(c)
        if len(elegidos) >= temas["candidatos_a_perfilar"]:
            break
    resto = [c for c in puntuados if c not in elegidos]
    puntuados = elegidos + resto
    os.makedirs(os.path.join(RAIZ, "datos", "descubrimiento"), exist_ok=True)
    perfilados = []
    for c in puntuados[: temas["candidatos_a_perfilar"]]:
        try:
            prof = perfilar(c["id"], {"fechas": c["fechas"], "tipos": c["_tipos"], "anual": c.get("anual", False), "anios": c.get("_anios", [])})
            json.dump({**{k: v for k, v in c.items() if k != "_tipos"}, "columnas": c["_tipos"], "perfil": prof, "extraido": HOY.isoformat()},
                      open(os.path.join(RAIZ, "datos", "descubrimiento", c["id"] + ".json"), "w"), ensure_ascii=False, indent=1)
            if c.get("anual"):
                señal = abs(prof.get("variacion_ultimo_anio") or 0) / 10 + max(0, (prof.get("anio_atipico") or {}).get("z", 0) - 1.5)
                c["perfil"] = {k: v for k, v in prof.items() if k != "serie_anual"}
                c["anios_con_datos"] = len(prof["serie_anual"])
                suficiente = c["anios_con_datos"] >= 3 and (prof.get("ultimo_anio") or 0) >= HOY.year - 2
            else:
                señal = abs(prof.get("variacion_interanual_3m") or 0) / 10 + max(0, (prof.get("mes_atipico") or {}).get("z", 0) - 1.5)
                c["perfil"] = {k: v for k, v in prof.items() if k != "serie_mensual"}
                c["meses_con_datos"] = len(prof["serie_mensual"])
                suficiente = c["meses_con_datos"] >= 12
            c["señal"] = round(señal, 2)
            c["puntaje_final"] = round(c["puntaje"] * (1 + señal / 3) * (1 if suficiente else 0.6), 3)
            perfilados.append(c)
            print(f"  ok {c['id']} {c['nombre'][:60]} señal {c['señal']}")
        except Exception as e:  # noqa: BLE001
            print(f"  no se pudo perfilar {c['id']}: {e}")
    perfilados.sort(key=lambda d: -d["puntaje_final"])
    for c in perfilados:  # orientación para el guion
        p = c.get("perfil", {})
        notas = []
        if p.get("ultimo_mes_posible_preliminar"):
            notas.append("último mes probablemente preliminar: usar meses cerrados")
        if c.get("familia") == "contratación":
            notas.append("contratación pública: estacionalidad fuerte (enero y ley de garantías); comparar mismo periodo y valores en pesos corrientes")
        if c.get("anual"):
            notas.append(f"base anual (columna {p.get('columna_anio')}, último año {p.get('ultimo_anio')}): sin datos recientes; usar \"datos_recientes\": false, comparar años completos y verificar qué cuenta cada fila (puede ser un registro ya agregado)")
        elif c.get("meses_con_datos", 0) < 13:
            notas.append("serie corta: sin comparación interanual")
        c["notas"] = notas
    for c in perfilados + puntuados:
        c.pop("_tipos", None); c.pop("_anios", None)
    json.dump({"generado": HOY.isoformat(), "revisados": len(vistos), "descartes": descartes,
               "candidatos": perfilados, "otros_relevantes_sin_perfilar": puntuados[temas["candidatos_a_perfilar"]: temas["candidatos_a_perfilar"] + 40]},
              open(os.path.join(RAIZ, "datos", "_candidatos.json"), "w"), ensure_ascii=False, indent=1)
    print(f"candidatos perfilados: {len(perfilados)}; descartes: {descartes}")


if __name__ == "__main__":
    main()
