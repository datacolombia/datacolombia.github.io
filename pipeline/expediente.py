"""Expedientes de datos: sitio https://datacolombia.github.io/ (raíz de la rama gh-pages).

Uso: python pipeline/expediente.py CÓDIGO [salida_dir]
Contenido, en este orden: episodios/<código>/guion.json (videos del flujo) · carruseles/<código>/carrusel.json ·
archivo/legado/<código>.json (piezas anteriores al flujo).
Imagen destacada: archivo/destacadas/<código>.jpg o, si no existe, la vista previa de la escena con la gráfica más vistosa.
Video: archivo/medios/<código>.mp4 (se copia al sitio) o el video publicado en GitHub Pages.
Escribe <salida>/<código>.html, <salida>/fichas/<código>.json, img/, medios/, assets/ y regenera <salida>/index.html
(portada con la publicación más reciente y su gráfica, expedientes recientes, videos y carruseles) y <salida>/secop.html
(visualizador de contratación pública: kit/visualizador/, mapa en kit/expediente/colombia_dptos.json).
Menú: Inicio · Datos que cuentan (Expedientes, Videos, Carruseles) · Contratación pública.
"""
import html, json, os, shutil, sys
from datetime import datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = html.escape
PRIORIDAD = ["mapa3d", "histograma3d", "linea3d", "barras3d", "pictograma", "comparar", "barras", "frecuencia"]
RED = {"tiktok": "TikTok", "instagram": "Instagram", "threads": "Threads", "youtube": "YouTube", "facebook": "Facebook"}

CSS = """:root{--prusia:#0C1E3F;--tiza:#F4F6F9;--zafiro:#1B52BA;--bermellon:#DC4A38;--denim:#CBD5E1;--pizarra:#55657a}
*{box-sizing:border-box}body{font-family:Inter,Roboto,system-ui,sans-serif;background:var(--tiza);color:var(--prusia);margin:0;line-height:1.5}
a{color:var(--zafiro)}header.sitio{background:#fff;border-bottom:1px solid var(--denim);position:sticky;top:0;z-index:5}
.barra{max-width:1080px;margin:0 auto;padding:10px 24px;display:flex;align-items:center;gap:18px;flex-wrap:wrap}
.marca{display:flex;align-items:center;text-decoration:none}.marca img{height:46px}
.lema{font-size:14px;color:var(--pizarra);border-left:2px solid var(--denim);padding-left:12px}
nav{margin-left:auto;display:flex;gap:4px;flex-wrap:wrap}nav a{text-decoration:none;color:var(--prusia);font-size:15px;padding:6px 10px;border-radius:4px}
nav a:hover,nav a.activo{background:var(--tiza);color:var(--zafiro)}
nav .grupo{position:relative}nav .grupo>button{font:inherit;font-size:15px;background:none;border:0;color:var(--prusia);padding:6px 10px;border-radius:4px;cursor:pointer}
nav .grupo>button:hover,nav .grupo>button.activo,nav .grupo:focus-within>button{background:var(--tiza);color:var(--zafiro)}
nav .sub{display:none;position:absolute;right:0;top:100%;min-width:180px;background:#fff;border:1px solid var(--denim);border-radius:8px;box-shadow:0 10px 24px rgba(12,30,63,.12);padding:6px;z-index:9}
nav .sub a{display:block}nav .grupo:hover .sub,nav .grupo:focus-within .sub{display:block}
main{max-width:1080px;margin:0 auto;padding:36px 24px 70px}main.lectura{max-width:860px}
h1{font-size:34px;line-height:1.15;margin:.2em 0}h2{font-size:21px;margin-top:2em;border-top:3px solid var(--zafiro);padding-top:.6em}
.cod{color:var(--pizarra);letter-spacing:.06em;font-size:13px;text-transform:uppercase}.id{text-transform:none}
.preg{font-size:21px;background:var(--prusia);color:var(--tiza);padding:18px 22px;border-radius:6px}
table{border-collapse:collapse;width:100%;font-size:15px}td,th{border-bottom:1px solid var(--denim);padding:6px 8px;text-align:left;vertical-align:top}
code{background:#e6eaf0;padding:2px 5px;border-radius:3px;font-size:13px;word-break:break-all}li{margin:.35em 0}
video,.vertical{width:100%;max-width:340px;border-radius:10px;background:#000;display:block}
.boton{display:inline-block;padding:9px 16px;border-radius:6px;text-decoration:none;font-weight:600;font-size:15px;margin:6px 8px 0 0;border:1px solid var(--zafiro)}
.boton.lleno{background:var(--zafiro);color:#fff}.boton.borde{color:var(--zafiro);background:#fff}
.heroe{background:#fff;border-bottom:1px solid var(--denim)}.heroe .in{max-width:1080px;margin:0 auto;padding:44px 24px;display:grid;grid-template-columns:1.25fr 1fr;gap:44px;align-items:center}
.heroe .sobre{font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:var(--bermellon);font-weight:700}
.heroe h1{font-size:40px;margin:.25em 0 .3em}.heroe .pregunta{font-size:20px;color:#2c3b57;margin:.2em 0 .8em}
.heroe .hallazgo{font-size:17px;border-left:4px solid var(--zafiro);padding-left:14px;margin:0 0 1em}
.heroe .marco{justify-self:end;width:100%;max-width:380px;border-radius:14px;overflow:hidden;box-shadow:0 18px 40px rgba(12,30,63,.18);border:1px solid var(--denim)}
.heroe .marco img{width:100%;display:block}
.tarjetas{display:grid;grid-template-columns:repeat(auto-fill,minmax(230px,1fr));gap:18px;padding:0;list-style:none}
.tarjeta{background:#fff;border:1px solid var(--denim);border-radius:10px;overflow:hidden;margin:0}.tarjeta a{text-decoration:none;color:var(--prusia);display:block}
.tarjeta .img{height:230px;background:var(--tiza) center top/cover no-repeat;border-bottom:1px solid var(--denim)}.tarjeta .tx{padding:12px 14px 16px}
.tarjeta .t{font-weight:700;font-size:17px;margin:.3em 0;line-height:1.25}
.etiqueta{display:inline-block;font-size:12px;padding:2px 8px;border-radius:10px;background:var(--tiza);color:var(--zafiro)}.etiqueta.car{color:var(--bermellon)}
.vacio{color:var(--pizarra)}
footer.sitio{background:var(--prusia);color:var(--tiza)}footer.sitio .in{max-width:1080px;margin:0 auto;padding:28px 24px;display:flex;gap:24px;align-items:center;flex-wrap:wrap}
footer.sitio img.lg{height:54px}footer.sitio img.pt{height:54px;border-radius:4px}footer.sitio p{margin:0;font-size:14px;color:var(--denim)}
footer.sitio .lm{font-size:18px;color:#fff;font-weight:700}
.ficha{display:grid;grid-template-columns:1fr 300px;gap:32px;align-items:start}.ficha .portada{width:100%;border-radius:6px;box-shadow:0 12px 30px rgba(12,30,63,.16);border:1px solid var(--denim)}
.flecha{position:fixed;top:50%;transform:translateY(-50%);width:48px;height:48px;border-radius:50%;background:#fff;border:1px solid var(--denim);box-shadow:0 6px 18px rgba(12,30,63,.15);display:flex;align-items:center;justify-content:center;font-size:24px;text-decoration:none;color:var(--prusia);z-index:6}
.flecha:hover{background:var(--zafiro);color:#fff}.flecha.izq{left:18px}.flecha.der{right:18px}
.pasos{display:flex;justify-content:space-between;gap:16px;margin-top:2.5em;border-top:1px solid var(--denim);padding-top:1em}.pasos a{text-decoration:none;max-width:48%}.pasos .r{text-align:right;margin-left:auto}
.pasos small{display:block;color:var(--pizarra);font-size:12px;letter-spacing:.06em;text-transform:uppercase}
@media(max-width:760px){nav .sub{left:0;right:auto}.flecha{top:auto;bottom:16px;transform:none}.ficha{grid-template-columns:1fr}.ficha .portada{max-width:260px}.heroe .in{grid-template-columns:1fr}.heroe .marco{justify-self:start;max-width:300px}nav{margin-left:0}.heroe h1{font-size:30px}}"""

# Menú: Inicio · Datos que cuentan (Expedientes, Videos, Carruseles) · Contratación pública (visualizador SECOP)
MENU = [("index.html#inicio", "Inicio", None),
        (None, "Datos que cuentan", [("index.html#expedientes", "Expedientes"), ("index.html#videos", "Videos"),
                                     ("index.html#carruseles", "Carruseles")]),
        ("secop.html", "Contratación pública", None)]


def menu_html(activo=""):
    out = []
    for h, t, sub in MENU:
        if not sub:
            out.append(f"<a href='{h}'{' class=activo' if t == activo else ''}>{t}</a>")
            continue
        dentro = activo == t or any(st == activo for _, st in sub)
        items = "".join(f"<a href='{sh}'{' class=activo' if st == activo else ''}>{st}</a>" for sh, st in sub)
        out.append(f"<div class='grupo'><button type='button' class='{'activo' if dentro else ''}' aria-haspopup='true'>{t} <span aria-hidden='true'>&#9662;</span></button>"
                   f"<div class='sub' role='menu'>{items}</div></div>")
    return "".join(out)


def cabecera(titulo, activo="", extra_css=""):
    nav = menu_html(activo)
    return (f"<!doctype html><html lang='es'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{E(titulo)} · Data Colombia</title><link rel='icon' href='assets/patron.png'><style>{CSS}{extra_css}</style></head><body>"
            f"<header class='sitio'><div class='barra'><a class='marca' href='index.html#inicio'><img src='assets/logo-navy.png' alt='Data Colombia'></a>"
            f"<span class='lema'>Datos que cuentan</span><nav>{nav}</nav></div></header>")


PIE = ("<footer class='sitio'><div class='in'><img class='lg' src='assets/logo-blanco.png' alt='Data Colombia'>"
       "<div><div class='lm'>Datos que cuentan.</div><p>Data Colombia explica Colombia a través de sus datos abiertos. "
       "Cada pieza tiene un expediente con sus fuentes oficiales, el método y sus limitaciones.</p></div></div></footer></body></html>")

NAV_JS = """<script>
(async () => {
  const actual = location.pathname.split('/').pop().replace('.html', '');
  let L = [];
  try { L = await (await fetch('fichas.json', {cache: 'no-store'})).json(); } catch (e) { return; }
  const i = L.findIndex(x => x.codigo === actual);
  if (i < 0) return;
  const ant = L[i + 1], sig = L[i - 1];  // la lista va de la más reciente a la más antigua
  const a = (x, cls, txt) => x ? `<a class="${cls}" href="${x.codigo}.html" title="${x.titulo.replace(/"/g, '&quot;')}">${txt}</a>` : '';
  document.body.insertAdjacentHTML('beforeend', a(ant, 'flecha izq', '&#8592;') + a(sig, 'flecha der', '&#8594;'));
  const p = document.getElementById('pasos');
  if (p) p.innerHTML = (ant ? `<a href="${ant.codigo}.html"><small>&#8592; Anterior</small>${ant.titulo}</a>` : '') +
                       (sig ? `<a class="r" href="${sig.codigo}.html"><small>Siguiente &#8594;</small>${sig.titulo}</a>` : '');
  document.addEventListener('keydown', e => {
    if (e.key === 'ArrowLeft' && ant) location.href = ant.codigo + '.html';
    if (e.key === 'ArrowRight' && sig) location.href = sig.codigo + '.html';
  });
})();
</script>"""


def cargar(codigo):
    for base, nombre, tipo in (("episodios", "guion.json", "video"), ("carruseles", "carrusel.json", "carrusel")):
        p = os.path.join(RAIZ, base, codigo, nombre)
        if os.path.exists(p):
            return json.load(open(p)), os.path.dirname(p), tipo
    p = os.path.join(RAIZ, "archivo", "legado", f"{codigo}.json")
    if os.path.exists(p):
        g = json.load(open(p))
        return g, None, g.get("tipo", "video")
    raise SystemExit(f"No existe el episodio, carrusel o registro de {codigo}")


def consulta_info(ruta):
    p = os.path.join(RAIZ, ruta) if ruta else None
    if not p or not os.path.exists(p):
        return None
    d = json.load(open(p))
    return {"params": d.get("consulta", {}).get("params"), "url": d.get("url"), "extraido": d.get("extraido", "")[:16].replace("T", " "),
            "filas": len(d.get("filas", [])), "meta": d.get("meta", {})}


def historial(codigo):
    try:
        return next((v for v in json.load(open(os.path.join(RAIZ, "estado", "historial.json")))["videos"] if v.get("codigo") == codigo), {})
    except Exception:  # noqa: BLE001
        return {}


def fecha_publicacion(codigo):
    """Fecha en que salió en redes (Buffer), en hora de Bogotá; vacía si no se ha publicado."""
    pub_p = os.path.join(RAIZ, "archivo", "medios", "publicaciones.json")
    env = (json.load(open(pub_p)).get(codigo, {}) if os.path.exists(pub_p) else {}).get("enviado") or {}
    fechas = sorted(v for v in env.values() if v)
    if not fechas:
        return ""
    from datetime import timedelta, timezone
    return datetime.fromisoformat(fechas[0].replace("Z", "+00:00")).astimezone(timezone(timedelta(hours=-5))).strftime("%Y-%m-%d")


def enlaces_de(codigo, g, carpeta):
    est_p = os.path.join(carpeta, "estado.json") if carpeta else ""
    est = json.load(open(est_p)) if est_p and os.path.exists(est_p) else {}
    pub_p = os.path.join(RAIZ, "archivo", "medios", "publicaciones.json")
    L = dict((json.load(open(pub_p)).get(codigo, {}) if os.path.exists(pub_p) else {}).get("enlaces") or {})
    L.update({k: v for k, v in (g.get("enlaces") or est.get("enlaces_publicados") or est.get("enlaces") or {}).items() if v})
    return {k: L[k] for k in RED if L.get(k)}


def imagen(codigo, g, carpeta, tipo, salida, cfg):
    """La imagen destacada: elegida a mano (archivo/destacadas) o la vista previa de la escena con la gráfica más vistosa."""
    os.makedirs(os.path.join(salida, "img"), exist_ok=True)
    dst = os.path.join(salida, "img", f"{codigo}.jpg")
    man = os.path.join(RAIZ, "archivo", "destacadas", f"{codigo}.jpg")
    if os.path.exists(man):
        shutil.copy(man, dst)
        return f"img/{codigo}.jpg"
    if tipo == "carrusel":
        d = g.get("diapositivas", [])
        i = next((k for k, x in enumerate(d) if x.get("barras")), 0)
        return f"{cfg['pages_carruseles']}{codigo}/slide_{i + 1:02d}.jpg"
    prev = os.path.join(carpeta, "preview") if carpeta else ""
    if prev and os.path.isdir(prev):
        fotos = sorted(f for f in os.listdir(prev) if f.endswith(".jpg"))
        dj = os.path.join(carpeta, "cuerpo", "datos.json")
        tarjetas = json.load(open(dj)).get("tarjetas", []) if os.path.exists(dj) else []
        mejor, rango = 0, len(PRIORIDAD)
        for k, t in enumerate(tarjetas):
            r = next((PRIORIDAD.index(p) for p in PRIORIDAD if t.get(p)), len(PRIORIDAD))
            if r < rango:
                mejor, rango = k, r
        if fotos:
            shutil.copy(os.path.join(prev, fotos[min(mejor + 1, len(fotos) - 1)]), dst)  # la foto 00 es la portada
            return f"img/{codigo}.jpg"
    return ""


def portada(codigo, carpeta, salida, img):
    """Portada tipo etiqueta (la que aparece en los perfiles de TikTok e Instagram) para el detalle de la pieza."""
    os.makedirs(os.path.join(salida, "img"), exist_ok=True)
    dst = os.path.join(salida, "img", f"{codigo}_portada.jpg")
    fuentes = [os.path.join(RAIZ, "archivo", "portadas", f"{codigo}.jpg")]
    if carpeta:
        fuentes.append(os.path.join(carpeta, "portada.jpg"))
        png = os.path.join(RAIZ, "build", codigo, "portada.png")
        if os.path.exists(png) and not os.path.exists(fuentes[-1]):  # recorta la etiqueta de la portada de 1080×1920 (se guarda con el episodio)
            import subprocess
            subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", png, "-vf", "crop=1003:1433:38:118,scale=720:-1", "-q:v", "2", fuentes[-1]])
        prev = os.path.join(carpeta, "preview")
        if os.path.isdir(prev):
            fotos = sorted(f for f in os.listdir(prev) if f.startswith("00_") and f.endswith(".jpg"))
            if fotos:
                fuentes.append(os.path.join(prev, fotos[0]))
    for f in fuentes:
        if os.path.exists(f):
            shutil.copy(f, dst)
            return f"img/{codigo}_portada.jpg"
    return img


def hallazgos_de(g, carpeta, ex):
    hall = ex.get("hallazgos") or g.get("hallazgos")
    if hall:
        return hall
    dj = os.path.join(carpeta, "cuerpo", "datos.json") if carpeta else ""
    tarjetas = json.load(open(dj)).get("tarjetas", []) if dj and os.path.exists(dj) else g.get("diapositivas", [])
    out = []
    for t in tarjetas:
        if t.get("big") is not None:
            v = f"{t.get('pre', '')}{t['big']:,.{t.get('dec', 0)}f}{t.get('suf', '')}".replace(",", "X").replace(".", ",").replace("X", ".")
            out.append(f"{t.get('ov', '')}: {v} {t.get('desc', '')}".strip())
        elif t.get("frase") or t.get("texto"):
            out.append((t.get("frase") or t.get("texto")).replace("[", "").replace("]", ""))
    return out


def construir(codigo, salida):
    g, carpeta, tipo = cargar(codigo)
    cfg = json.load(open(os.path.join(RAIZ, "config", "config.json")))
    ex = g.get("expediente", {})
    prod_p = os.path.join(carpeta, "produccion.json") if carpeta else ""
    prod = json.load(open(prod_p)) if prod_p and os.path.exists(prod_p) else {}
    h = historial(codigo)
    titulo = (g.get("titulo") or " ".join(g.get("portada", {}).get("titulo", [])) or (g.get("diapositivas") or [{}])[0].get("titulo", "")
              or g.get("tema", codigo))
    cod_ed = prod.get("codigo_editorial", codigo)
    fecha = fecha_publicacion(codigo) or str(g.get("fecha") or h.get("fecha") or g.get("publicar_en") or "")[:10]
    preg = ex.get("pregunta") or g.get("pregunta") or ""
    os.makedirs(os.path.join(salida, "fichas"), exist_ok=True)
    img = imagen(codigo, g, carpeta, tipo, salida, cfg)
    por = portada(codigo, carpeta, salida, img) if tipo == "video" else img
    enl = enlaces_de(codigo, g, carpeta)
    hall = hallazgos_de(g, carpeta, ex)

    L = [cabecera(f"Expediente {codigo}", "Expedientes"), "<main class='lectura'><div class='ficha'><div>",
         f"<div class='cod'>Expediente {E(cod_ed)} · {'Video' if tipo == 'video' else 'Carrusel'} · {E(fecha)}</div><h1>{E(titulo)}</h1>",
         f"<p>{E(g.get('tema', ''))} · {E(g.get('territorio', '') or 'Colombia')}</p>"]
    if preg:
        L.append(f"<p class='preg'>{E(preg)}</p>")
    if enl:
        L.append("<p>" + "".join(f"<a class='boton borde' href='{E(v)}'>Ver en {RED[k]}</a>" for k, v in enl.items()) + "</p>")
    L.append("</div>" + (f"<img class='portada' src='{E(por)}' alt='Portada de {E(titulo)}'>" if por else "") + "</div>")
    L += ["<h2>Hallazgos</h2><ul>"] + [f"<li>{E(x)}</li>" for x in hall] + ["</ul>"]
    L.append("<h2>Fuentes y consultas</h2><table><tr><th>Entidad emisora</th><th>Conjunto de datos</th><th>Consulta</th></tr>")
    for f in g.get("fuentes", []):
        ds = f.get("dataset", "")
        ci = consulta_info(f.get("consulta"))
        nombre = (ci or {}).get("meta", {}).get("nombre") or f.get("nombre") or ds or "Conjunto de datos"
        url = f.get("url") or (f"https://www.datos.gov.co/d/{ds}" if ds else "")
        act = (ci or {}).get("meta", {}).get("actualizado", "")[:10]
        if ci and ci.get("url"):
            consulta = (f"<code>{E(json.dumps(ci['params'], ensure_ascii=False))}</code><br>{ci['filas']} filas · extraído {E(ci['extraido'])} · "
                        f"<a href='{E(ci['url'])}'>repetir la consulta</a>")
        else:
            consulta = E(g.get("nota_consulta") or "Consulta no archivada; el enlace abre el conjunto completo.")
        conj = f"<a href='{E(url)}'>{E(nombre)}</a>" if url else E(nombre)
        L.append(f"<tr><td>{E(f.get('entidad', ''))}</td><td>{conj}<br><span class='cod id'>{E(ds)}{' · actualizado ' + E(act) if act else ''}</span></td>"
                 f"<td>{consulta}</td></tr>")
    L.append("</table>")
    metodo = ex.get("metodo") or g.get("metodo") or g.get("portada", {}).get("lectura", "").replace("<br/>", " ")
    if metodo:
        L += ["<h2>Método</h2>", f"<p>{E(metodo)}</p>"]
    lim = ex.get("limitaciones") or g.get("limitaciones") or []
    L.append("<h2>Limitaciones</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in lim) +
             ("" if lim else "<li>Las cifras corresponden a los registros publicados en la fecha de consulta y pueden actualizarse.</li>") + "</ul>")
    L.append("<h2>La pieza</h2>")
    poster = f" poster='{E(por)}'" if por else ""
    med = os.path.join(RAIZ, "archivo", "medios", f"{codigo}.mp4")
    if tipo == "video" and os.path.exists(med):
        os.makedirs(os.path.join(salida, "medios"), exist_ok=True)
        shutil.copy(med, os.path.join(salida, "medios", f"{codigo}.mp4"))
        L.append(f"<video controls preload='none'{poster} src='medios/{E(codigo)}.mp4'></video>")
    elif tipo == "video" and carpeta:
        L.append(f"<video controls preload='none'{poster} src='{E(cfg['pages_base'] + codigo + '.mp4')}'></video>")
    elif img and tipo == "carrusel":
        L.append(f"<img class='vertical' src='{E(img)}' alt='{E(titulo)}'>")
    if g.get("escenas"):
        L.append("<p><b>Narración:</b> " + E(" ".join(e.get("narracion") or e.get("texto", "") for e in g["escenas"])) + "</p>")
    if g.get("texto_publicacion"):
        L.append("<p><b>Texto de publicación:</b><br>" + E(g["texto_publicacion"]).replace("\n", "<br>") + "</p>")
    corr = ex.get("correcciones") or []
    if corr:
        L.append("<h2>Correcciones y actualizaciones</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in corr) + "</ul>")
    L.append(f"<p class='cod' style='margin-top:3em'>Expediente actualizado el {datetime.now().strftime('%Y-%m-%d')}. "
             "Data Colombia no modifica los registros originales.</p><nav class='pasos' id='pasos'></nav></main>" + NAV_JS + PIE)
    open(os.path.join(salida, f"{codigo}.html"), "w").write("\n".join(L))
    json.dump({"codigo": codigo, "codigo_editorial": cod_ed, "tipo": tipo, "titulo": titulo, "tema": g.get("tema", ""), "pregunta": preg,
               "hallazgo": (ex.get("hallazgos") or g.get("hallazgos") or [None])[0] or h.get("hallazgo") or (hall[0] if hall else ""), "fecha": fecha, "imagen": img, "enlaces": enl},
              open(os.path.join(salida, "fichas", f"{codigo}.json"), "w"), ensure_ascii=False)
    indice(salida)
    print(os.path.join(salida, f"{codigo}.html"))


def indice(salida):
    shutil.copytree(os.path.join(RAIZ, "kit", "expediente"), os.path.join(salida, "assets"), dirs_exist_ok=True)
    fichas = [json.load(open(os.path.join(salida, "fichas", f))) for f in os.listdir(os.path.join(salida, "fichas"))
              if os.path.exists(os.path.join(salida, f[:-5] + ".html"))]
    fichas.sort(key=lambda x: (x.get("fecha") or "", x["codigo"]), reverse=True)
    json.dump([{"codigo": x["codigo"], "titulo": x["titulo"]} for x in fichas], open(os.path.join(salida, "fichas.json"), "w"), ensure_ascii=False)

    def tarjetas(lst):
        if not lst:
            return "<p class='vacio'>Todavía no hay piezas publicadas en esta sección.</p>"
        out = []
        for x in lst:
            car = x["tipo"] == "carrusel"
            out.append(f"<li class='tarjeta'><a href='{E(x['codigo'])}.html'><div class='img' style=\"background-image:url('{E(x.get('imagen') or 'assets/patron.png')}')\"></div>"
                       f"<div class='tx'><span class='etiqueta{' car' if car else ''}'>{'Carrusel' if car else 'Video'} · {E(x.get('codigo_editorial') or x['codigo'])}</span>"
                       f"<div class='t'>{E(x['titulo'])}</div><div class='cod'>{E(x.get('fecha') or '')}</div></div></a></li>")
        return "<ul class='tarjetas'>" + "".join(out) + "</ul>"

    H = [cabecera("Expedientes de datos", "Inicio")]
    if fichas:
        r = fichas[0]
        botones = f"<a class='boton lleno' href='{E(r['codigo'])}.html'>Ver el expediente</a>" + "".join(
            f"<a class='boton borde' href='{E(v)}'>Ver en {RED[k]}</a>" for k, v in (r.get("enlaces") or {}).items() if k in ("tiktok", "instagram"))
        preg = f"<p class='pregunta'>{E(r['pregunta'])}</p>" if r.get("pregunta") else ""
        hall = f"<p class='hallazgo'>{E(r['hallazgo'])}</p>" if r.get("hallazgo") else ""
        H.append(f"<section class='heroe' id='inicio'><div class='in'><div><div class='sobre'>Publicación más reciente · {E(r.get('fecha') or '')}</div>"
                 f"<h1>{E(r['titulo'])}</h1>{preg}{hall}{botones}</div>"
                 f"<a class='marco' href='{E(r['codigo'])}.html'><img src='{E(r.get('imagen') or 'assets/patron.png')}' alt='{E(r['titulo'])}'></a></div></section>")
    H += ["<main>", "<h2 id='expedientes'>Expedientes recientes</h2>", tarjetas(fichas[1:7] if len(fichas) > 1 else fichas),
          "<h2 id='videos'>Videos</h2>", tarjetas([x for x in fichas if x["tipo"] == "video"]),
          "<h2 id='carruseles'>Carruseles</h2>", tarjetas([x for x in fichas if x["tipo"] == "carrusel"]), "</main>", PIE]
    open(os.path.join(salida, "index.html"), "w").write("".join(H))
    visualizador_secop(salida)


def visualizador_secop(salida):
    """secop.html: visualizador de contratación pública (SECOP Integrado, rpmr-utcd), consultado en vivo desde el navegador."""
    base = os.path.join(RAIZ, "kit", "visualizador")
    css = open(os.path.join(base, "secop.css")).read()
    cuerpo = open(os.path.join(base, "secop.html")).read()
    cfg_ruta = os.path.join(RAIZ, "config", "visualizador.json")
    cfg = json.load(open(cfg_ruta)) if os.path.exists(cfg_ruta) else {}
    resp = cfg.get("responsable") or {}
    politica = bool(resp.get("nombre") and resp.get("correo"))
    registro = bool(cfg.get("google_client_id") and cfg.get("registro_url") and politica)  # sin política publicada no se piden datos
    publico = {"google_client_id": cfg.get("google_client_id", "") if registro else "", "registro_url": cfg.get("registro_url", "") if registro else "",
               "politica_version": cfg.get("politica_version", ""), "politica_url": "privacidad.html" if politica else ""}
    conf = "<script>window.VZ = " + json.dumps(publico, ensure_ascii=False) + ";</script>"
    open(os.path.join(salida, "secop.html"), "w").write(
        cabecera("Contratación pública", "Contratación pública", css) + conf + cuerpo + PIE)
    if politica:
        tpl = open(os.path.join(base, "privacidad.html")).read()
        for k, v in {"nombre": resp.get("nombre", ""), "documento": resp.get("documento", ""), "correo": resp.get("correo", ""),
                     "ciudad": resp.get("ciudad", "Colombia"), "telefono": resp.get("telefono", "") or "no disponible", "version": cfg.get("politica_version", "")}.items():
            tpl = tpl.replace("{{" + k + "}}", E(v))
        open(os.path.join(salida, "privacidad.html"), "w").write(cabecera("Política de tratamiento de datos") + tpl + PIE)


if __name__ == "__main__":
    construir(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(RAIZ, "build", "expedientes"))
