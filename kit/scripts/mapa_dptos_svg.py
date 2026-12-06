"""Genera kit/expediente/colombia_dptos.json: trazos SVG simplificados de los 33 departamentos
(fuente: kit/geo_src/colombia_mapa/co_2018_MGN_DPTO_POLITICO.geojson, DANE MGN 2018).
Lo usa el visualizador de contratación pública (secop.html). Uso: python kit/scripts/mapa_dptos_svg.py"""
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

pts = [c for f in g["features"] for r in anillos(f["geometry"]) for c in r]
x0 = min(p[0] for p in pts); y1 = max(p[1] for p in pts)
X = lambda lon: round((lon - x0) * K * ESC, 1); Y = lambda lat: round((y1 - lat) * ESC, 1)
out, W, H = {}, 0, 0
for f in g["features"]:
    d = []
    for r in anillos(f["geometry"]):
        r = r[:-1] if r[0] == r[-1] else r  # anillo cerrado: se simplifica abierto y se cierra con Z
        m = len(r) // 2
        s = dp(r[:m + 1], TOL)[:-1] + dp(r[m:], TOL)
        if len(s) < 4 and len(r) > 8: s = dp(r[:m + 1], TOL / 6)[:-1] + dp(r[m:], TOL / 6)  # islas pequeñas
        if len(s) < 3: continue
        d.append("M" + "L".join(f"{X(a)} {Y(b)}" for a, b in s) + "Z")
        W = max(W, *(X(a) for a, _ in s)); H = max(H, *(Y(b) for _, b in s))
    p = f["properties"]
    out[p["DPTO_CCDGO"]] = {"nombre": p["DPTO_CNMBR"], "d": "".join(d)}
json.dump({"viewBox": f"0 0 {math.ceil(W)} {math.ceil(H)}", "departamentos": out},
          open(os.path.join(RAIZ, "kit/expediente/colombia_dptos.json"), "w"), ensure_ascii=False, separators=(",", ":"))
print(len(out), os.path.getsize(os.path.join(RAIZ, "kit/expediente/colombia_dptos.json")))
