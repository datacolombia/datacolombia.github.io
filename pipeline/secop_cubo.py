"""Cubos de SECOP Integrado (rpmr-utcd) para el visualizador https://datacolombia.github.io/secop.html.

Agrega los contratos firmados por mes, departamento (código DIVIPOLA), familia de modalidad, persona natural,
prestación de servicios y rango de valor, y escribe un archivo por año: <salida>/datos/secop/<año>.json
(+ <salida>/datos/secop/indice.json). La página filtra y cruza todo en el navegador, sin esperar a la API.

Uso:
  python pipeline/secop_cubo.py SALIDA                 # meses recientes (el mes actual y los 2 anteriores)
  python pipeline/secop_cubo.py SALIDA --todo          # todos los años desde 2016 (≈1 h: un mes tarda ~30 s en la API)
  python pipeline/secop_cubo.py SALIDA --anios 2025 2026

SALIDA es la raíz del sitio (la rama gh-pages). Las consultas se hacen mes a mes porque agrupar un año entero
supera el tiempo de respuesta de la API. Un mes que falla conserva sus filas anteriores.
"""
import json, os, sys, time, datetime, unicodedata, re, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://www.datos.gov.co/resource/rpmr-utcd.json"
DESDE = 2016
M = "upper(modalidad_de_contrataci_n)"
DOC = "upper(tipo_documento_proveedor)"
SELECT = ",".join([
    "departamento_entidad as d",
    f"case({M} like '%DIRECTA%','dir',{M} like '%ESPECIAL%','esp',{M} like '%NIMA CUANT%','min',{M} like '%LICITACI%','lic',"
    f"{M} like '%CONCURSO%','con',{M} like '%SUBASTA%' or {M} like '%ABREVIADA%' or {M} like '%ACUERDO MARCO%','sel',true,'otr') as f",
    f"case({DOC} like '%DULA%' or {DOC} like '%PERSONA NATURAL%' or {DOC} like '%PROTECCI%',1,true,0) as n",
    "case(upper(tipo_de_contrato) like '%PRESTACI%',1,true,0) as s",
    "case(valor_contrato is null or valor_contrato<=0,0,valor_contrato<10000000,1,valor_contrato<50000000,2,"
    "valor_contrato<200000000,3,valor_contrato<1000000000,4,valor_contrato<100000000000,5,true,6) as r",
    "count(*) as c",
])
DIMS = {
    "f": {"dir": "Contratación directa", "esp": "Régimen especial", "min": "Mínima cuantía", "sel": "Selección abreviada y subasta",
          "lic": "Licitación pública", "con": "Concurso de méritos", "otr": "Otras"},
    "r": ["Sin valor", "Menos de $10 millones", "$10 a $50 millones", "$50 a $200 millones", "$200 a $1.000 millones",
          "$1.000 a $100.000 millones", "Más de $100.000 millones"],
}


def clave(s):
    s = unicodedata.normalize("NFD", str(s or "")).encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z]+", " ", s).strip()


GEO = json.load(open(os.path.join(RAIZ, "kit", "expediente", "colombia_dptos.json")))["departamentos"]
POR_CLAVE = {clave(v["nombre"]): c for c, v in GEO.items()}
VARIANTES = {}  # código -> nombres tal como vienen en SECOP (la página los usa para filtrar las tablas en vivo)


def codigo(nombre):
    k = clave(nombre)
    if "BOGOTA" in k: return "11"
    if "SAN ANDRES" in k: return "88"
    return POR_CLAVE.get(k, "00")  # 00 = sin departamento (No definido, Colombia, vacío)


def get(params, intentos=4):
    url = API + "?" + urllib.parse.urlencode(params)
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "datacolombia-secop", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=600) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            if i == intentos - 1: raise
            print(f"    reintento {i + 1}: {e}", flush=True); time.sleep(20 * (i + 1))


def mes(anio, m):
    fin = (datetime.date(anio + (m == 12), m % 12 + 1, 1) - datetime.timedelta(days=1)).isoformat()
    filas = get({"$select": SELECT, "$where": f"fecha_de_firma_del_contrato between '{anio}-{m:02d}-01T00:00:00' and '{fin}T23:59:59'",
                 "$group": "d,f,n,s,r", "$limit": 50000})
    agg = {}
    for x in filas:
        cod = codigo(x.get("d"))
        if x.get("d"): VARIANTES.setdefault(cod, set()).add(x["d"])
        k = (m, cod, x["f"], int(x["n"]), int(x["s"]), int(x["r"]))
        agg[k] = agg.get(k, 0) + int(x["c"])
    return [[*k, c] for k, c in agg.items()]


def actualizar(salida, anio, meses):
    ruta = os.path.join(salida, "datos", "secop", f"{anio}.json")
    previo = json.load(open(ruta)) if os.path.exists(ruta) else {"filas": []}
    filas = [f for f in previo["filas"] if f[0] not in meses]
    hoy = datetime.date.today()
    with ThreadPoolExecutor(max_workers=3) as ex:
        futuros = {m: ex.submit(mes, anio, m) for m in meses if datetime.date(anio, m, 1) <= hoy}
        for m, fu in futuros.items():
            try:
                nuevas = fu.result(); filas += nuevas
                print(f"  {anio}-{m:02d}: {sum(f[6] for f in nuevas):,} contratos, {len(nuevas)} grupos", flush=True)
            except Exception as e:  # noqa: BLE001
                filas += [f for f in previo["filas"] if f[0] == m]
                print(f"  {anio}-{m:02d}: FALLÓ ({e}); se conservan las filas anteriores", flush=True)
    filas.sort()
    os.makedirs(os.path.dirname(ruta), exist_ok=True)
    out = {"anio": anio, "actualizado": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"),
           "columnas": ["mes", "dpto", "modalidad", "persona_natural", "servicios", "rango_valor", "contratos"],
           "filas": filas}
    json.dump(out, open(ruta, "w"), ensure_ascii=False, separators=(",", ":"))
    return sum(f[6] for f in filas)


def main():
    a = sys.argv[1:]
    if not a: sys.exit(__doc__)
    salida, hoy = a[0], datetime.date.today()
    if "--todo" in a:
        trabajo = {y: list(range(1, 13)) for y in range(DESDE, hoy.year + 1)}
    elif "--anios" in a:
        trabajo = {int(y): list(range(1, 13)) for y in a[a.index("--anios") + 1:]}
    else:  # mes actual y los dos anteriores (SECOP sigue cargando contratos con fecha de firma reciente)
        trabajo = {}
        for k in range(3):
            y, m = hoy.year, hoy.month - k
            while m < 1: m += 12; y -= 1
            trabajo.setdefault(y, []).append(m)
    totales = {}
    for y, ms in sorted(trabajo.items()):
        print(f"{y}: meses {ms}", flush=True)
        totales[y] = actualizar(salida, y, ms)
    carpeta = os.path.join(salida, "datos", "secop")
    anios = sorted(int(f[:-5]) for f in os.listdir(carpeta) if re.fullmatch(r"\d{4}\.json", f))
    ruta_ind = os.path.join(carpeta, "indice.json")
    previas = json.load(open(ruta_ind)).get("variantes", {}) if os.path.exists(ruta_ind) else {}
    for c, vs in previas.items(): VARIANTES.setdefault(c, set()).update(vs)
    json.dump({"actualizado": datetime.datetime.now(datetime.timezone.utc).isoformat(timespec="seconds"), "anios": anios,
               "fuente": "Agencia Nacional de Contratación Pública – Colombia Compra Eficiente · SECOP Integrado (rpmr-utcd)",
               "dimensiones": DIMS, "departamentos": {"00": "Sin departamento", **{c: v["nombre"] for c, v in GEO.items()}},
               "variantes": {c: sorted(v) for c, v in sorted(VARIANTES.items())}},
              open(ruta_ind, "w"), ensure_ascii=False, separators=(",", ":"))
    print("listo:", totales)


if __name__ == "__main__":
    main()
