"""Consulta la API SODA de datos.gov.co y guarda los resultados en datos/.

Uso:
  python pipeline/consultar.py                  # metadatos y esquema de todo el catálogo + todas las consultas
  python pipeline/consultar.py consultas/x.json # solo esas consultas

Cada archivo de consultas/ es un JSON:
  {"nombre": "hurto_mensual", "dataset": "4rxi-8m8d",
   "params": {"$select": "...", "$where": "...", "$group": "...", "$order": "...", "$limit": 5000}}
o una lista de esos objetos. Solo se piden agregados, nunca registros individuales.
"""
import json, sys, time, glob, os, datetime, urllib.parse, urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BASE = "https://www.datos.gov.co"


def get(url, intentos=3, espera=20, timeout=180):
    for i in range(intentos):
        try:
            req = urllib.request.Request(url, headers={"User-Agent": "datacolombia-pipeline", "Accept": "application/json"})
            with urllib.request.urlopen(req, timeout=timeout) as r:
                return json.loads(r.read().decode("utf-8"))
        except Exception as e:  # noqa: BLE001
            if i == intentos - 1:
                raise
            print(f"  reintento {i + 1}: {e}")
            time.sleep(espera)


def meta(ds):
    v = get(f"{BASE}/api/views/{ds}.json")
    ent = v.get("attribution") or (((v.get("metadata") or {}).get("custom_fields") or {}).get("Información de la Entidad") or {}).get("Nombre de la Entidad")
    return {
        "id": ds, "nombre": v.get("name"), "entidad": ent,
        "actualizado": datetime.datetime.fromtimestamp(v.get("rowsUpdatedAt", 0), datetime.timezone.utc).isoformat() if v.get("rowsUpdatedAt") else None,
        "url": f"{BASE}/d/{ds}",
        "columnas": [{"campo": c.get("fieldName"), "nombre": c.get("name"), "tipo": c.get("dataTypeName")} for c in v.get("columns", []) if not c.get("fieldName", "").startswith(":")],
    }


def consulta(q):
    params = {k: str(v) for k, v in q["params"].items()}
    url = f"{BASE}/resource/{q['dataset']}.json?" + urllib.parse.urlencode(params)
    filas = get(url, timeout=600)
    m = meta(q["dataset"])
    m.pop("columnas", None)
    out = {"consulta": q, "url": url, "extraido": datetime.datetime.now(datetime.timezone.utc).isoformat(), "meta": m, "filas": filas}
    os.makedirs(os.path.join(RAIZ, "datos"), exist_ok=True)
    with open(os.path.join(RAIZ, "datos", q["nombre"] + ".json"), "w") as f:
        json.dump(out, f, ensure_ascii=False, indent=1)
    print(f"  {q['nombre']}: {len(filas)} filas")


def main():
    archivos = sys.argv[1:]
    if not archivos:
        cat = json.load(open(os.path.join(RAIZ, "config", "catalogo.json")))
        os.makedirs(os.path.join(RAIZ, "datos", "_esquemas"), exist_ok=True)
        resumen = []
        for c in cat:
            try:
                m = meta(c["id"])
                json.dump(m, open(os.path.join(RAIZ, "datos", "_esquemas", c["id"] + ".json"), "w"), ensure_ascii=False, indent=1)
                resumen.append({"n": c["n"], "id": c["id"], "conjunto": c["conjunto"], "entidad": m["entidad"], "actualizado": m["actualizado"]})
                print(f"esquema {c['id']} actualizado {m['actualizado']}")
            except Exception as e:  # noqa: BLE001
                resumen.append({"n": c["n"], "id": c["id"], "conjunto": c["conjunto"], "error": str(e)})
                print(f"ERROR esquema {c['id']}: {e}")
        json.dump({"revisado": datetime.datetime.now(datetime.timezone.utc).isoformat(), "conjuntos": resumen},
                  open(os.path.join(RAIZ, "datos", "_disponibilidad.json"), "w"), ensure_ascii=False, indent=1)
        archivos = sorted(glob.glob(os.path.join(RAIZ, "consultas", "*.json")))
    errores = 0
    for a in archivos:
        qs = json.load(open(a))
        for q in (qs if isinstance(qs, list) else [qs]):
            try:
                consulta(q)
            except Exception as e:  # noqa: BLE001
                errores += 1
                print(f"ERROR {q.get('nombre')}: {e}")
    sys.exit(1 if errores and len(sys.argv) > 1 else 0)


if __name__ == "__main__":
    main()
