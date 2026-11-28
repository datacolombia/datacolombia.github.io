"""Descarga desde Buffer el video y la miniatura de las publicaciones ya enviadas (para los expedientes de piezas anteriores al flujo).
Guarda archivo/medios/<codigo>.mp4 y <codigo>.jpg, y archivo/medios/publicaciones.json con enlaces por red."""
import json, os, sys, urllib.request
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from buffer import gql  # noqa: E402

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
OUT = os.path.join(RAIZ, "archivo", "medios")
CLAVES = {"Entre el 1 y el 30 de octubre de 2026 cayó": "DC-008", "En agosto de 2026, las cinco ciudades": "DC-002",
          "Un sismo de magnitud 5,6": "DC-011", "Al corte del 9 de octubre de 2026 había": "DC-006",
          "En la medición de 2021, el 32,6 %": "DC-012", "En el primer semestre de 2026 se registraron 17.493": "DC-007",
          "Entre enero y agosto de 2026 se denunciaron 180.923": "P-001", "El precio promedio del dólar": "DC-013"}
Q = """query($input: PostsInput!, $after: String) { posts(input: $input, first: 50, after: $after) {
  edges { node { id channelService sentAt text externalLink assets { type source thumbnail } } } pageInfo { hasNextPage endCursor } } }"""
os.makedirs(OUT, exist_ok=True)
org = gql("{ account { organizations { id } } }")["account"]["organizations"][0]["id"]
posts, after = [], None
while True:
    r = gql(Q, {"input": {"organizationId": org, "filter": {"status": ["sent"]}}, "after": after})["posts"]
    posts += [e["node"] for e in r["edges"]]
    if not r["pageInfo"]["hasNextPage"]:
        break
    after = r["pageInfo"]["endCursor"]
pub = {}
for p in posts:
    cod = next((c for k, c in CLAVES.items() if (p.get("text") or "").startswith(k)), None)
    if not cod:
        print("sin código:", (p.get("text") or "")[:60]); continue
    e = pub.setdefault(cod, {"enlaces": {}, "texto": {}, "enviado": {}})
    e["enlaces"][p["channelService"]] = (p.get("externalLink") or "").split("?")[0]
    e["texto"][p["channelService"]] = p.get("text")
    e["enviado"][p["channelService"]] = p.get("sentAt")
    for a in p.get("assets") or []:
        for campo, ext in (("source", "mp4" if a.get("type") == "video" else "jpg"), ("thumbnail", "jpg")):
            u = a.get(campo); dst = os.path.join(OUT, f"{cod}{'' if campo == 'source' else '_miniatura'}.{ext}")
            if u and not os.path.exists(dst):
                try:
                    import subprocess
                    subprocess.run(["curl", "-sSL", "--retry", "3", "-o", dst, u], check=True)
                    if ext == "mp4" and subprocess.run(["ffprobe", "-v", "error", dst]).returncode:
                        os.remove(dst); print("video incompleto:", cod, u[:80]); continue
                    print("ok", dst, os.path.getsize(dst))
                except Exception as ex:  # noqa: BLE001
                    print("no se pudo", cod, campo, ex)
json.dump(pub, open(os.path.join(OUT, "publicaciones.json"), "w"), ensure_ascii=False, indent=1)
