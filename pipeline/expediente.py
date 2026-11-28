"""Expediente de datos de un episodio o carrusel: pregunta, fuentes, consultas, cálculo, hallazgos, limitaciones y piezas.

Uso: python pipeline/expediente.py DC-013 [salida_dir]
Escribe <salida_dir>/DC-013.html (por defecto build/expedientes/) y actualiza <salida_dir>/index.html.
Se publica en GitHub Pages: https://diegopenia.github.io/datacolombia-pipeline/expedientes/DC-013.html
Lee del guion (o carrusel.json) el bloque opcional "expediente": {"pregunta", "metodo", "hallazgos": [...], "limitaciones": [...], "correcciones": [...]}.
"""
import html, json, os, sys
from datetime import datetime

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
E = html.escape

CSS = """:root{--prusia:#0C1E3F;--tiza:#F4F6F9;--zafiro:#1B52BA;--bermellon:#DC4A38;--denim:#CBD5E1;--pizarra:#55657a}
*{box-sizing:border-box}body{font-family:Inter,Roboto,system-ui,sans-serif;background:var(--tiza);color:var(--prusia);margin:0;line-height:1.5}
a{color:var(--zafiro)}header.sitio{background:#fff;border-bottom:1px solid var(--denim);position:sticky;top:0;z-index:5}
.barra{max-width:1040px;margin:0 auto;padding:10px 24px;display:flex;align-items:center;gap:18px;flex-wrap:wrap}
.marca{display:flex;align-items:center;gap:12px;text-decoration:none;color:var(--prusia)}.marca img{height:46px}
.lema{font-size:14px;color:var(--pizarra);border-left:2px solid var(--denim);padding-left:12px}
nav{margin-left:auto;display:flex;gap:4px;flex-wrap:wrap}nav a{text-decoration:none;color:var(--prusia);font-size:15px;padding:6px 10px;border-radius:4px}
nav a:hover,nav a.activo{background:var(--tiza);color:var(--zafiro)}
main{max-width:860px;margin:0 auto;padding:36px 24px 70px}h1{font-size:34px;line-height:1.15;margin:.2em 0}
h2{font-size:21px;margin-top:2em;border-top:3px solid var(--zafiro);padding-top:.6em}
.cod{color:var(--pizarra);letter-spacing:.06em;font-size:13px;text-transform:uppercase}
.preg{font-size:22px;background:var(--prusia);color:var(--tiza);padding:18px 22px;border-radius:6px}
table{border-collapse:collapse;width:100%;font-size:15px}td,th{border-bottom:1px solid var(--denim);padding:6px 8px;text-align:left;vertical-align:top}
code{background:#e6eaf0;padding:2px 5px;border-radius:3px;font-size:13px;word-break:break-all}li{margin:.35em 0}
video{width:100%;max-width:360px;border-radius:8px;background:#000}
.heroe{background:#fff;border-bottom:1px solid var(--denim)}.heroe .in{max-width:1040px;margin:0 auto;padding:48px 24px;display:grid;grid-template-columns:1.3fr 1fr;gap:40px;align-items:center}
.heroe img.logo{width:280px;max-width:80%}.heroe .grande{font-size:30px;font-weight:700;margin:.5em 0 .3em}.heroe p{font-size:17px;color:#2c3b57}
.heroe img.patron{width:100%;max-width:360px;justify-self:end;border-radius:6px}
.tarjetas{display:grid;grid-template-columns:repeat(auto-fill,minmax(240px,1fr));gap:16px;padding:0;list-style:none}
.tarjeta{background:#fff;border:1px solid var(--denim);border-radius:8px;padding:16px;margin:0}.tarjeta a{text-decoration:none;color:var(--prusia)}
.tarjeta .t{font-weight:700;font-size:17px;margin:.3em 0}.etiqueta{display:inline-block;font-size:12px;padding:2px 8px;border-radius:10px;background:var(--tiza);color:var(--zafiro)}
.etiqueta.car{color:var(--bermellon)}.vacio{color:var(--pizarra)}
footer.sitio{background:var(--prusia);color:var(--tiza);margin-top:40px}footer.sitio .in{max-width:1040px;margin:0 auto;padding:28px 24px;display:flex;gap:24px;align-items:center;flex-wrap:wrap}
footer.sitio img{height:54px}footer.sitio p{margin:0;font-size:14px;color:var(--denim)}footer.sitio .lm{font-size:18px;color:#fff;font-weight:700}
@media(max-width:720px){.heroe .in{grid-template-columns:1fr}.heroe img.patron{justify-self:start;max-width:220px}nav{margin-left:0}}"""

MENU = [("index.html#inicio", "Inicio"), ("index.html#expedientes", "Expedientes"), ("index.html#videos", "Videos"),
        ("index.html#carruseles", "Carruseles"), ("index.html#metodo", "Cómo trabajamos")]


def cabecera(titulo, activo=""):
    nav = "".join(f"<a href='{h}'{' class=activo' if t == activo else ''}>{t}</a>" for h, t in MENU)
    return (f"<!doctype html><html lang='es'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>"
            f"<title>{E(titulo)} · Data Colombia</title><link rel='icon' href='assets/patron.png'><style>{CSS}</style></head><body>"
            f"<header class='sitio'><div class='barra'><a class='marca' href='index.html#inicio'><img src='assets/logo-navy.png' alt='Data Colombia'></a>"
            f"<span class='lema'>Datos que cuentan</span><nav>{nav}</nav></div></header>")


PIE = ("<footer class='sitio'><div class='in'><img src='assets/logo-blanco.png' alt='Data Colombia'><div><div class='lm'>Datos que cuentan.</div>"
       "<p>Data Colombia explica Colombia a través de sus datos abiertos. Fuentes oficiales en www.datos.gov.co; consultas reproducibles y limitaciones en cada expediente.</p>"
       "</div></div></footer></body></html>")



def cargar(codigo):
    for base, nombre, tipo in (("episodios", "guion.json", "video"), ("carruseles", "carrusel.json", "carrusel")):
        p = os.path.join(RAIZ, base, codigo, nombre)
        if os.path.exists(p):
            return json.load(open(p)), os.path.join(RAIZ, base, codigo), tipo
    raise SystemExit(f"No existe el episodio o carrusel {codigo}")


def consulta_info(ruta):
    p = os.path.join(RAIZ, ruta) if ruta else None
    if not p or not os.path.exists(p):
        return None
    d = json.load(open(p))
    return {"nombre": d.get("consulta", {}).get("nombre"), "params": d.get("consulta", {}).get("params"), "url": d.get("url"),
            "extraido": d.get("extraido", "")[:16].replace("T", " "), "filas": len(d.get("filas", [])), "meta": d.get("meta", {})}


def fecha_pub(codigo, g):
    """Fecha real de publicación (historial) o, si no se ha publicado, la programada."""
    try:
        for v in json.load(open(os.path.join(RAIZ, "estado", "historial.json")))["videos"]:
            if v.get("codigo") == codigo and v.get("fecha"):
                return str(v["fecha"])[:10]
    except Exception:  # noqa: BLE001
        pass
    return (g.get("publicar_en") or "")[:10]


def construir(codigo, salida):
    g, carpeta, tipo = cargar(codigo)
    ex = g.get("expediente", {})
    cfg = json.load(open(os.path.join(RAIZ, "config", "config.json")))
    prod_p = os.path.join(carpeta, "produccion.json")
    prod = json.load(open(prod_p)) if os.path.exists(prod_p) else {}
    titulo = " ".join(g.get("portada", {}).get("titulo", [])) or (g.get("diapositivas") or [{}])[0].get("titulo", "") or g.get("tema", codigo)
    cod_ed = prod.get("codigo_editorial", codigo)
    L = [cabecera(f"Expediente {codigo}", "Expedientes"), "<main>",
         f"<div class='cod'>Expediente {E(cod_ed)} · {'Video' if tipo == 'video' else 'Carrusel'}</div><h1>{E(titulo)}</h1>",
         f"<p>{E(g.get('tema', ''))} · {E(g.get('territorio', '') or 'Colombia')} · {'Video' if tipo == 'video' else 'Carrusel'}</p>"]
    preg = ex.get("pregunta") or g.get("pregunta")
    if preg:
        L.append(f"<p class='preg'>{E(preg)}</p>")
    # Hallazgos: los del expediente o las cifras de pantalla
    L.append("<h2>Hallazgos</h2><ul>")
    hall = ex.get("hallazgos")
    if not hall:
        dj = os.path.join(carpeta, "cuerpo", "datos.json")
        tarjetas = json.load(open(dj)).get("tarjetas", []) if os.path.exists(dj) else g.get("diapositivas", [])
        hall = []
        for t in tarjetas:
            if t.get("big") is not None:
                v = f"{t.get('pre', '')}{t['big']:,.{t.get('dec', 0)}f}{t.get('suf', '')}".replace(",", "X").replace(".", ",").replace("X", ".")
                hall.append(f"{t.get('ov', '')}: {v} {t.get('desc', '')}".strip())
            elif t.get("frase") or t.get("texto"):
                hall.append((t.get("frase") or t.get("texto")).replace("[", "").replace("]", ""))
    L += [f"<li>{E(h)}</li>" for h in hall] + ["</ul>"]
    # Fuentes y consultas
    L.append("<h2>Fuentes y consultas</h2><table><tr><th>Entidad emisora</th><th>Conjunto de datos</th><th>Consulta (SoQL)</th></tr>")
    for f in g.get("fuentes", []):
        ds = f.get("dataset", "")
        ci = consulta_info(f.get("consulta"))
        nombre_ds = (ci or {}).get("meta", {}).get("nombre", ds)
        act = (ci or {}).get("meta", {}).get("actualizado", "")[:10]
        consulta = (f"<code>{E(json.dumps(ci['params'], ensure_ascii=False))}</code><br>{ci['filas']} filas · extraído {E(ci['extraido'])} · "
                    f"<a href='{E(ci['url'])}'>repetir la consulta</a>") if ci and ci.get("url") else "—"
        L.append(f"<tr><td>{E(f.get('entidad', ''))}</td><td><a href='https://www.datos.gov.co/d/{E(ds)}'>{E(nombre_ds)}</a><br><span class='cod' style='text-transform:none'>{E(ds)}"
                 f"{' · actualizado ' + E(act) if act else ''}</span></td><td>{consulta}</td></tr>")
    L.append("</table>")
    # Método y limitaciones
    metodo = ex.get("metodo") or g.get("portada", {}).get("lectura", "").replace("<br/>", " ")
    if metodo:
        L += ["<h2>Método</h2>", f"<p>{E(metodo)}</p>"]
    lim = ex.get("limitaciones") or []
    L.append("<h2>Limitaciones</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in lim) +
             ("" if lim else "<li>Las cifras corresponden a los registros publicados en la fecha de consulta y pueden actualizarse.</li>") + "</ul>")
    # Piezas publicadas
    L.append("<h2>Piezas</h2>")
    if tipo == "video":
        url = cfg["pages_base"] + codigo + ".mp4"
        L.append(f"<video controls preload='none' poster='{E(cfg['pages_base'] + codigo + '.png')}' src='{E(url)}'></video>")
        if g.get("escenas"):
            L.append("<p><b>Narración:</b> " + E(" ".join(e.get("narracion") or e.get("texto", "") for e in g["escenas"])) + "</p>")
    else:
        L.append(f"<p><a href='{E(cfg['pages_carruseles'] + codigo + '/slide_01.jpg')}'>Diapositivas del carrusel</a></p>")
    if g.get("texto_publicacion"):
        L.append("<p><b>Texto de publicación:</b><br>" + E(g["texto_publicacion"]).replace("\n", "<br>") + "</p>")
    est_p = os.path.join(carpeta, "estado.json")
    est = json.load(open(est_p)) if os.path.exists(est_p) else {}
    links = {k: v for k, v in (est.get("enlaces_publicados") or est.get("enlaces") or {}).items() if v}
    if links:
        L.append("<ul>" + "".join(f"<li><a href='{E(v)}'>{E(k)}</a></li>" for k, v in links.items()) + "</ul>")
    corr = ex.get("correcciones") or []
    if corr:
        L.append("<h2>Correcciones y actualizaciones</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in corr) + "</ul>")
    L.append(f"<p class='cod' style='margin-top:3em'>Expediente generado el {datetime.now().strftime('%Y-%m-%d')}. Data Colombia no modifica los registros originales: "
             "las cifras se recalculan con código a partir de las consultas de esta página.</p></main>" + PIE)
    os.makedirs(os.path.join(salida, "fichas"), exist_ok=True)
    open(os.path.join(salida, f"{codigo}.html"), "w").write("\n".join(L))
    json.dump({"codigo": codigo, "codigo_editorial": cod_ed, "tipo": tipo, "titulo": titulo, "tema": g.get("tema", ""),
               "pregunta": preg or "", "fecha": fecha_pub(codigo, g)}, open(os.path.join(salida, "fichas", f"{codigo}.json"), "w"), ensure_ascii=False)
    indice(salida)
    print(os.path.join(salida, f"{codigo}.html"))


def indice(salida):
    import shutil
    shutil.copytree(os.path.join(RAIZ, "kit", "expediente"), os.path.join(salida, "assets"), dirs_exist_ok=True)
    fichas = []
    for f in os.listdir(os.path.join(salida, "fichas")):
        if os.path.exists(os.path.join(salida, f[:-5] + ".html")):
            fichas.append(json.load(open(os.path.join(salida, "fichas", f))))
    fichas.sort(key=lambda x: (x.get("fecha") or "", x["codigo"]), reverse=True)

    def tarjetas(lst):
        if not lst:
            return "<p class='vacio'>Todavía no hay piezas publicadas en esta sección.</p>"
        return "<ul class='tarjetas'>" + "".join(
            f"<li class='tarjeta'><a href='{E(x['codigo'])}.html'><span class='etiqueta{' car' if x['tipo'] == 'carrusel' else ''}'>"
            f"{'Video' if x['tipo'] == 'video' else 'Carrusel'} · {E(x.get('codigo_editorial') or x['codigo'])}</span>"
            f"<div class='t'>{E(x['titulo'])}</div><div class='cod'>{E(x.get('fecha') or '')}</div>"
            f"<p style='margin:.4em 0 0;font-size:14px'>{E(x.get('pregunta') or x.get('tema') or '')}</p></a></li>" for x in lst) + "</ul>"
    H = [cabecera("Expedientes de datos", "Inicio"),
         "<section class='heroe' id='inicio'><div class='in'><div><img class='logo' src='assets/logo-navy.png' alt='Data Colombia'>",
         "<div class='grande'>Datos que cuentan.</div><p>Cada video y carrusel de Data Colombia tiene un expediente público: la pregunta que lo originó, "
         "las fuentes oficiales, las consultas exactas para repetir el cálculo, el método y sus limitaciones.</p></div>",
         "<img class='patron' src='assets/patron.png' alt='Patrón institucional de Data Colombia'></div></section><main style='max-width:1040px'>",
         "<h2 id='expedientes'>Expedientes recientes</h2>", tarjetas(fichas[:6]),
         "<h2 id='videos'>Videos</h2>", tarjetas([x for x in fichas if x["tipo"] == "video"]),
         "<h2 id='carruseles'>Carruseles</h2>", tarjetas([x for x in fichas if x["tipo"] == "carrusel"]),
         "<h2 id='metodo'>Cómo trabajamos</h2><ul>",
         "<li><b>Fuentes oficiales.</b> Usamos datos abiertos publicados por entidades públicas en www.datos.gov.co y citamos a la entidad que los emite.</li>",
         "<li><b>Cálculos reproducibles.</b> Cada cifra se recalcula con código; el expediente muestra la consulta exacta y un enlace para repetirla.</li>",
         "<li><b>Del dato a la interpretación.</b> Separamos lo que dice la base de lo que podría explicarlo, y señalamos meses preliminares, cambios de registro y subregistro.</li>",
         "<li><b>Correcciones.</b> Si una cifra cambia o encontramos un error, lo corregimos y lo anotamos en el expediente.</li>",
         "<li><b>Producción asistida.</b> Los videos se producen con apoyo de herramientas de inteligencia artificial, incluida la voz de narración; los datos y su verificación vienen siempre de las fuentes oficiales.</li></ul>",
         "</main>", PIE]
    open(os.path.join(salida, "index.html"), "w").write("".join(H))


if __name__ == "__main__":
    construir(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(RAIZ, "build", "expedientes"))
