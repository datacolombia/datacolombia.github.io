"""Busca conjuntos en el catálogo de datos.gov.co por palabras clave y guarda un resumen.

Uso: python pipeline/buscar.py "protestas" "manifestaciones" ...  → datos/_busqueda/<primera palabra>.json
"""
import json, os, sys, datetime as dt
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from descubrir import catalogo  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
vistos, filas = set(), []
for q in sys.argv[1:]:
    for x in catalogo(_max=200, q=q):
        r, cl = x.get("resource", {}), x.get("classification", {})
        if r.get("id") in vistos:
            continue
        vistos.add(r.get("id"))
        filas.append({"id": r.get("id"), "nombre": r.get("name"), "tipo": r.get("type"),
                      "entidad": r.get("attribution"), "actualizado": r.get("data_updated_at") or r.get("updatedAt"),
                      "vistas": (r.get("page_views") or {}).get("page_views_total"),
                      "categoria": cl.get("domain_category"), "descripcion": (r.get("description") or "")[:400],
                      "columnas": r.get("columns_name", [])[:40], "busqueda": q})
filas.sort(key=lambda f: f.get("actualizado") or "", reverse=True)
os.makedirs(os.path.join(RAIZ, "datos", "_busqueda"), exist_ok=True)
nombre = sys.argv[1].replace(" ", "_")
json.dump({"consulta": sys.argv[1:], "fecha": dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds"), "resultados": filas},
          open(os.path.join(RAIZ, "datos", "_busqueda", f"{nombre}.json"), "w"), ensure_ascii=False, indent=1)
print(f"{len(filas)} conjuntos")
for f in filas[:40]:
    print(f["id"], "|", (f["actualizado"] or "")[:10], "|", f["tipo"], "|", (f["entidad"] or "")[:40], "|", f["nombre"])
