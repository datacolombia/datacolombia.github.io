"""Explora la API de Buffer: tipos de metadatos por red y campos de estadísticas. Guarda estado/buffer_info.json."""
import json, os, sys
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buffer import gql, canales  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
out = {}
T = """query($n: String!) { __type(name: $n) { name kind fields { name args { name type { name kind ofType { name kind ofType { name } } } } type { name kind ofType { name kind ofType { name } } } }
  inputFields { name type { name kind ofType { name kind ofType { name } } } } enumValues { name } } }"""
def tipo(n):
    try:
        return gql(T, {"n": n})["__type"]
    except Exception as e:  # noqa: BLE001
        return {"error": str(e)[:300]}
# lista de todos los tipos para buscar estadísticas
todos = gql("{ __schema { types { name kind } queryType { fields { name args { name } type { name ofType { name } } } } } }")["__schema"]
out["query_fields"] = todos["queryType"]["fields"]
nombres = [t["name"] for t in todos["types"] if not t["name"].startswith("__")]
out["tipos"] = nombres
for n in nombres:
    if any(k in n.lower() for k in ("metadata", "tiktok", "threads", "instagram", "statistic", "metric", "analytic", "insight", "post", "asset", "image")):
        out[n] = tipo(n)
# publicaciones enviadas, con todos los campos escalares disponibles
try:
    org = gql("{ account { organizations { id } } }")["account"]["organizations"][0]["id"]
    out["org"] = org
except Exception as e:  # noqa: BLE001
    out["org_error"] = str(e)[:300]
json.dump(out, open(os.path.join(RAIZ, "estado", "buffer_info.json"), "w"), ensure_ascii=False, indent=1)
print("tipos:", len(nombres)); print([n for n in nombres if any(k in n.lower() for k in ("statistic", "metric", "analytic", "insight"))])
print([f["name"] for f in out["query_fields"]])
