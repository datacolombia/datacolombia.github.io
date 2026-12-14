"""Produce un episodio: voz -> tiempos -> render del cuerpo -> portada -> música -> mezcla -> ensamblaje -> controles.

Uso: python pipeline/producir.py DC-012 [--sin-voz]
Lee episodios/<codigo>/guion.json y episodios/<codigo>/cuerpo/ (index.html + datos.json).
Deja build/<codigo>/<codigo>.mp4, episodios/<codigo>/preview/*.jpg y episodios/<codigo>/produccion.json.
"""
import json, os, re, shutil, subprocess, sys, wave

import numpy as np

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipeline"))
sys.path.insert(0, os.path.join(RAIZ, "kit", "scripts"))
import voz as V  # noqa: E402
import qa  # noqa: E402

HF = ["npx", "--yes", "hyperframes@0.8.225"]
SR = 48000


def sh(cmd, cwd=None, **kw):
    print("$", " ".join(cmd) if isinstance(cmd, list) else cmd, flush=True)
    r = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True, **kw)
    if r.returncode:
        print(r.stdout[-4000:], r.stderr[-4000:])
        raise SystemExit(f"Falló: {cmd}")
    return r.stdout


def wav_mono(src, dst):
    sh(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-ac", "1", "-ar", str(SR), dst])


def leer(p):
    with wave.open(p) as w:
        return np.frombuffer(w.readframes(w.getnframes()), np.int16).astype(float) / 32767


def escribir(p, x):
    with wave.open(p, "wb") as w:
        w.setnchannels(1); w.setsampwidth(2); w.setframerate(SR)
        w.writeframes((np.clip(x, -1, 1) * 32767).astype(np.int16).tobytes())


# ---------- Portada: etiqueta con foto propia o con la gráfica principal del reel ----------
# Gráficas que pueden ir en la portada, en orden de preferencia, con la franja vertical (y, alto) que ocupan en la tarjeta 1080×1920
GRAF_PORTADA = [("mapa3d", 610, 820), ("histograma3d", 610, 820), ("linea3d", 760, 670), ("barras3d", 760, 670),
                ("barras", 930, 470), ("pictograma", 700, 660), ("frecuencia", 790, 460)]
FONDO_PORTADA = (242, 244, 248)  # #f2f4f8, el fondo de la etiqueta


def elegir_grafica(g, tarjetas):
    """Índice de la tarjeta cuya gráfica va en la portada: portada.grafica (índice o tipo) o la más vistosa del reel."""
    pedida = (g.get("portada") or {}).get("grafica")
    if isinstance(pedida, int) and 0 <= pedida < len(tarjetas):
        return pedida
    tipos = [pedida] if isinstance(pedida, str) else []
    tipos += [t for t, _, _ in GRAF_PORTADA if t not in tipos]
    for t in tipos:
        for i, c in enumerate(tarjetas):
            if c.get(t) and not c.get("foto"):
                return i
    return None


def recortar_al_contenido(src, dst, ancho, alto, margen=28):
    """Recorta el PNG (ancho×alto) a la caja del contenido que no es fondo, con un margen (solo ffmpeg y numpy)."""
    raw = subprocess.run(["ffmpeg", "-v", "error", "-i", src, "-f", "rawvideo", "-pix_fmt", "rgb24", "-"], capture_output=True).stdout
    a = np.frombuffer(raw, np.uint8)[: ancho * alto * 3].reshape(alto, ancho, 3).astype(int)
    m = np.abs(a - np.array(FONDO_PORTADA)).sum(2) > 36
    ys, xs = np.where(m)
    if not len(ys):
        return False
    x0, x1 = max(0, xs.min() - margen), min(ancho, xs.max() + margen)
    y0, y1 = max(0, ys.min() - margen), min(alto, ys.max() + margen)
    sh(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-vf", f"crop={x1 - x0}:{y1 - y0}:{x0}:{y0}", dst])
    return True


def grafica_portada(g, D, ep, out, port, env):
    """Cuadro final de la gráfica principal, sin textos ni subtítulos, recortado para la portada. Devuelve la ruta relativa o None."""
    i = elegir_grafica(g, D.get("tarjetas", []))
    if i is None:
        return None
    c = {k: v for k, v in D["tarjetas"][i].items() if k not in ("fondo", "foto")}  # siempre sobre fondo claro
    tipo = next(t for t, _, _ in GRAF_PORTADA if c.get(t))
    y, alto = next((yy, hh) for t, yy, hh in GRAF_PORTADA if t == tipo)
    gd = os.path.join(out, "portada_grafica")
    shutil.rmtree(gd, ignore_errors=True); shutil.copytree(os.path.join(out, "cuerpo"), gd)
    D2 = {**D, "tarjetas": [c], "T": [0, 5.0], "caps": [], "DUR": 5.5, "fuente": "", "transicion": "fundido"}
    ocultar = "#cards" if tipo.endswith("3d") else ".ov,.rule,.big,.desc,.frase"
    css = (f"<style>#head,#caps,#endlogo,#endline{{display:none!important}}{ocultar}{{visibility:hidden!important}}"
           f"#bg{{background:#f2f4f8!important}}#bgc{{display:none!important}}</style></head>")
    html = open(os.path.join(ep, "cuerpo", "index.html")).read().replace("</head>", css, 1)
    open(os.path.join(gd, "index.html"), "w").write(html.replace("__DATA__", json.dumps(D2, ensure_ascii=False)).replace("__DUR__", "5.5"))
    snap = os.path.join(out, "snap_grafica")
    sh(HF + ["snapshot", "-o", snap, "--no-end", "--at", "4.3"], cwd=gd, env=env)
    png = os.path.join(snap, sorted(f for f in os.listdir(snap) if f.endswith(".png"))[0])
    franja = os.path.join(out, "grafica_franja.png")
    sh(["ffmpeg", "-y", "-loglevel", "error", "-i", png, "-vf", f"scale=1080:1920,crop=1080:{alto}:0:{y}", franja])
    dst = os.path.join(port, "grafica.png")
    if not recortar_al_contenido(franja, dst, 1080, alto):
        return None
    return "grafica.png"


def portada_html(g, D, ep, out, port, cod_ed, num, env):
    """Escribe port/index.html con la etiqueta. Visual: foto propia (portada.foto) o la gráfica principal del reel."""
    sil = json.load(open(os.path.join(RAIZ, "kit", "assets", "colombia_silueta.json")))
    p = dict(g["portada"]); p["codigo"] = cod_ed
    p = {k: (v.replace(" %", " %") if isinstance(v, str) else v) for k, v in p.items()}
    p["sil"] = sil; p["barnum"] = f"7 702026 {num}{int(num):03d} 4"
    visual = None
    foto = p.get("foto")
    if foto and g.get("sensible"):
        print("aviso: tema sensible, la portada no lleva foto:", foto); foto = None
    if foto:
        from fotos import preparar
        rel = preparar(foto, port) if str(foto).startswith("fotos/") else None
        if rel:
            visual = {"tipo": "foto", "src": rel, "lugar": p.get("foto_lugar") or p.get("lugar", "")}
        else:
            print("aviso: foto de portada no disponible, va la gráfica principal:", foto)
    if not visual:
        try:
            rel = grafica_portada(g, D, ep, out, port, env)
        except (SystemExit, Exception) as e:  # la portada nunca detiene la producción: si falla la captura, va la silueta
            print("aviso: no se pudo capturar la gráfica para la portada:", e); rel = None
        if rel:
            visual = {"tipo": "grafica", "src": rel}
    p["visual"] = visual
    tpl = open(os.path.join(RAIZ, "kit", "portada.tpl.html")).read().replace("__DATA__", json.dumps(p, ensure_ascii=False))
    open(os.path.join(port, "index.html"), "w").write(tpl)
    return visual


# Campos del guion que NO cambian el video (solo el texto de las redes, el expediente o la hora).
SOLO_TEXTO = {"texto_publicacion", "texto_threads", "texto_tiktok", "texto_instagram", "texto_facebook", "pregunta_publico",
              "gancho", "giro", "limite", "bolsillo", "causa_documentada", "hashtags", "expediente", "correcciones", "estado", "publicar_en",
              "graficas", "enfoque", "cambio", "notas", "amplia", "basado_en"}


def firma_video(g, ep, cfg):
    """Huella de todo lo que cambia el video: guion (sin los campos de SOLO_TEXTO), cuerpo/ y ajustes de video, audio y voz.
    Si no cambia, no hace falta volver a renderizar (ahorra tiempo de Actions y de revisión)."""
    import hashlib
    h = hashlib.sha256()
    base = {k: v for k, v in g.items() if k not in SOLO_TEXTO}
    base["fuentes"] = [f.get("entidad") for f in g.get("fuentes", [])]  # solo la entidad sale en pantalla
    h.update(json.dumps(base, sort_keys=True, ensure_ascii=False).encode())
    h.update(json.dumps({k: cfg.get(k) for k in ("video", "audio", "voz")}, sort_keys=True).encode())
    cu = os.path.join(ep, "cuerpo")
    for raiz, _, archivos in sorted(os.walk(cu)):
        for a in sorted(archivos):
            h.update(a.encode()); h.update(open(os.path.join(raiz, a), "rb").read())
    return h.hexdigest()[:16]


def video_publicado(url):
    import urllib.request
    try:
        with urllib.request.urlopen(urllib.request.Request(url, method="HEAD"), timeout=30) as r:
            return r.status == 200
    except Exception:  # noqa: BLE001
        return False


def main():
    codigo = sys.argv[1]
    sin_voz = "--sin-voz" in sys.argv
    cfg = json.load(open(os.path.join(RAIZ, "config", "config.json")))
    ep = os.path.join(RAIZ, "episodios", codigo)
    g = json.load(open(os.path.join(ep, "guion.json")))
    firma = firma_video(g, ep, cfg)
    prod_p = os.path.join(ep, "produccion.json")
    previa = json.load(open(prod_p)) if os.path.exists(prod_p) else {}
    if (not sin_voz and "--forzar" not in sys.argv and previa.get("firma_video") == firma and (previa.get("qa") or {}).get("ok")
            and video_publicado(cfg["pages_base"] + codigo + ".mp4")):
        # Solo cambió el texto (hashtags, texto de publicación, expediente u hora): el video publicado sirve tal cual.
        print(f"Video sin cambios (firma {firma}): no se vuelve a producir; solo se actualizan el expediente y Buffer.")
        return
    out = os.path.join(RAIZ, "build", codigo)
    shutil.rmtree(out, ignore_errors=True); os.makedirs(out)
    cv = cfg["video"]
    SEC = json.load(open(os.path.join(RAIZ, "config", "secciones.json")))
    serie = SEC["series"].get(g.get("serie") or "")
    if serie and serie.get("duracion_maxima"):  # p. ej. «Lo que los datos no cuentan»: 45 s y 550 caracteres hablados
        cv["duracion_maxima"] = serie["duracion_maxima"]; cfg["voz"]["max_caracteres_hablados"] = serie["max_caracteres_hablados"]
    apertura = g.get("apertura", "portada")
    if cv.get("portada_siempre", True):  # desde el 2 dic. 2026 todos los reels abren con la portada (es la miniatura en los perfiles)
        if apertura != "portada":
            print(f"aviso: apertura «{apertura}» reemplazada por la portada (config.video.portada_siempre)")
        apertura = "portada"
    if apertura == "movimiento":  # sin portada: el video empieza ya en movimiento
        cv["portada"] = 0.0; cv["fundido"] = 0.0
    inicio = cv["portada"] - cv["fundido"]           # segundo del video final en que empieza el cuerpo
    # código editorial DC-<SECCIÓN>-<NNN> (Plan de crecimiento): va en la portada y en la apertura
    num = "".join(ch for ch in codigo if ch.isdigit()).zfill(3)[-3:]
    sec = SEC["secciones"].get(g.get("seccion") or "")
    cod_ed = g.get("codigo_editorial") or (f"DC-{g.get('codigo_seccion') or sec['codigo']}-{num}" if sec and not codigo.startswith(("_", "P-")) else codigo)

    # 0 · Sin repeticiones frente al historial (antes de gastar créditos)
    import historial as HI
    if not codigo.startswith(("_", "P-")):
        for k in ("tema", "enfoque", "territorio"):
            if not g.get(k):
                raise SystemExit(f"Falta «{k}» en guion.json (ver README: contrato)")
        e_h, a_h = HI.revisar(g, HI.cargar()["videos"])
        e_h += HI.revisar_periodo({**g, "fecha": g["publicar_en"][:10], "hecho": None})
        for x in a_h:
            print("AVISO historial:", x)
        if e_h:
            raise SystemExit("Repite información reciente: " + "; ".join(e_h))

    # 1 · Voz y tiempos de escena
    textos = [e["narracion"] for e in g["escenas"]]
    if sin_voz:  # prueba local sin API: 2,6 palabras por segundo
        narr = []
        for t in textos:
            ws = t.split(); d = len(ws) / 2.6; step = d / max(len(ws), 1)
            narr.append({"mp3": None, "dur": d, "palabras": [(w, i * step, (i + 1) * step) for i, w in enumerate(ws)], "caracteres": len(t)})
    else:
        problemas = [x for t in textos for x in V.revisar_lectura(V.preparar(t)[1])]
        if problemas and not g.get("voz_grabada"):
            raise SystemExit("La narración se leería mal: " + "; ".join(problemas) +
                             ". Reescribe esas cifras (p. ej. «2.021 casos» en vez de «2021 casos») o ajusta pipeline/voz.py.")
        hablados = sum(len(V.preparar(t)[1]) for t in textos)
        tope = cfg["voz"].get("max_caracteres_hablados", 300)
        if hablados > tope and not g.get("voz_grabada"):
            raise SystemExit(f"La narración tiene {hablados} caracteres hablados (las cifras se leen en palabras); el máximo es {tope}. "
                             "Acórtala o redondea las cifras en la voz («casi 181.000») y deja la cifra exacta en pantalla.")
        if g.get("voz"):  # ajustes de voz propios del episodio (p. ej. otra voz para pruebas)
            cfg["voz"] = {**cfg["voz"], **g["voz"]}
        narrador = V.narrar_continuo if cfg["voz"].get("modo") == "continuo" else V.narrar
        if g.get("voz_grabada"):  # grabación suministrada: no se llama a ElevenLabs
            narr = V.alinear_grabacion(textos, os.path.join(ep, g["voz_grabada"]), os.path.join(ep, "voz"))
        else:
            narr = narrador(textos, os.path.join(ep, "voz"), cfg["voz"])

    def tiempos(narr):
        T, t = [], 0.0
        for e, n in zip(g["escenas"], narr):
            T.append(round(t, 2))
            t += max(e.get("min", 0), cv["entrada_voz"] + n["dur"] + cv["pausa_entre_escenas"])
        T.append(round(t, 2))
        return T, round(t + g.get("cierre", cv["cierre"]), 2)

    T, dur = tiempos(narr)
    if inicio + dur > cv["duracion_maxima"] and not sin_voz and not g.get("voz_grabada"):
        vmax = cfg["voz"]["velocidad_maxima"]
        print(f"Duración {inicio + dur:.1f} s > {cv['duracion_maxima']} s: se repite la voz a velocidad {vmax}")
        narr = narrador(textos, os.path.join(ep, "voz"), cfg["voz"], velocidad=vmax)
        T, dur = tiempos(narr)
    if inicio + dur > cv["duracion_maxima"] + 0.01:
        raise SystemExit(f"El video dura {inicio + dur:.1f} s: acorta la narración (máximo {cv['duracion_maxima']} s).")
    caps = []
    for i, n in enumerate(narr):
        caps += V.subtitulos(n["palabras"], T[i] + cv["entrada_voz"], cv["subtitulo_max_caracteres"])

    # 2 · Cuerpo: inyecta datos, tiempos, subtítulos y duración en la composición
    cuerpo = os.path.join(out, "cuerpo")
    shutil.copytree(os.path.join(ep, "cuerpo"), cuerpo)
    for f in ("gsap.min.js", "hyperframes.json", "package.json", "logo-navy.png"):
        if not os.path.exists(os.path.join(cuerpo, f)):
            shutil.copy(os.path.join(RAIZ, "kit", "tecnicas", "07-violencia-sexual", f), cuerpo)
    shutil.copy(os.path.join(RAIZ, "kit", "assets", "logo-blanco.png"), cuerpo)
    for f in ("three.min.js", "deptos.js"):
        if not os.path.exists(os.path.join(cuerpo, f)):
            shutil.copy(os.path.join(RAIZ, "kit", "tecnicas25", "tarjetas", f), cuerpo)
    D = json.load(open(os.path.join(cuerpo, "datos.json"))) if os.path.exists(os.path.join(cuerpo, "datos.json")) else {}
    ents = list(dict.fromkeys(f.get("entidad", "") for f in g.get("fuentes", []) if f.get("entidad")))
    per = g["portada"].get("periodo", "")
    D.setdefault("fuente", ("Fuente: " + "; ".join(ents) + (f" · {per}" if per else "")) if ents else "")
    # Fotos propias (opcionales): si una tarjeta pide «foto» y el archivo no está o falla, la tarjeta queda como frase
    from fotos import preparar
    for t in D.get("tarjetas", []):
        if t.get("foto"):
            rel = preparar(t["foto"], cuerpo) if t["foto"].startswith("fotos/") else (t["foto"] if os.path.exists(os.path.join(cuerpo, t["foto"])) else None)
            if rel:
                t["foto"] = rel
            else:
                print("aviso: foto no disponible, la tarjeta sale sin foto:", t.pop("foto"))
    D.update({"T": T, "caps": caps, "DUR": dur, "transicion": g.get("transicion", D.get("transicion", "fundido"))})
    html = open(os.path.join(cuerpo, "index.html")).read()
    if "__DATA__" not in html or "__DUR__" not in html:
        raise SystemExit("index.html debe usar __DATA__ y __DUR__ (ver CONTRATO.md)")
    html = html.replace("__DATA__", json.dumps(D, ensure_ascii=False)).replace("__DUR__", str(dur))
    open(os.path.join(cuerpo, "index.html"), "w").write(html)
    env = dict(os.environ)
    lint = subprocess.run(HF + ["lint"], cwd=cuerpo, capture_output=True, text=True, env=env)
    print(lint.stdout[-3000:], lint.stderr[-1500:])
    if lint.returncode:
        raise SystemExit("lint de HyperFrames con errores")
    sh(HF + ["render", "-o", os.path.join(out, "cuerpo.mp4"), "-w", os.environ.get("HF_WORKERS", "4")], cwd=cuerpo, env=env)

    # 3 · Apertura: portada clásica, cifra sola, frase, o ninguna («movimiento»: el primer cuadro es el cuerpo)
    if apertura in ("cifra", "frase"):
        port = os.path.join(out, "portada"); shutil.copytree(os.path.join(RAIZ, "kit", "aperturas"), port)
        A = {"modo": apertura, "codigo": cod_ed, "tema": g["portada"].get("tema", ""), "cifra": g["portada"].get("hallazgo_num", ""),
             "texto": g.get("apertura_texto") or g["portada"].get("hallazgo_txt", "")}
        open(os.path.join(port, "index.html"), "w").write(open(os.path.join(RAIZ, "kit", "aperturas", "index.tpl.html")).read().replace("__DATA__", json.dumps(A, ensure_ascii=False)))
    elif apertura == "portada":
        port = os.path.join(out, "portada")
        shutil.copytree(os.path.join(RAIZ, "kit", "portada"), port)
        portada_html(g, D, ep, out, port, cod_ed, num, env)
    if apertura != "movimiento":
        sh(HF + ["snapshot", "-o", os.path.join(out, "snap_portada"), "--no-end", "--at", "1.4" if apertura != "portada" else "1.5"], cwd=port, env=env)
        png = sorted(f for f in os.listdir(os.path.join(out, "snap_portada")) if f.endswith(".png"))[0]
        shutil.copy(os.path.join(out, "snap_portada", png), os.path.join(out, "portada.png"))
        sh(["ffmpeg", "-y", "-loglevel", "error", "-loop", "1", "-framerate", "30", "-t", str(cv["portada"]), "-i", os.path.join(out, "portada.png"),
            "-vf", "scale=1080:1920,format=yuv420p", "-c:v", "libx264", "-preset", "veryfast", "-crf", "16", os.path.join(out, "portada.mp4")])
    else:  # miniatura = un cuadro del final de la primera escena
        sh(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(max(0.5, T[1] - 0.6)), "-i", os.path.join(out, "cuerpo.mp4"), "-frames:v", "1", os.path.join(out, "portada.png")])

    # 4 · Audio: voz + música etérea (variante nueva) con atenuación bajo la voz
    import pyloudnorm as pyln
    from musica import componer
    total = inicio + dur
    n = int(total * SR)
    vz = np.zeros(n)
    if not sin_voz:
        for i, nr in enumerate(narr):
            w = os.path.join(out, f"voz_{i}.wav"); wav_mono(nr["mp3"], w); x = leer(w)
            a = int((inicio + T[i] + cv["entrada_voz"]) * SR); b = min(n, a + len(x)); vz[a:b] += x[: b - a]
    firma = inicio + T[-1] + 0.3
    mus, variante = componer(codigo, total, inicio, firma, sonido=g.get("sonido", "pad"))
    mus = mus[:n] if len(mus) >= n else np.pad(mus, (0, n - len(mus)))
    meter = pyln.Meter(SR)
    ca = cfg["audio"]
    objetivo_m = ca["musica_lufs_sensible"] if g.get("sensible") else ca["musica_lufs"]
    mus = mus * 10 ** ((objetivo_m - meter.integrated_loudness(mus)) / 20)
    if np.any(vz):
        vz = vz * 10 ** ((ca["voz_lufs"] - meter.integrated_loudness(vz)) / 20)
        # envolvente de la voz (ventana 50 ms) -> atenuación suave de la música
        k = int(0.05 * SR); e = np.sqrt(np.convolve(vz ** 2, np.ones(k) / k, "same"))
        activo = (e > 10 ** (-45 / 20)).astype(float)
        k2 = int(0.35 * SR); activo = np.convolve(activo, np.ones(k2) / k2, "same").clip(0, 1)
        mus = mus * 10 ** (-ca["atenuacion_bajo_voz_db"] * activo / 20)
    t = np.arange(int(0.8 * SR)) / SR
    golpe = np.sin(2 * np.pi * (55 + 40 * np.exp(-t / 0.05)) * t) * np.minimum(1, t / 0.002) * np.exp(-t / 0.25)
    mix = vz + mus
    mix[int(0.15 * SR): int(0.15 * SR) + len(golpe)] += 0.08 * golpe
    li = meter.integrated_loudness(mix)
    mix = mix * 10 ** ((ca["total_lufs"] - li) / 20)
    lim = 10 ** (ca["pico_maximo_dbtp"] / 20) * 0.92
    a = np.abs(mix); over = a > lim
    mix[over] = np.sign(mix[over]) * (lim + (1 - lim) * np.tanh((a[over] - lim) / (1 - lim)))
    escribir(os.path.join(out, "mezcla.wav"), mix)

    # 5 · Ensamblaje
    final = os.path.join(out, f"{codigo}.mp4")
    if apertura == "movimiento":
        sh(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(out, "cuerpo.mp4"), "-i", os.path.join(out, "mezcla.wav"),
            "-filter_complex", "[0:v]fps=30,format=yuv420p,setsar=1[v];[1:a]aformat=channel_layouts=stereo[au]", "-map", "[v]", "-map", "[au]",
            "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p", "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final])
    else:
      sh(["ffmpeg", "-y", "-loglevel", "error", "-i", os.path.join(out, "portada.mp4"), "-i", os.path.join(out, "cuerpo.mp4"), "-i", os.path.join(out, "mezcla.wav"),
        "-filter_complex", f"[0:v]fps=30,format=yuv420p,setsar=1,settb=AVTB[a];[1:v]fps=30,format=yuv420p,setsar=1,settb=AVTB[b];[a][b]xfade=transition=fade:duration={cv['fundido']}:offset={inicio}[v];[2:a]aformat=channel_layouts=stereo[au]",
        "-map", "[v]", "-map", "[au]", "-c:v", "libx264", "-preset", "veryfast", "-crf", "20", "-pix_fmt", "yuv420p",
        "-c:a", "aac", "-b:a", "192k", "-shortest", "-movflags", "+faststart", final])

    # 6 · Controles y vistas previas
    prev = os.path.join(ep, "preview"); shutil.rmtree(prev, ignore_errors=True); os.makedirs(prev)
    marcas = [0.7] + [round(inicio + T[i + 1] - 0.6, 2) for i in range(len(T) - 1)] + [round(total - 0.6, 2)]
    for j, s in enumerate(marcas):
        sh(["ffmpeg", "-y", "-loglevel", "error", "-ss", str(s), "-i", final, "-frames:v", "1", "-vf", "scale=540:-1", "-q:v", "4", os.path.join(prev, f"{j:02d}_{s:05.2f}s.jpg")])
    # borra tomas de voz que ya no se usan (deja las de la última producción)
    usados = {os.path.basename(x["mp3"]).split("_escena_")[0].rsplit(".", 1)[0] for x in narr if x.get("mp3")} | {x.get("toma", "").rsplit(".", 1)[0] for x in narr}
    vd = os.path.join(ep, "voz")
    if any(usados) and os.path.isdir(vd) and not g.get("voz_grabada"):
        for f in os.listdir(vd):
            if not any(u and f.startswith(u) for u in usados):
                os.remove(os.path.join(vd, f))
    rep = qa.revisar(final, g, caps, cfg, sin_voz=sin_voz)
    prod = {"codigo": codigo, "duracion": round(total, 2), "T": T, "caps": caps, "variante_musical": variante["nombre"],
            "texto_hablado": [V.preparar(t)[1] for t in textos], "voz": g.get("voz_grabada") or cfg["voz"]["voice_id"],
            "codigo_editorial": cod_ed, "huella": HI.huella_de(g, D, total),
            "miniatura_ms": int(1000 * max(0.5, T[1] - 0.6)) if apertura == "movimiento" else max(200, int(500 * (cv["portada"] - cv["fundido"]))),  # mitad de la portada, antes del fundido
            "caracteres_voz": sum(x["caracteres"] for x in narr), "qa": rep, "firma_video": firma}
    json.dump(prod, open(os.path.join(ep, "produccion.json"), "w"), ensure_ascii=False, indent=1)
    print(json.dumps(rep, ensure_ascii=False, indent=1))
    if not rep["ok"]:
        raise SystemExit("Controles de calidad con errores: " + "; ".join(rep["errores"]))


if __name__ == "__main__":
    main()
