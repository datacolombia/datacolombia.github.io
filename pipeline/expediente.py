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

CSS = """body{font-family:Inter,system-ui,sans-serif;background:#f4f6f9;color:#14284b;margin:0}
main{max-width:820px;margin:0 auto;padding:40px 24px 80px}h1{font-size:34px;margin:.2em 0}h2{font-size:21px;margin-top:2em;border-top:3px solid #1f6fe0;padding-top:.6em}
.cod{color:#55657a;letter-spacing:.06em;font-size:14px}.preg{font-size:22px;background:#14284b;color:#f4f6f9;padding:18px 22px;border-radius:6px}
table{border-collapse:collapse;width:100%;font-size:15px}td,th{border-bottom:1px solid #c3cad4;padding:6px 8px;text-align:left;vertical-align:top}
code{background:#e6eaf0;padding:2px 5px;border-radius:3px;font-size:13px;word-break:break-all}a{color:#1f6fe0}li{margin:.35em 0}
video{width:100%;max-width:360px;border-radius:8px}footer{margin-top:3em;color:#55657a;font-size:14px}"""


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


def construir(codigo, salida):
    g, carpeta, tipo = cargar(codigo)
    ex = g.get("expediente", {})
    cfg = json.load(open(os.path.join(RAIZ, "config", "config.json")))
    prod_p = os.path.join(carpeta, "produccion.json")
    prod = json.load(open(prod_p)) if os.path.exists(prod_p) else {}
    titulo = " ".join(g.get("portada", {}).get("titulo", [])) or (g.get("diapositivas") or [{}])[0].get("titulo", "") or g.get("tema", codigo)
    cod_ed = prod.get("codigo_editorial", codigo)
    L = [f"<!doctype html><html lang='es'><head><meta charset='utf-8'><meta name='viewport' content='width=device-width,initial-scale=1'>",
         f"<title>Expediente {E(codigo)} · Data Colombia</title><style>{CSS}</style></head><body><main>",
         f"<div class='cod'>DATA COLOMBIA · DATOS QUE CUENTAN · EXPEDIENTE {E(cod_ed)}</div><h1>{E(titulo)}</h1>",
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
        L.append(f"<tr><td>{E(f.get('entidad', ''))}</td><td><a href='https://www.datos.gov.co/d/{E(ds)}'>{E(nombre_ds)}</a><br><span class='cod'>{E(ds)}"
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
    links = {k: v for k, v in (est.get("enlaces") or {}).items() if v}
    if links:
        L.append("<ul>" + "".join(f"<li><a href='{E(v)}'>{E(k)}</a></li>" for k, v in links.items()) + "</ul>")
    corr = ex.get("correcciones") or []
    if corr:
        L.append("<h2>Correcciones y actualizaciones</h2><ul>" + "".join(f"<li>{E(x)}</li>" for x in corr) + "</ul>")
    L.append(f"<footer>Expediente generado el {datetime.now().strftime('%Y-%m-%d')}. Datos abiertos en www.datos.gov.co. "
             "Data Colombia no modifica los registros originales: las cifras se recalculan con código a partir de las consultas de esta página.</footer></main></body></html>")
    os.makedirs(salida, exist_ok=True)
    open(os.path.join(salida, f"{codigo}.html"), "w").write("\n".join(L))
    # Índice
    filas = []
    for f in sorted(os.listdir(salida), reverse=True):
        if f.endswith(".html") and f != "index.html":
            t = open(os.path.join(salida, f)).read()
            h1 = t.split("<h1>")[1].split("</h1>")[0] if "<h1>" in t else f
            filas.append(f"<li><a href='{f}'>{f[:-5]}</a> · {h1}</li>")
    open(os.path.join(salida, "index.html"), "w").write(f"<!doctype html><meta charset='utf-8'><title>Expedientes · Data Colombia</title><style>{CSS}</style>"
                                                       f"<main><h1>Expedientes de datos</h1><p>Cada pieza de Data Colombia con su pregunta, fuentes, consultas y limitaciones.</p><ul>{''.join(filas)}</ul></main>")
    print(os.path.join(salida, f"{codigo}.html"))


if __name__ == "__main__":
    construir(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else os.path.join(RAIZ, "build", "expedientes"))
