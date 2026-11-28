"""Programa y cancela publicaciones en Buffer (API GraphQL, https://api.buffer.com).

  python pipeline/buffer.py canales
  python pipeline/buffer.py programar DC-012     # crea una publicación por canal con dueAt = publicar_en
  python pipeline/buffer.py cancelar DC-012      # borra las publicaciones programadas del episodio
"""
import json, os, sys, time, urllib.request

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
API = "https://api.buffer.com"


def gql(q, variables=None):
    req = urllib.request.Request(API, data=json.dumps({"query": q, "variables": variables or {}}).encode(), method="POST",
                                 headers={"Authorization": "Bearer " + os.environ["BUFFER_API_KEY"], "Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=60) as r:
        out = json.loads(r.read().decode())
    if out.get("errors"):
        raise SystemExit("Buffer: " + json.dumps(out["errors"], ensure_ascii=False))
    return out["data"]


def canales():
    orgs = gql("query { account { organizations { id name } } }")["account"]["organizations"]
    res = []
    for o in orgs:
        for c in gql("query($o: OrganizationId!) { channels(input: {organizationId: $o}) { id name service isQueuePaused } }", {"o": o["id"]})["channels"]:
            res.append(c)
    return res


def url_lista(url, intentos=30):
    for _ in range(intentos):
        try:
            req = urllib.request.Request(url, method="HEAD")
            with urllib.request.urlopen(req, timeout=30) as r:
                if r.status == 200 and "video" in (r.headers.get("Content-Type") or ""):
                    return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(20)
    return False


def texto_corto(g, limite=500):
    """Versión para Threads (máximo 500 caracteres): lead + línea de fuente + hashtags, o g["texto_threads"] si existe."""
    if g.get("texto_threads"):
        return g["texto_threads"]
    t = g["texto_publicacion"]
    if len(t) <= limite:
        return t
    import re
    cuerpo, _, resto = t.partition("Fuente:")
    fuente = ("Fuente:" + resto.split("\n")[0]).strip()
    tags = " ".join(re.findall(r"#[\wÁÉÍÓÚÑáéíóúñü]+", t))
    frases = re.split(r"(?<=[.!?])\s+", cuerpo.strip())
    out = frases[0]
    for f in frases[1:]:
        if len(out + " " + f + "\n" + fuente + "\n" + tags) <= limite:
            out += " " + f
        else:
            break
    return f"{out}\n{fuente}\n{tags}"


CREAR = """mutation($input: CreatePostInput!) { createPost(input: $input) {
  ... on PostActionSuccess { post { id dueAt } }
  ... on MutationError { message } } }"""


def programar(codigo, borrador=False, ahora=False, solo=None):
    cfg = json.load(open(os.path.join(RAIZ, "config", "config.json")))
    ep = os.path.join(RAIZ, "episodios", codigo)
    g = json.load(open(os.path.join(ep, "guion.json")))
    url = cfg["pages_base"] + codigo + ".mp4"
    if not url_lista(url):
        raise SystemExit(f"El video no está disponible en {url}")
    estado_p = os.path.join(ep, "estado.json")
    estado = json.load(open(estado_p)) if os.path.exists(estado_p) else {}
    if estado.get("buffer") and not borrador and not ahora:
        print("Ya programado:", estado["buffer"]); return
    from datetime import datetime, timezone
    due = datetime.fromisoformat(g["publicar_en"]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    ia = cfg["buffer"]["contenido_ia"]
    posts = {}
    for c in canales():
        s = c["service"]
        if s not in cfg["buffer"]["canales"] or (solo and s not in solo):
            continue
        meta = {}
        if s == "instagram":
            meta = {"instagram": {"type": "reel", "shouldShareToFeed": True, "isAiGenerated": ia}}
        elif s == "tiktok":
            meta = {"tiktok": {"isAiGenerated": ia}}
        video = {"url": url}
        if s in ("instagram", "tiktok"):
            video["metadata"] = {"thumbnailOffset": cfg["buffer"]["miniatura_ms"]}
        inp = {"text": texto_corto(g) if s == "threads" else g["texto_publicacion"], "channelId": c["id"], "schedulingType": "automatic", "mode": "customScheduled",
               "dueAt": due, "aiAssisted": True, "assets": [{"video": video}]}
        if ahora:  # publicación inmediata pedida por el usuario
            inp["mode"] = "shareNow"; inp.pop("dueAt")
        if borrador:  # borrador en Buffer: no se publica hasta que alguien lo apruebe en la app
            inp.update({"mode": "addToQueue", "saveToDraft": True}); inp.pop("dueAt")
        if meta:
            inp["metadata"] = meta
        r = gql(CREAR, {"input": inp})["createPost"]
        if "post" not in r:
            print(f"ERROR {s}: {r.get('message')}")
            posts[s] = {"error": r.get("message")}
        else:
            posts[s] = {"id": r["post"]["id"], "dueAt": r["post"]["dueAt"], "canal": c["name"]}
            print(f"{s}: {'borrador' if borrador else 'programado'} {r['post']['id']} {r['post']['dueAt'] or ''}")
    ok = any("id" in p for p in posts.values())
    estado.update({"estado": ("borrador" if borrador else "programado") if ok else "error", ("borradores" if borrador else "buffer"): posts, "video_url": url})
    json.dump(estado, open(estado_p, "w"), ensure_ascii=False, indent=1)
    if any("error" in p for p in posts.values()):
        sys.exit(1)


def cancelar(codigo):
    ep = os.path.join(RAIZ, "episodios", codigo)
    estado_p = os.path.join(ep, "estado.json")
    estado = json.load(open(estado_p)) if os.path.exists(estado_p) else {}
    for s, p in (estado.get("buffer") or {}).items():
        if p.get("id"):
            gql("mutation($i: DeletePostInput!) { deletePost(input: $i) { __typename } }", {"i": {"id": p["id"]}})
            print(f"{s}: cancelado {p['id']}")
    estado["estado"] = "cancelado"; estado["buffer"] = {}
    json.dump(estado, open(estado_p, "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    accion = sys.argv[1]
    if accion == "canales":
        print(json.dumps(canales(), ensure_ascii=False, indent=1))
    elif accion == "programar":
        programar(sys.argv[2])
    elif accion == "publicar_ahora":  # «P-001» o «P-001:threads,tiktok» para limitar los canales
        cod, _, canales_ = sys.argv[2].partition(":")
        sys.argv[2] = cod
        programar(cod, ahora=True, solo=canales_.split(",") if canales_ else None)
        ep = os.path.join(RAIZ, "episodios", sys.argv[2]); e = json.load(open(os.path.join(ep, "estado.json")))
        for s_, p_ in (e.get("borradores") or {}).items():  # quita los borradores ya publicados
            if p_.get("id"):
                gql("mutation($i: DeletePostInput!) { deletePost(input: $i) { __typename } }", {"i": {"id": p_["id"]}}); print(f"{s_}: borrador eliminado")
        e["borradores"] = {}; e["estado"] = "publicado"; json.dump(e, open(os.path.join(ep, "estado.json"), "w"), ensure_ascii=False, indent=1)
    elif accion == "borrador":
        programar(sys.argv[2], borrador=True)
    elif accion == "cancelar":
        cancelar(sys.argv[2])
