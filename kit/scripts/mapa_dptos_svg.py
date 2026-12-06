"""Genera kit/expediente/colombia_dptos.json: trazos SVG simplificados de los 33 departamentos
(fuente: kit/geo_src/colombia_mapa/co_2018_MGN_DPTO_POLITICO.geojson, DANE MGN 2018).
Lo usa el visualizador de contratación pública (secop.html). San Andrés va ampliado en recuadro. Uso: python kit/scripts/mapa_dptos_svg.py"""
import json, math, os
RAIZ = os.path.dirname(os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
g = json.load(open(os.path.join(RAIZ, "kit/geo_src/colombia_mapa/co_2018_MGN_DPTO_POLITICO.geojson")))
TOL, K, ESC = 0.012, math.cos(math.radians(4)), 60  # tolerancia en grados, corrección de longitud, px por grado

def dp(p, tol):
    if len(p) < 3: return p
    (x1, y1), (x2, y2) = p[0], p[-1]
    dx, dy = x2 - x1, y2 - y1; n = math.hypot(dx, dy) or 1e-12
    i, dm = 0, 0
    for k in range(1, len(p) - 1):
        d = abs(dy * p[k][0] - dx * p[k][1] + x2 * y1 - y2 * x1) / n
        if d > dm: i, dm = k, d
    return dp(p[:i + 1], tol)[:-1] + dp(p[i:], tol) if dm > tol else [p[0], p[-1]]

def anillos(geo):
    polys = geo["coordinates"] if geo["type"] == "MultiPolygon" else [geo["coordinates"]]
    return [r for poly in polys for r in poly]

# San Andrés y Providencia (88) va como recuadro ampliado ×4 en el Caribe, cerca de la costa (como en los mapas oficiales).
ISLA, AUMENTO = "88", 4
tierra = [c for f in g["features"] if f["properties"]["DPTO_CCDGO"] != ISLA for r in anillos(f["geometry"]) for c in r]
x0 = min(p[0] for p in tierra); y1 = max(p[1] for p in tierra)
isla = [c for f in g["features"] if f["properties"]["DPTO_CCDGO"] == ISLA for r in anillos(f["geometry"]) for c in r]
cx, cy = sum(p[0] for p in isla) / len(isla), sum(p[1] for p in isla) / len(isla)
DESTINO = (x0 + 1.0, y1 - 1.3)  # grados: mar Caribe al occidente de La Guajira y al norte de Urabá

def recuadro(p):
    return [DESTINO[0] + (p[0] - cx) * AUMENTO, DESTINO[1] + (p[1] - cy) * AUMENTO]

for f in g["features"]:
    if f["properties"]["DPTO_CCDGO"] == ISLA:
        geo = f["geometry"]
        if geo["type"] == "MultiPolygon": geo["coordinates"] = [[[recuadro(p) for p in r] for r in poly] for poly in geo["coordinates"]]
        else: geo["coordinates"] = [[recuadro(p) for p in r] for r in geo["coordinates"]]
X = lambda lon: round((lon - x0) * K * ESC, 1); Y = lambda lat: round((y1 - lat) * ESC, 1)
out, W, H = {}, 0, 0
for f in g["features"]:
    d, tol = [], TOL / 3 if f["properties"]["DPTO_CCDGO"] == ISLA else TOL
    for r in anillos(f["geometry"]):
        r = r[:-1] if r[0] == r[-1] else r  # anillo cerrado: se simplifica abierto y se cierra con Z
        m = len(r) // 2
        s = dp(r[:m + 1], tol)[:-1] + dp(r[m:], tol)
        if len(s) < 4 and len(r) > 8: s = dp(r[:m + 1], tol / 6)[:-1] + dp(r[m:], tol / 6)  # islas pequeñas
        if len(s) < 3: continue
        d.append("M" + "L".join(f"{X(a)} {Y(b)}" for a, b in s) + "Z")
        W = max(W, *(X(a) for a, _ in s)); H = max(H, *(Y(b) for _, b in s))
    p = f["properties"]
    out[p["DPTO_CCDGO"]] = {"nombre": p["DPTO_CNMBR"], "d": "".join(d)}
json.dump({"viewBox": f"0 0 {math.ceil(W)} {math.ceil(H)}", "departamentos": out},
          open(os.path.join(RAIZ, "kit/expediente/colombia_dptos.json"), "w"), ensure_ascii=False, separators=(",", ":"))
print(len(out), os.path.getsize(os.path.join(RAIZ, "kit/expediente/colombia_dptos.json")))
