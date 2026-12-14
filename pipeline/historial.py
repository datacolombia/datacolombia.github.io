"""Historial de videos y reglas contra repeticiones.

Reglas (ventanas en días, contadas desde la fecha de publicación prevista):
- mismo conjunto de datos: no antes de 7 días;
- mismo conjunto + mismo enfoque: no antes de 30 días;
- mismo tema + mismo territorio: aviso si es antes de 14 días;
- mismo hallazgo (cifra principal) del mismo conjunto: no antes de 90 días.

Uso:
  python pipeline/historial.py revisar DC-014          # revisa un episodio contra el historial
  python pipeline/historial.py plan plan/2026-W49.json  # revisa un plan semanal completo
  python pipeline/historial.py pieza 2026-12-03         # qué pieza toca ese día (video o carrusel)
  python pipeline/historial.py registrar DC-014 [estado]
"""
import datetime as dt, json, os, re, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA = os.path.join(RAIZ, "estado", "historial.json")
ENFOQUES = {
    "interanual": "mismo periodo frente al año anterior",
    "serie_historica": "evolución de varios años",
    "ultima_semana": "última semana cerrada (o los días más recientes publicados)",
    "ultimo_mes": "último mes publicado",
    "dia_semana": "distribución por día de la semana u hora",
    "territorio_ranking": "ranking de departamentos, municipios o ciudades",
    "territorio_serie": "evolución de un territorio concreto",
    "por_sexo": "diferencias por sexo",
    "por_edad": "diferencias por edad o grupo etario",
    "modalidad": "por modalidad, arma, tipo o categoría",
    "cruce": "razón o comparación entre dos bases",
    "clima_mensual": "balance mensual del clima",
    "evento": "evento puntual (sismo, emergencia)",
    "proporcion": "una cifra puesta en proporción (por cada 100.000, por día)",
    "contratacion": "montos, modalidades o proveedores de contratación pública",
}
FORMATOS = {
    "A": "Cifra protagonista: gráfica, cifra, cifra, frase",
    "B": "Recorrido en el tiempo: un plano por una línea 3D con paradas (fase 2)",
    "C": "Cuenta regresiva: del 5 al 1 (fase 2)",
    "D": "Recorrido por el mapa: vuelo o zoom sobre el mapa 3D (fase 2)",
    "E": "Antes y ahora: pantalla dividida (tarjeta comparar)",
    "F": "Escala humana: pictograma o «uno cada X» (pictograma, frecuencia)",
    "G": "Tres datos: lista 1-2-3 con cortes secos (tarjetas item)",
    "H": "Patrón en el calendario: histograma 3D con foco",
}
FASE2 = {"B", "C", "D"}
# Desde el 2 dic. 2026 todos los reels abren con la portada (config.video.portada_siempre): la apertura ya no es un rasgo que varíe.
RASGOS = ["formato", "grafica", "duracion", "escenas", "fondo", "camara", "sonido"]
APERTURAS = {"portada", "cifra", "frase", "movimiento"}
SONIDOS = {"pad", "pulso", "piano"}


def franja_duracion(seg):
    return "corta" if seg <= 18.5 else ("larga" if seg >= 25.5 else "media")


def franja_escenas(n):
    return "plano" if n <= 1 else ("pocas" if n <= 3 else "cortes")


def huella_de(g, datos=None, duracion=None):
    """Los 8 rasgos de un video (o de un día del plan). Lo declarado en el guion/plan manda; lo demás se calcula."""
    h = dict(g.get("huella") or {})
    graf = g.get("graficas") or []
    h.setdefault("formato", g.get("formato"))
    h.setdefault("grafica", graf[0]["tipo"] if graf else None)
    h.setdefault("apertura", g.get("apertura", "portada"))
    if duracion:
        h["duracion"] = franja_duracion(duracion)
    h.setdefault("duracion", g.get("duracion"))
    n = len(g.get("escenas") or graf or [])
    h.setdefault("escenas", franja_escenas(n) if n else None)
    if not h.get("fondo") and datos:
        fondos = [t.get("fondo", "marfil") for t in datos.get("tarjetas", [])]
        h["fondo"] = max(set(fondos), key=fondos.count) if fondos else None
    h.setdefault("fondo", g.get("fondo"))
    h.setdefault("camara", g.get("camara") or ("recorrido" if h.get("escenas") == "plano" else ("cortes" if g.get("transicion") == "corte" or h.get("escenas") == "cortes" else "fija")))
    h.setdefault("sonido", g.get("sonido", "pad"))
    return h


def revisar_huella(item, previos):
    """Reglas 1–3 frente a los 3 videos anteriores (los más recientes primero). La regla 8 (urgente) las salta."""
    err = []
    if item.get("urgente"):
        return err
    h = huella_de(item)
    for k in ("formato", "sonido"):
        if not h.get(k):
            err.append(f"falta el rasgo «{k}» (formato y sonido van en el guion/plan)")
    if h.get("formato") and h["formato"] not in FORMATOS:
        err.append(f"formato «{h['formato']}» no existe (A–H)")
    if h.get("apertura") and h["apertura"] not in APERTURAS:
        err.append(f"apertura «{h['apertura']}» no válida: {', '.join(sorted(APERTURAS))}")
    if h.get("sonido") and h["sonido"] not in SONIDOS:
        err.append(f"sonido «{h['sonido']}» no válido: {', '.join(sorted(SONIDOS))}")
    prev = [huella_de(v) for v in previos[:3] if v.get("huella") or v.get("formato")]
    if not prev:
        return err
    if h.get("formato") in [p.get("formato") for p in prev[:2]]:
        err.append(f"el formato {h['formato']} repite uno de los 2 videos anteriores")
    for k in ("grafica", "fondo"):
        if h.get(k) and h.get(k) == prev[0].get(k):
            err.append(f"«{k}» = {h[k]} igual que el video anterior")
    dif = lambda a, b: sum(1 for k in RASGOS if a.get(k) != b.get(k))
    if dif(h, prev[0]) < 4:
        err.append(f"difiere en {dif(h, prev[0])} de {len(RASGOS)} rasgos del video anterior (mínimo 4)")
    for p in prev[1:3]:
        if dif(h, p) < 3:
            err.append(f"difiere en {dif(h, p)} de {len(RASGOS)} rasgos de un video reciente (mínimo 3)")
    return err


def publicados_antes(fecha, videos, excluir=None):
    """Videos (no cancelados ni de prueba sin publicar) anteriores a la fecha, del más reciente al más antiguo."""
    vs = [v for v in videos if v.get("codigo") != excluir and v.get("estado") != "cancelado" and v.get("publicado") is not False
          and str(v.get("fecha")) < str(fecha)[:10] + "~"]
    return sorted(vs, key=lambda v: (str(v.get("fecha")), v.get("codigo")), reverse=True)


VENTANAS = {"dataset": 7, "dataset_enfoque": 30, "tema_territorio": 14, "hallazgo": 90}


def cargar():
    return json.load(open(RUTA)) if os.path.exists(RUTA) else {"videos": []}


def _fecha(x):
    return dt.date.fromisoformat(str(x)[:10])


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def datasets_de(g):
    return sorted({f.get("dataset") for f in g.get("fuentes", []) if f.get("dataset")} | set(g.get("datasets", [])))


def revisar(item, videos, excluir=None):
    """item: dict con codigo, fecha (o publicar_en), datasets/fuentes, enfoque, tema, territorio, hallazgo."""
    err, avis = [], []
    f0 = _fecha(item.get("fecha") or item.get("publicar_en"))
    ds = set(datasets_de(item))
    enf = item.get("enfoque")
    if enf not in ENFOQUES:
        err.append(f"enfoque «{enf}» no válido; usa uno de: {', '.join(ENFOQUES)}")
    hall = _norm(item.get("hallazgo") or (item.get("portada") or {}).get("hallazgo_num"))
    for v in videos:
        if v.get("codigo") in (item.get("codigo"), excluir) or v.get("estado") in ("cancelado", "prueba"):
            continue
        if v.get("publicado") is False:
            continue
        dias = abs((f0 - _fecha(v["fecha"])).days)
        comunes = ds & set(v.get("datasets", []))
        if comunes and dias < VENTANAS["dataset"]:
            err.append(f"{v['codigo']} usó {', '.join(comunes)} hace {dias} días (mínimo {VENTANAS['dataset']})")
        if comunes and enf == v.get("enfoque") and dias < VENTANAS["dataset_enfoque"]:
            err.append(f"{v['codigo']} ya hizo el enfoque «{enf}» con {', '.join(comunes)} hace {dias} días (mínimo {VENTANAS['dataset_enfoque']})")
        if _norm(item.get("tema")) == _norm(v.get("tema")) and _norm(item.get("territorio")) == _norm(v.get("territorio")) and dias < VENTANAS["tema_territorio"]:
            avis.append(f"mismo tema y territorio que {v['codigo']} hace {dias} días")
        if comunes and hall and hall.split()[0] in _norm(v.get("hallazgo")) and dias < VENTANAS["hallazgo"]:
            err.append(f"la cifra principal «{hall.split()[0]}» ya se contó en {v['codigo']} hace {dias} días")
    return err, avis


def revisar_carruseles(dias):
    """Carrusel diario (desde el 30 nov. 2026): mismo día que un reel, pero otro tema, otro conjunto y la franja opuesta."""
    e = []
    car = [d for d in dias if d.get("pieza") == "carrusel"]
    for c in car:
        if c.get("enfoque") not in ENFOQUES:
            e.append(f"{c['fecha']}: enfoque «{c.get('enfoque')}» no válido")
        if c.get("sensible"):
            e.append(f"{c['fecha']}: el carrusel no puede ser de un tema sensible")
        for v in [d for d in dias if d.get("pieza", "video") == "video" and d["fecha"] == c["fecha"]]:
            comunes = set(datasets_de(c)) & set(datasets_de(v))
            if comunes:
                e.append(f"{c['fecha']}: el carrusel y el reel del mismo día usan el mismo conjunto ({', '.join(comunes)})")
            if _norm(c.get("tema")).replace("carrusel: ", "") == _norm(v.get("tema")) or (c.get("amplia") and c.get("amplia") == v.get("codigo")):
                e.append(f"{c['fecha']}: el carrusel y el reel del mismo día tratan el mismo tema")
            hv, hc = v.get("hora", "12:00"), c.get("hora", "12:00")
            if (hv < "14:00") == (hc < "14:00"):
                e.append(f"{c['fecha']}: el carrusel ({hc}) debe ir en la franja opuesta al reel ({hv}): mañana o mediodía frente a noche")
    for i, a in enumerate(car):
        for b in car[i + 1:]:
            comunes = set(datasets_de(a)) & set(datasets_de(b))
            if comunes and abs((_fecha(a["fecha"]) - _fecha(b["fecha"])).days) < VENTANAS["dataset"]:
                e.append(f"{b['fecha']}: otro carrusel usó {', '.join(comunes)} el {a['fecha']} (mínimo {VENTANAS['dataset']} días entre carruseles del mismo conjunto)")
    return e


# Periodos (desde el 2 dic. 2026): por defecto, lo más reciente (última semana o último mes publicado).
# Los enfoques amplios solo en la ventana de cierre: días 1 a 7 de cada mes (balance del mes; del trimestre si el mes
# que cerró es marzo, junio, septiembre o diciembre; del año en enero).
AMPLIOS = {"serie_historica", "interanual", "territorio_serie"}


def cierre(fecha):
    """None fuera de la ventana de cierre; si no, «mes», «trimestre» o «año» (lo que se cerró)."""
    f = _fecha(fecha)
    if f.day > 7:
        return None
    mes_cerrado = 12 if f.month == 1 else f.month - 1
    return "año" if f.month == 1 else ("trimestre" if mes_cerrado in (3, 6, 9, 12) else "mes")


def revisar_periodo(d):
    """Enfoque amplio solo en la ventana de cierre, salvo que la base no tenga datos recientes ("datos_recientes": false,
    con "ultimo_dato": fecha del dato más reciente): entonces va el año corrido con una comparación rápida con el año anterior."""
    if str(d["fecha"])[:10] < "2026-12-02" or d.get("omitido") or d.get("hecho"):
        return []
    if d.get("datos_recientes") is False:
        return [] if d.get("ultimo_dato") else [f"{d['fecha']}: con \"datos_recientes\": false indica \"ultimo_dato\" (fecha del dato más reciente de la base)"]
    if d.get("enfoque") in AMPLIOS and not cierre(d["fecha"]):
        return [f"{d['fecha']}: enfoque «{d['enfoque']}» es un abordaje amplio; fuera de la ventana de cierre (días 1 a 7 del mes) usa el periodo más reciente (ultima_semana, ultimo_mes, dia_semana, territorio_ranking, modalidad…)"]
    return []


def una_diaria():
    """Regla de publicación desde config/horarios.json: una sola pieza al día, alternando reel y carrusel."""
    h = json.load(open(os.path.join(RAIZ, "config", "horarios.json")))
    return h.get("una_pieza_diaria")


DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]


def pieza_del_dia(fecha):
    """«video» o «carrusel» según el patrón semanal de config/horarios.json (una_pieza_diaria.semana). None antes del cambio."""
    r = una_diaria()
    if not r or str(fecha)[:10] < r["desde"]:
        return None
    return r["semana"][DIAS[_fecha(fecha).weekday()]]


def hora_del_dia(fecha):
    r = una_diaria() or {}
    p = pieza_del_dia(fecha)
    return ((r.get("horas") or {}).get(p) or {}).get(DIAS[_fecha(fecha).weekday()]) if p else None


def revisar_una_diaria(dias):
    """Desde el 3 dic. 2026: una pieza por día (reel un día, carrusel el siguiente) y nunca el mismo conjunto dos días seguidos."""
    e = []
    nuevos = [d for d in dias if pieza_del_dia(d["fecha"]) and not d.get("omitido")]
    por_fecha = {}
    for d in nuevos:
        por_fecha.setdefault(d["fecha"], []).append(d)
    for f, ds in sorted(por_fecha.items()):
        if len(ds) > 1:
            e.append(f"{f}: {len(ds)} piezas el mismo día (se publica una sola pieza al día)")
        esperado = pieza_del_dia(f)
        for d in ds:
            if d.get("pieza", "video") != esperado:
                e.append(f"{f}: toca {esperado} (patrón semanal de config/horarios.json) y el plan trae {d.get('pieza', 'video')}")
            hh = hora_del_dia(f)
            if hh and d.get("hora") != hh and not (d.get("sensible") and d.get("hora") == "12:40"):
                e.append(f"{f}: la hora debe ser {hh} (franja de mayor tráfico para {esperado} ese día) y el plan trae {d.get('hora')}")
            if d.get("pieza") == "carrusel" and d.get("sensible"):
                e.append(f"{f}: el carrusel no puede ser de un tema sensible")
            if d.get("pieza") == "carrusel" and d.get("enfoque") not in ENFOQUES:
                e.append(f"{f}: enfoque «{d.get('enfoque')}» no válido")
    todos = sorted([d for d in dias if not d.get("omitido")], key=lambda d: d["fecha"])
    for a in todos:
        for b in todos:
            if pieza_del_dia(b["fecha"]) and (_fecha(b["fecha"]) - _fecha(a["fecha"])).days == 1:
                comunes = set(datasets_de(a)) & set(datasets_de(b))
                if comunes:
                    e.append(f"{b['fecha']}: usa {', '.join(comunes)}, el mismo conjunto de la pieza del día anterior")
    car = [d for d in nuevos if d.get("pieza") == "carrusel"]
    for i, a in enumerate(car):
        for b in car[i + 1:]:
            comunes = set(datasets_de(a)) & set(datasets_de(b))
            if comunes and abs((_fecha(a["fecha"]) - _fecha(b["fecha"])).days) < VENTANAS["dataset"]:
                e.append(f"{b['fecha']}: otro carrusel usó {', '.join(comunes)} el {a['fecha']} (mínimo {VENTANAS['dataset']} días entre carruseles del mismo conjunto)")
    return e


def semana_de(ruta, plan):
    m = re.search(r"(\d{4}-W\d{2})", plan.get("semana") or os.path.basename(ruta))
    return m.group(1) if m else ""


def revisar_relato_plan(ruta, plan):
    """Campos de relato de cada entrada (config/narrativa.json, plan de integración del 14 dic. 2026).
    Desde plan_campos_desde se revisan como avisos; desde plan_bloqueo_desde, como errores."""
    try:
        N = json.load(open(os.path.join(RAIZ, "config", "narrativa.json")))
    except FileNotFoundError:
        return [], []
    sem = semana_de(ruta, plan)
    if not sem or sem < N.get("plan_campos_desde", "9999"):
        return [], []
    series = json.load(open(os.path.join(RAIZ, "config", "secciones.json"))).get("series", {})
    giros, limites = set(N["giros"]), {str(x["n"]) for x in N["limite_regla"]}
    sys.path.insert(0, os.path.join(RAIZ, "pipeline"))
    from qa import revisar_relato
    p = []
    dias = [d for d in plan["dias"] if not d.get("omitido") and not d.get("hecho")]
    for d in dias:
        f = d["fecha"]
        if d.get("serie") not in series:
            p.append(f"{f}: «serie» debe ser una de {', '.join(series)}")
        if not isinstance(d.get("bolsillo"), bool):
            p.append(f"{f}: falta «bolsillo» (true o false)")
        gch = d.get("gancho") or {}
        if gch.get("tipo") not in N["gancho_tipos"] or not gch.get("texto"):
            p.append(f"{f}: «gancho» necesita tipo ({' o '.join(N['gancho_tipos'])}) y texto")
        gi = d.get("giro") or {}
        if str(gi.get("tipo")) not in giros or not gi.get("texto"):
            p.append(f"{f}: «giro» necesita tipo (1–7, config/narrativa.json) y texto")
        li = d.get("limite") or {}
        if str(li.get("tipo")) not in limites or not li.get("texto"):
            p.append(f"{f}: «limite» necesita tipo (1–4, regla del límite) y texto")
        if not d.get("pregunta_publico"):
            p.append(f"{f}: falta «pregunta_publico»")
        er, _ = revisar_relato({k: d.get(k) for k in ("gancho", "giro", "limite", "pregunta_publico", "causa_documentada", "serie") if d.get(k)})
        p += [f"{f}: {x}" for x in er if "serie desconocida" not in x]
    if dias and sum(1 for d in dias if d.get("bolsillo") is True) < 2:
        p.append("la semana necesita al menos 2 temas de bolsillo («bolsillo»: true)")
    if sem >= N.get("ab_desde", "9999") and sum(1 for d in dias if d.get("ab")) != 1:
        p.append("la semana debe tener exactamente una prueba A/B («ab»)")
    if sem >= N.get("plan_bloqueo_desde", "9999"):
        return p, []
    return [], [x + " (aviso: bloquea desde " + N.get("plan_bloqueo_desde", "") + ")" for x in p]


def entrada(g, estado):
    p = g.get("portada", {})
    return {"codigo": g["codigo"], "fecha": g["publicar_en"][:10], "tema": g.get("tema") or p.get("tema"), "datasets": datasets_de(g),
            "enfoque": g.get("enfoque"), "territorio": g.get("territorio"), "periodo": p.get("periodo"),
            "hallazgo": f"{p.get('hallazgo_num', '')} {p.get('hallazgo_txt', '')}".strip(), "tecnica": g.get("tecnica"),
            "graficas": g.get("graficas"), "publicado": estado in ("programado", "publicado") or None, "estado": estado, "sensible": g.get("sensible", False),
            "seccion": g.get("seccion"), "huella": huella_produccion(g)}


def huella_produccion(g):
    p = os.path.join(RAIZ, "episodios", g["codigo"], "produccion.json")
    if os.path.exists(p):
        return json.load(open(p)).get("huella") or huella_de(g)
    return huella_de(g)


def registrar(codigo, estado):
    h = cargar()
    g = json.load(open(os.path.join(RAIZ, "episodios", codigo, "guion.json")))
    h["videos"] = [v for v in h["videos"] if v["codigo"] != codigo] + [entrada(g, estado)]
    h["videos"].sort(key=lambda v: (v["fecha"], v["codigo"]))
    json.dump(h, open(RUTA, "w"), ensure_ascii=False, indent=1)


def main():
    acc = sys.argv[1]
    h = cargar()
    if acc == "revisar":
        g = json.load(open(os.path.join(RAIZ, "episodios", sys.argv[2], "guion.json")))
        e, a = revisar(g, h["videos"])
        e += revisar_huella(g, publicados_antes(g["publicar_en"], h["videos"], excluir=g["codigo"]))
    elif acc == "plan":
        plan = json.load(open(sys.argv[2]))
        e, a, previos = [], [], list(h["videos"])
        plan["dias"] = [d for d in plan["dias"] if not d.get("omitido")]  # días que no se produjeron (p. ej. tarea pausada)
        vid = [d for d in plan["dias"] if d.get("pieza", "video") == "video"]
        principal = [d["graficas"][0]["tipo"] for d in vid]
        todas = [g["tipo"] for d in vid for g in d["graficas"]]
        for t in set(principal):
            if principal.count(t) > 2:
                e.append(f"la gráfica principal «{t}» se usa {principal.count(t)} días (máximo 2 por semana)")
        barras = sum(1 for t in principal if t in ("barras", "barras3d"))
        if barras > 2:
            e.append(f"{barras} días con barras como gráfica principal (máximo 2)")
        tres_d = {t for t in todas if t in ("mapa3d", "linea3d", "histograma3d")}
        if len(tres_d) < 2:
            e.append("la semana debe incluir al menos dos de: mapa3d, linea3d, histograma3d")
        videos = [d for d in vid if not d.get("hecho")]  # los días ya producidos están en el historial
        hs = [huella_de(d) for d in videos]
        fmts = [x.get("formato") for x in hs]
        if len(set(fmts)) < min(4, len(videos)):
            e.append(f"{len(set(fmts))} formatos distintos en la semana (mínimo {min(4, len(videos))})")
        for f in set(fmts):
            if fmts.count(f) > 2:
                e.append(f"el formato {f} se usa {fmts.count(f)} veces (máximo 2)")
        if fmts.count("A") > 1:
            e.append("el formato A (cifra protagonista) más de una vez en la semana")
        durs = [x.get("duracion") for x in hs]
        if len(videos) >= 3 and ("corta" not in durs or "larga" not in durs):
            e.append("la semana necesita al menos un video corto (15–18 s) y uno largo (26–30 s)")
        fase2 = plan.get("fase", 1) >= 2
        if fase2 and ("plano" not in [x.get("escenas") for x in hs] or "cortes" not in [x.get("escenas") for x in hs]):
            e.append("la semana necesita un plano secuencia y un video de cortes rápidos")
        for f in fmts:
            if f in FASE2 and not fase2:
                e.append(f"el formato {f} es de la fase 2 (aún no disponible)")
        for d in plan["dias"]:
            if len(d.get("hashtags", [])) > 3:
                e.append(f"{d['fecha']}: {len(d['hashtags'])} hashtags (máximo 3)")
        for d in plan["dias"]:
            if d.get("pieza", "video") != "video" or d.get("hecho"):
                continue
            ee, aa = revisar(d, previos)
            ee += revisar_huella(d, publicados_antes(d["fecha"], previos))
            e += [f"{d['fecha']}: {x}" for x in ee]; a += [f"{d['fecha']}: {x}" for x in aa]
            previos.append({**d, "codigo": d.get("codigo", "plan-" + d["fecha"]), "datasets": datasets_de(d), "publicado": True, "huella": huella_de(d)})
        e += revisar_carruseles([d for d in plan["dias"] if not pieza_del_dia(d["fecha"])])  # régimen anterior (reel + carrusel diario)
        e += revisar_una_diaria(plan["dias"])
        for d in plan["dias"]:
            e += revisar_periodo(d)
        er, ar = revisar_relato_plan(sys.argv[2], plan)
        e += er; a += ar
    elif acc == "pieza":
        c = cierre(sys.argv[2])
        print((pieza_del_dia(sys.argv[2]) or "régimen anterior (reel + carrusel)") + (f" a las {hora_del_dia(sys.argv[2])}" if hora_del_dia(sys.argv[2]) else "") + (f" · ventana de cierre del {c}: puede ser un balance amplio" if c else " · periodo reciente (última semana o último mes publicado)")); return
    elif acc == "registrar":
        registrar(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "producido"); return
    for x in e:
        print("ERROR:", x)
    for x in a:
        print("AVISO:", x)
    print("sin repeticiones" if not e else f"{len(e)} repeticiones")
    sys.exit(1 if e else 0)


if __name__ == "__main__":
    main()
