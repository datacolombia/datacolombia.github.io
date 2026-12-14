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
                if r.status == 200 and any(k in (r.headers.get("Content-Type") or "") for k in ("video", "image")):
                    return True
        except Exception:  # noqa: BLE001
            pass
        time.sleep(20)
    return False


def expediente_url(codigo):
    return f"https://datacolombia.github.io/{codigo}.html" if codigo and not codigo.startswith(("_", "P-")) else ""


def con_expediente(t, codigo):
    """Agrega, debajo de la línea «Fuente:», el enlace al expediente de datos de la pieza (desde el 2 dic. 2026, en todas las redes)."""
    exp = expediente_url(codigo)
    if not exp or exp in t:
        return t
    linea = f"Expediente con datos y método: {exp}"
    lineas = t.split("\n")
    for i, l in enumerate(lineas):
        if l.startswith("Fuente:"):
            lineas.insert(i + 1, linea)
            return "\n".join(lineas)
    return t.rstrip() + "\n" + linea


def cola_fuente(g):
    """La parte del texto de publicación desde «Fuente:» (fuente, consulta y hashtags), para completar un texto propio de una red."""
    t = g.get("texto_publicacion", "")
    return ("Fuente:" + t.split("Fuente:", 1)[1]).strip() if "Fuente:" in t else ""


def texto_propio(g, red):
    """Texto escrito para una red (texto_tiktok, texto_instagram, texto_facebook; desde el 14 dic. 2026, config/narrativa.json).
    Si no trae la línea «Fuente:», se le agrega la del texto de publicación (fuente, consulta y hashtags)."""
    t = (g.get(f"texto_{red}") or "").strip()
    if not t:
        return ""
    if "Fuente:" not in t and cola_fuente(g):
        t = t + "\n" + cola_fuente(g)
    return t


def llamado(g, red, cfg, clave="buffer"):
    """Llamado a la acción por red: pregunta_publico del guion (TikTok y Threads) o el de la configuración."""
    if red in ("tiktok", "threads") and g.get("pregunta_publico"):
        return g["pregunta_publico"].strip()
    return ((cfg.get(clave, {}) or {}).get("cta") or {}).get(red) or ""


def texto_red(g, red, cfg, codigo=None):
    """Texto por red: el mismo hecho y la misma fuente. Si el guion trae texto_<red>, se usa ese; si no, el texto de publicación
    con el llamado de la red antes de «Fuente:». Siempre con el enlace al expediente."""
    codigo = codigo or g.get("codigo")
    if red == "threads":
        return texto_corto(g, codigo=codigo)
    propio = texto_propio(g, red)
    if propio:
        return con_expediente(propio, codigo)
    t = g["texto_publicacion"]
    cta = llamado(g, red, cfg)
    if cta and "Fuente:" in t:
        a, b = t.split("Fuente:", 1)
        t = a.rstrip() + "\n" + cta + "\nFuente:" + b
    return con_expediente(t, codigo)


def texto_corto(g, limite=500, codigo=None):
    """Versión para Threads (máximo 500 caracteres): lead + línea de fuente + enlace al expediente + hashtags, o g["texto_threads"] si existe."""
    codigo = codigo or g.get("codigo")
    exp = expediente_url(codigo)
    if g.get("texto_threads"):
        return con_expediente(g["texto_threads"], codigo) if len(g["texto_threads"]) + len(exp) + 40 <= limite else g["texto_threads"]
    t = con_expediente(g["texto_publicacion"], codigo)
    if len(t) <= limite:
        return t
    import re
    cuerpo, _, resto = t.partition("Fuente:")
    fuente = ("Fuente:" + resto.split("\n")[0]).strip() + (f"\nExpediente: {exp}" if exp else "")
    tags = " ".join(re.findall(r"#[\wÁÉÍÓÚÑáéíóúñü]+", t))
    frases = re.split(r"(?<=[.!?])\s+", cuerpo.strip())
    out = frases[0]
    for f in frases[1:]:
        if len(out + " " + f + "\n" + fuente + "\n" + tags) <= limite:
            out += " " + f
        else:
            break
    return f"{out}\n{fuente}\n{tags}"


def firma_textos(g, cfg, codigo, url):
    """Huella de lo que va a Buffer (texto de cada red, hora y video). Si cambia, programar() reemplaza las publicaciones."""
    import hashlib
    x = {"textos": {r: texto_red(g, r, cfg, codigo) for r in cfg["buffer"]["canales"]}, "due": g["publicar_en"], "url": url}
    return hashlib.sha256(json.dumps(x, sort_keys=True, ensure_ascii=False).encode()).hexdigest()[:16]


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
    firma = firma_textos(g, cfg, codigo, url)
    if estado.get("buffer") and not borrador and not ahora:
        if estado.get("buffer_firma") in (None, firma):
            print("Ya programado (sin cambios en texto, hora ni video):", estado["buffer"]); return
        from datetime import datetime, timezone
        if datetime.fromisoformat(g["publicar_en"]) <= datetime.now(timezone.utc):
            print("AVISO: cambió el texto, pero la hora de publicación ya pasó; no se reemplaza para no publicar dos veces."); return
        # Cambió el texto o la hora: se reemplazan las publicaciones de Buffer con el mismo video (sin volver a renderizar).
        for s_, p_ in estado["buffer"].items():
            if p_.get("id"):
                gql("mutation($i: DeletePostInput!) { deletePost(input: $i) { __typename } }", {"i": {"id": p_["id"]}})
                print(f"{s_}: reemplazado {p_['id']}")
        estado["buffer"] = {}
    if g.get("sensible") and cfg["buffer"].get("sensibles_requieren_aprobacion") and not estado.get("aprobado") and not borrador and not ahora:
        print("Tema sensible: queda como borrador hasta la aprobación explícita del usuario («aprueba DC-NNN»).")
        borrador = True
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
            prod_p = os.path.join(ep, "produccion.json")
            mini = json.load(open(prod_p)).get("miniatura_ms") if os.path.exists(prod_p) else None
            video["metadata"] = {"thumbnailOffset": mini or cfg["buffer"]["miniatura_ms"]}
        inp = {"text": texto_red(g, s, cfg, codigo), "channelId": c["id"], "schedulingType": "automatic", "mode": "customScheduled",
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
    if ok and not borrador and not ahora:
        estado["buffer_firma"] = firma
    json.dump(estado, open(estado_p, "w"), ensure_ascii=False, indent=1)
    if any("error" in p for p in posts.values()):
        sys.exit(1)


def programar_carrusel(codigo, borrador=False, ahora=False):
    """Carrusel: varias imágenes (Pages) en los canales de config.buffer.canales_carrusel (por defecto, Instagram)."""
    cfg = json.load(open(os.path.join(RAIZ, "config", "config.json")))
    car = os.path.join(RAIZ, "carruseles", codigo)
    c = json.load(open(os.path.join(car, "carrusel.json")))
    n = json.load(open(os.path.join(car, "produccion.json")))["diapositivas"]
    # ?v=<huella> evita que Buffer reciba una versión anterior guardada en la caché de GitHub Pages
    import hashlib
    b = os.path.join(RAIZ, "build", codigo, "slide_01.jpg")
    v = hashlib.sha1(open(b, "rb").read()).hexdigest()[:10] if os.path.exists(b) else str(int(os.path.getmtime(os.path.join(car, "produccion.json"))))
    urls = [f"{cfg['pages_carruseles']}{codigo}/slide_{i + 1:02d}.jpg?v={v}" for i in range(n)]
    urls_v = [f"{cfg['pages_carruseles']}{codigo}/slide_v_{i + 1:02d}.jpg?v={v}" for i in range(n)]  # 9:16 para TikTok
    for u in urls[:1] + urls[-1:]:
        if not url_lista(u, intentos=30) and not url_imagen(u):
            raise SystemExit(f"La imagen no está disponible en {u}")
    est_p = os.path.join(car, "estado.json")
    est = json.load(open(est_p)) if os.path.exists(est_p) else {}
    if c.get("sensible") and cfg["buffer"].get("sensibles_requieren_aprobacion") and not est.get("aprobado") and not ahora:
        borrador = True
    from datetime import datetime, timezone
    due = datetime.fromisoformat(c["publicar_en"]).astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.000Z")
    previos = {k: v for k, v in (est.get("borradores" if borrador else "buffer") or {}).items() if v.get("id")}
    posts = dict(previos)  # no se vuelve a programar un canal que ya quedó programado
    for ch in canales():
        sv = ch["service"]
        if sv not in cfg["buffer"].get("canales_carrusel", ["instagram"]) or sv in previos:
            continue
        texto = texto_corto(c, codigo=codigo) if sv == "threads" else texto_red(c, sv, cfg, codigo)
        inp = {"text": texto, "channelId": ch["id"], "schedulingType": "automatic", "mode": "customScheduled", "dueAt": due,
               "aiAssisted": True, "assets": [{"image": {"url": u}} for u in (urls_v if sv == "tiktok" else urls)]}
        if sv == "instagram":
            inp["metadata"] = {"instagram": {"type": "post", "shouldShareToFeed": True}}  # varias imágenes en un «post» = carrusel
        elif sv == "tiktok":  # publicación de fotos (hasta 10 por Buffer); título de máximo 90 caracteres
            inp["metadata"] = {"tiktok": {"title": c["diapositivas"][0].get("titulo", c.get("tema", ""))[:90], "isAiGenerated": cfg["buffer"].get("contenido_ia", True)}}
        if ahora:
            inp["mode"] = "shareNow"; inp.pop("dueAt")
        if borrador:
            inp.update({"mode": "addToQueue", "saveToDraft": True}); inp.pop("dueAt", None)
        r = gql(CREAR, {"input": inp})["createPost"]
        posts[sv] = {"id": r["post"]["id"], "dueAt": r["post"]["dueAt"]} if "post" in r else {"error": r.get("message")}
        print(sv, posts[sv])
    est.update({"estado": "borrador" if borrador else "programado", ("borradores" if borrador else "buffer"): posts, "imagenes": urls})
    json.dump(est, open(est_p, "w"), ensure_ascii=False, indent=1)
    if any("error" in p for p in posts.values()):
        sys.exit(1)


def url_imagen(url):
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
            return r.status == 200 and "image" in (r.headers.get("Content-Type") or "")
    except Exception:  # noqa: BLE001
        return False


def estado_publicaciones(codigo):
    """Estado real en Buffer de cada canal de una pieza (programado, enviado o con error) y enlace publicado."""
    d = os.path.join(RAIZ, "carruseles" if codigo.startswith("CR-") else "episodios", codigo)
    est_p = os.path.join(d, "estado.json")
    est = json.load(open(est_p))
    q = "query($input: PostInput!) { post(input: $input) { id status sentAt externalLink error { message rawError } } }"
    for red, x in (est.get("buffer") or {}).items():
        try:
            p = gql(q, {"input": {"id": x["id"]}})["post"]
        except Exception as e:  # noqa: BLE001
            print(f"{codigo} {red}: no se pudo consultar ({e})"); continue
        err = p.get("error") or {}
        print(f"{codigo} {red}: {p.get('status')} {p.get('sentAt') or ''} {p.get('externalLink') or ''} {err.get('message') or ''} {err.get('rawError') or ''}".strip())
        x["status"] = p.get("status")
        if p.get("externalLink"):
            est.setdefault("enlaces_publicados", {})[red] = p["externalLink"]
        if err:
            x["error"] = err.get("message")
    json.dump(est, open(est_p, "w"), ensure_ascii=False, indent=1)


def cancelar(codigo):
    ep = os.path.join(RAIZ, "carruseles" if codigo.startswith("CR-") else "episodios", codigo)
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
    elif accion == "aprobar":  # aprobación explícita de un tema sensible: programa a su hora (o ya, si la hora pasó)
        cod = sys.argv[2]; ep = os.path.join(RAIZ, "episodios", cod); ep_e = os.path.join(ep, "estado.json")
        e = json.load(open(ep_e)) if os.path.exists(ep_e) else {}
        for s_, p_ in (e.get("borradores") or {}).items():
            if p_.get("id"):
                gql("mutation($i: DeletePostInput!) { deletePost(input: $i) { __typename } }", {"i": {"id": p_["id"]}})
        e.update({"aprobado": True, "borradores": {}}); json.dump(e, open(ep_e, "w"), ensure_ascii=False, indent=1)
        from datetime import datetime, timezone
        g_ = json.load(open(os.path.join(ep, "guion.json")))
        futuro = datetime.fromisoformat(g_["publicar_en"]) > datetime.now(timezone.utc)
        programar(cod, ahora=not futuro)
    elif accion == "borrador":
        programar(sys.argv[2], borrador=True)
    elif accion == "carrusel":
        programar_carrusel(sys.argv[2])
    elif accion == "carrusel_borrador":
        programar_carrusel(sys.argv[2], borrador=True)
    elif accion == "estado":
        estado_publicaciones(sys.argv[2])
    elif accion == "cancelar":
        cancelar(sys.argv[2])
