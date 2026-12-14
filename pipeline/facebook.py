"""Publica reels y carruseles en la página de Facebook Data Colombia con la API de Meta (sin Buffer).

Uso:
  python pipeline/facebook.py pendientes        # publica lo que ya llegó a su hora y aún no está en Facebook
  python pipeline/facebook.py publicar CR-001   # publica una pieza ahora (si cumple las reglas)
  python pipeline/facebook.py comprobar         # comprueba la clave: nombre e id de la página

Necesita el secreto FB_PAGE_TOKEN (clave de acceso de la página, pedida por un administrador con los permisos
pages_show_list, pages_manage_posts, pages_read_engagement y publish_video). La clave nunca se imprime.

Reglas (las mismas de Buffer):
  - solo si config.facebook.activo es true;
  - solo si la pieza puede publicarse: config.publicar true, o "publicar": true en el carrusel (autorización del usuario);
  - nunca piezas canceladas, en borrador o sensibles sin «aprueba»;
  - se publica cuando llega `publicar_en` y hasta 24 h después (las piezas viejas no se publican solas);
  - cada pieza se publica una sola vez: el resultado queda en estado.json → "facebook".
Los reels no se pueden programar por la API: este script corre cada 20 minutos y publica lo que ya llegó a su hora.
"""
import json, os, sys, time, urllib.parse, urllib.request
from datetime import datetime, timezone, timedelta

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
GRAPH = "https://graph.facebook.com/v25.0"
RUPLOAD = "https://rupload.facebook.com/video-upload/v25.0"
VENTANA = timedelta(hours=24)


def token():
    t = os.environ.get("FB_PAGE_TOKEN", "").strip()
    if not t:
        raise SystemExit("Falta el secreto FB_PAGE_TOKEN")
    return t


def llamar(url, datos=None, cabeceras=None, metodo=None):
    cab = {"User-Agent": "datacolombia-pipeline"}
    cab.update(cabeceras or {})
    cuerpo = urllib.parse.urlencode(datos).encode() if isinstance(datos, dict) else datos
    req = urllib.request.Request(url, data=cuerpo, headers=cab, method=metodo or ("POST" if cuerpo is not None else "GET"))
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:  # el mensaje de Meta no incluye la clave
        try:
            err = json.loads(e.read().decode()).get("error", {})
        except Exception:  # noqa: BLE001
            err = {}
        raise RuntimeError(f"Meta respondió {e.code}: {err.get('message', '')} (tipo {err.get('type', '')}, código {err.get('code', '')})")


def graph(ruta, datos=None, metodo=None):
    d = dict(datos or {})
    d["access_token"] = token()
    if metodo == "GET" or datos is None:
        return llamar(f"{GRAPH}/{ruta}?{urllib.parse.urlencode(d)}")
    return llamar(f"{GRAPH}/{ruta}", d)


def pagina():
    return graph("me", {"fields": "id,name,link"}, metodo="GET")


def ruta_pieza(codigo):
    if codigo.startswith("CR-"):
        d = os.path.join(RAIZ, "carruseles", codigo)
        return d, os.path.join(d, "carrusel.json")
    d = os.path.join(RAIZ, "episodios", codigo)
    return d, os.path.join(d, "guion.json")


def texto(g, cfg, codigo):
    from buffer import texto_propio, llamado
    propio = texto_propio(g, "facebook")  # titular-pregunta y veredicto (config/narrativa.json, desde el 14 dic. 2026)
    t = propio or g["texto_publicacion"]
    cta = "" if propio else ((cfg.get("facebook") or {}).get("cta") or llamado(g, "facebook", cfg))
    if cta and "Fuente:" in t:
        a, b = t.split("Fuente:", 1)
        t = a.rstrip() + "\n" + cta + "\nFuente:" + b
    exp = f"https://datacolombia.github.io/{codigo}.html"
    if "Fuente:" in t and exp not in t:  # en Facebook los enlaces sí son clicables: se agrega el expediente
        lineas = t.split("\n")
        for i, l in enumerate(lineas):
            if l.startswith("Fuente:"):
                lineas[i] = l.rstrip() + f" Expediente: {exp}"
                break
        t = "\n".join(lineas)
    return t


def publicar_reel(codigo, g, cfg):
    video = f"{cfg['pages_base']}{codigo}.mp4"
    ini = graph("me/video_reels", {"upload_phase": "start"})
    vid = ini["video_id"]
    llamar(f"{RUPLOAD}/{vid}", b"", {"Authorization": "OAuth " + token(), "file_url": video})
    fin = graph("me/video_reels", {"upload_phase": "finish", "video_id": vid, "video_state": "PUBLISHED",
                                   "description": texto(g, cfg, codigo)})
    if not fin.get("success", True):
        raise RuntimeError(f"Meta no confirmó la publicación del reel: {fin}")
    for _ in range(30):  # espera a que Facebook termine de procesarlo (hasta 5 min)
        st = (graph(vid, {"fields": "status,permalink_url"}, metodo="GET"))
        fase = (st.get("status") or {}).get("video_status")
        if fase in ("ready", "error"):
            break
        time.sleep(10)
    url = st.get("permalink_url") or f"https://www.facebook.com/reel/{vid}"
    if url.startswith("/"):
        url = "https://www.facebook.com" + url
    return {"id": vid, "tipo": "reel", "url": url, "estado_video": fase}


def publicar_carrusel(codigo, c, cfg):
    car = os.path.join(RAIZ, "carruseles", codigo)
    n = json.load(open(os.path.join(car, "produccion.json")))["diapositivas"]
    v = int(os.path.getmtime(os.path.join(car, "produccion.json")))
    ids = []
    for i in range(n):  # las diapositivas 4:5 se suben sin publicar y luego van juntas en una sola entrada
        u = f"{cfg['pages_carruseles']}{codigo}/slide_{i + 1:02d}.jpg?v={v}"
        ids.append(graph("me/photos", {"url": u, "published": "false"})["id"])
    datos = {"message": texto(c, cfg, codigo)}
    for i, x in enumerate(ids):
        datos[f"attached_media[{i}]"] = json.dumps({"media_fbid": x})
    post = graph("me/feed", datos)
    pid = post["id"]
    url = graph(pid, {"fields": "permalink_url"}, metodo="GET").get("permalink_url") or f"https://www.facebook.com/{pid}"
    return {"id": pid, "tipo": "carrusel", "url": url, "fotos": len(ids)}


def puede(codigo, cfg, ahora, forzar=False):
    """Devuelve (sí/no, motivo)."""
    d, p = ruta_pieza(codigo)
    if not os.path.exists(p):
        return False, "no existe"
    g = json.load(open(p))
    est_p = os.path.join(d, "estado.json")
    est = json.load(open(est_p)) if os.path.exists(est_p) else {}
    if (est.get("facebook") or {}).get("id") or (est.get("enlaces_publicados") or {}).get("facebook"):
        return False, "ya está en Facebook"
    if not (cfg.get("facebook") or {}).get("activo"):
        return False, "Facebook no está activo (config.facebook.activo)"
    if not (cfg.get("publicar") or g.get("publicar") is True):
        return False, "modo prueba"
    if est.get("estado") in ("cancelado", "borrador") or g.get("estado") in ("cancelado", "pausado"):
        return False, f"estado {est.get('estado') or g.get('estado')}"
    if g.get("sensible") and not est.get("aprobado"):
        return False, "tema sensible sin aprobar"
    if not g.get("publicar_en"):
        return False, "sin publicar_en"
    t = datetime.fromisoformat(g["publicar_en"])
    if not forzar and not (t <= ahora <= t + VENTANA):
        return False, "fuera de la ventana de publicación" if ahora > t else "aún no es la hora"
    if not (est.get("buffer") or est.get("enlaces_publicados") or forzar):
        return False, "no se programó en las otras redes"
    return True, "ok"


def publicar(codigo, cfg, ahora, forzar=False):
    ok, motivo = puede(codigo, cfg, ahora, forzar)
    if not ok:
        print(f"{codigo}: no se publica ({motivo})")
        return False
    d, p = ruta_pieza(codigo)
    g = json.load(open(p))
    r = publicar_carrusel(codigo, g, cfg) if codigo.startswith("CR-") else publicar_reel(codigo, g, cfg)
    r["publicado"] = datetime.now(timezone.utc).isoformat(timespec="seconds")
    est_p = os.path.join(d, "estado.json")
    est = json.load(open(est_p)) if os.path.exists(est_p) else {}
    est["facebook"] = r
    est.setdefault("enlaces_publicados", {})["facebook"] = r["url"]
    json.dump(est, open(est_p, "w"), ensure_ascii=False, indent=1)
    print(f"{codigo}: publicado en Facebook → {r['url']}")
    return True


def proxima(cfg, ahora):
    """Segundos hasta la próxima pieza que Facebook deberá publicar (None si no hay ninguna en las próximas 24 h)."""
    mejor = None
    for c in candidatos():
        d, p = ruta_pieza(c)
        try:
            g = json.load(open(p))
            t = datetime.fromisoformat(g["publicar_en"]) if g.get("publicar_en") else None
        except Exception:  # noqa: BLE001
            continue
        if not t or t <= ahora or t - ahora > timedelta(hours=24):
            continue
        ok, _ = puede(c, cfg, t)  # ¿se podría publicar cuando llegue su hora?
        if ok and (mejor is None or t < mejor):
            mejor = t
    return None if mejor is None else int((mejor - ahora).total_seconds())


def candidatos():
    out = []
    for base in ("episodios", "carruseles"):
        for c in sorted(os.listdir(os.path.join(RAIZ, base))):
            if c.startswith(("DC-", "P-", "CR-")):
                out.append(c)
    return out


def main():
    cfg = json.load(open(os.path.join(RAIZ, "config", "config.json")))
    acc = sys.argv[1] if len(sys.argv) > 1 else "pendientes"
    ahora = datetime.now(timezone.utc)
    if acc == "comprobar":
        p = pagina()
        print(f"Clave válida para la página «{p.get('name')}» (id {p.get('id')})")
        return
    if acc == "proxima":
        seg = proxima(cfg, ahora)
        print("ninguna" if seg is None else seg)
        return
    if acc == "publicar":
        publicar(sys.argv[2], cfg, ahora, forzar=True)
        return
    errores = 0
    for c in candidatos():
        try:
            if puede(c, cfg, ahora)[0]:
                publicar(c, cfg, ahora)
        except Exception as e:  # noqa: BLE001 — una pieza que falla no detiene las demás
            errores += 1
            print(f"{c}: error al publicar en Facebook: {e}")
    sys.exit(1 if errores else 0)


if __name__ == "__main__":
    main()
