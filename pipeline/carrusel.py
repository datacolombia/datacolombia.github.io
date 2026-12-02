"""Carrusel semanal de Instagram (4:5, 1080×1350), derivado de un video o de la investigación de la semana.

Uso: python pipeline/carrusel.py CR-001
Lee carruseles/<codigo>/carrusel.json; deja build/<codigo>/slide_NN.jpg y carruseles/<codigo>/preview.jpg.

carrusel.json:
  {"codigo": "CR-001", "estado": "listo", "publicar_en": "2026-12-05T11:30:00-05:00", "seccion": "cifras",
   "tema": "...", "basado_en": "DC-013", "sensible": false, "fuentes": [{"entidad": "...", "dataset": "..."}],
   "texto_publicacion": "...", "diapositivas": [
     {"tipo": "portada", "titulo": "...", "subtitulo": "...", "cifra": "−15 %"},
     {"tipo": "cifra", "ov": "...", "big": 3693, "pre": "$", "desc": "...", "barras": [["Ene.", 3693], ...]},
     {"tipo": "texto", "ov": "...", "texto": "... [resaltado] ..."},
     {"tipo": "metodo", "texto": "..."},
     {"tipo": "fuente", "entidad": "...", "conjunto": "...", "consulta": "27 nov. 2026"},
     {"tipo": "cierre"}]}
"""
import json, os, shutil, subprocess, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipeline"))
import qa  # noqa: E402

HF = ["npx", "--yes", "hyperframes@0.8.225"]


def capturar(c, out, n, alto, off, pref, destino=None):
    shutil.copytree(os.path.join(RAIZ, "kit", "carrusel"), out)
    fotos_tmp = os.path.join(RAIZ, "build", c["codigo"] + "_fotos", "fotos")
    if os.path.isdir(fotos_tmp):
        shutil.copytree(fotos_tmp, os.path.join(out, "fotos"), dirs_exist_ok=True)
    html = (open(os.path.join(out, "index.tpl.html")).read().replace("__DATA__", json.dumps(c, ensure_ascii=False))
            .replace("__DUR__", str(n)).replace("__ALTO__", str(alto)).replace("__OFF__", str(off)))
    open(os.path.join(out, "index.html"), "w").write(html)
    snap = os.path.join(out, "snap")
    r = subprocess.run(HF + ["snapshot", "-o", snap, "--no-end", "--at", ",".join(f"{i + 0.5}" for i in range(n))], cwd=out, capture_output=True, text=True)
    if r.returncode:
        print(r.stdout[-2000:], r.stderr[-2000:]); raise SystemExit("falló la captura de las diapositivas")
    pngs = sorted((f for f in os.listdir(snap) if f.endswith(".png")), key=lambda f: float(f.split("at-")[-1].rstrip("s.png")) if "at-" in f else f)
    if len(pngs) < n:
        raise SystemExit(f"se esperaban {n} diapositivas y hay {len(pngs)}")
    destino = destino or out
    res = []
    for i, f in enumerate(pngs[:n]):
        dst = os.path.join(destino, f"{pref}_{i + 1:02d}.jpg")
        subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(snap, f), "-vf", f"scale=1080:{alto}", "-q:v", "2", dst], check=True)
        res.append(dst)
    return res


def main():
    codigo = sys.argv[1]
    car = os.path.join(RAIZ, "carruseles", codigo)
    c = json.load(open(os.path.join(car, "carrusel.json")))
    SEC = json.load(open(os.path.join(RAIZ, "config", "secciones.json")))
    sec = SEC["secciones"].get(c.get("seccion") or "", {})
    num = "".join(ch for ch in codigo if ch.isdigit()).zfill(3)[-3:]
    c.setdefault("codigo_editorial", f"DC-{sec.get('codigo', 'GEN')}-C{num}")
    c["seccion_nombre"] = sec.get("nombre", "")
    err = []
    d = c["diapositivas"]
    if not (4 <= len(d) <= 10):
        err.append(f"{len(d)} diapositivas (entre 4 y 10)")
    if d and d[0]["tipo"] != "portada":
        err.append("la primera diapositiva debe ser la portada")
    if not any(x["tipo"] == "fuente" for x in d):
        err.append("falta la diapositiva de fuente")
    # Desde el 2 dic. 2026 (pedido del usuario): al menos 3 fotos (portada + diapositivas «foto») y 2 gráficas 3D distintas
    tipos3d = {t for x in d for t in ("linea3d", "mapa3d", "histograma3d") if x.get(t)}
    if any(x.get("barras") and not x.get("barras2d") for x in d):
        tipos3d.add("barras3d")
    if len(tipos3d) < 2:
        err.append(f"el carrusel necesita 2 gráficas 3D distintas (tiene: {', '.join(sorted(tipos3d)) or 'ninguna'}); usa barras, linea3d, mapa3d o histograma3d")
    n_fotos = sum(1 for x in d if x.get("foto") and x.get("tipo") in ("portada", "foto"))
    if n_fotos < 3 and not c.get("excepcion_fotos"):
        err.append(f"el carrusel lleva {n_fotos} fotos (mínimo 3: portada y diapositivas «foto»); si no llegaron, usa el banco o explica en \"excepcion_fotos\"")
    e2, a2 = qa.revisar_texto({**c, "portada": {"titulo": [d[0].get("titulo", "")]}})
    err += e2
    if err:
        raise SystemExit("Carrusel con errores: " + "; ".join(err))
    out = os.path.join(RAIZ, "build", codigo)
    shutil.rmtree(out, ignore_errors=True); shutil.rmtree(out + "_v", ignore_errors=True)
    # Fotos propias (opcionales): se copian sin metadatos; si faltan, la diapositiva pasa a ser de texto
    from fotos import preparar
    tmp_f = os.path.join(RAIZ, "build", codigo + "_fotos"); shutil.rmtree(tmp_f, ignore_errors=True)
    for x in d:
        if x.get("tipo") == "foto" or (x.get("tipo") == "portada" and x.get("foto")):
            rel = preparar(x.get("foto", ""), tmp_f)
            if rel:
                x["foto"] = rel
            elif x["tipo"] == "portada":  # el mínimo de fotos ya se revisó: una foto declarada que no existe es un error
                raise SystemExit(f"la foto de portada no existe: {x.get('foto')}")
            elif False:
                x.pop("foto", None); print("aviso: foto de portada no disponible; portada sin foto")
            else:
                raise SystemExit(f"la foto no existe: {x.get('foto')} (súbela a fotos/entrantes/<fecha>/ o cambia la diapositiva)")
    n = len(d)
    slides = capturar(c, out, n, alto=1350, off=0, pref="slide")
    # Versión vertical 9:16 para TikTok (fotos a pantalla completa): mismo contenido, más arriba para no quedar bajo la descripción
    capturar(c, out + "_v", n, alto=1920, off=170, pref="slide_v", destino=out)
    prev = os.path.join(car, "preview.jpg")
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + sum([["-i", x] for x in slides], []) +
                   ["-filter_complex", f"hstack={n},scale={min(2400, 360 * n)}:-1", prev], check=True)
    vs = sorted(f for f in os.listdir(out) if f.startswith("slide_v_"))
    subprocess.run(["ffmpeg", "-y", "-loglevel", "error"] + sum([["-i", os.path.join(out, x)] for x in vs], []) +
                   ["-filter_complex", f"hstack={n},scale={min(2400, 260 * n)}:-1", os.path.join(car, "preview_tiktok.jpg")], check=True)
    json.dump({"codigo": codigo, "codigo_editorial": c["codigo_editorial"], "diapositivas": n, "avisos": a2},
              open(os.path.join(car, "produccion.json"), "w"), ensure_ascii=False, indent=1)
    print(f"{n} diapositivas listas; avisos: {a2}")


if __name__ == "__main__":
    main()
