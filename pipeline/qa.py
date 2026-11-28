"""Controles automáticos antes de programar una publicación. Si hay errores, el video no se programa."""
import json, re, subprocess


def _probe(path):
    r = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration:stream=codec_type,width,height,r_frame_rate",
                        "-of", "json", path], capture_output=True, text=True, check=True)
    return json.loads(r.stdout)


def _loudness(path):
    r = subprocess.run(["ffmpeg", "-hide_banner", "-i", path, "-af", "ebur128=peak=true", "-f", "null", "-"], capture_output=True, text=True)
    txt = r.stderr
    i = re.findall(r"I:\s+(-?[\d.]+) LUFS", txt)
    p = re.findall(r"Peak:\s+(-?[\d.]+) dBFS", txt)
    return (float(i[-1]) if i else None), (float(p[-1]) if p else None)


def revisar(video, guion, caps, cfg, sin_voz=False):
    err, avis = [], []
    info = _probe(video)
    dur = float(info["format"]["duration"])
    vs = [s for s in info["streams"] if s["codec_type"] == "video"]
    if dur > cfg["video"]["duracion_maxima"] + 0.05:
        err.append(f"dura {dur:.1f} s (máximo {cfg['video']['duracion_maxima']} s)")
    if not vs or (vs[0]["width"], vs[0]["height"]) != (1080, 1920):
        err.append("resolución distinta de 1080×1920")
    if not any(s["codec_type"] == "audio" for s in info["streams"]):
        err.append("sin pista de audio")
    lufs, pico = _loudness(video)
    if lufs is None or not (-20 <= lufs <= -13):
        (avis if sin_voz else err).append(f"sonoridad {lufs} LUFS fuera de −20 a −13")
    if pico is not None and pico > -0.5:
        err.append(f"pico {pico} dBFS")
    titulo = " ".join(guion["portada"]["titulo"]).lower()
    texto = guion.get("texto_publicacion", "")
    for w in cfg["palabras_vetadas_titulo"]:
        if w in titulo:
            err.append(f"palabra vetada en el título: «{w}»")
    if "!" in titulo:
        err.append("el título no lleva exclamaciones")
    if "?" in titulo and not titulo.strip().startswith("¿"):
        err.append("una pregunta en el título debe ser informativa y completa («¿Dónde…?»)")
    for c in caps:
        if len(c[2]) > cfg["video"]["subtitulo_max_caracteres"] + 2:
            err.append(f"subtítulo largo: {c[2]}")
    e2, a2 = revisar_texto(guion)
    err += e2; avis += a2
    return {"ok": not err, "errores": err, "avisos": avis, "duracion": round(dur, 2), "lufs": lufs, "pico_dbfs": pico}


def revisar_texto(guion):
    """Controles del texto de publicación (videos y carruseles): noticioso, fuente oficial, consulta, hashtags, límites por red."""
    import json, re
    err, avis = [], []
    texto = guion.get("texto_publicacion", "")
    if not (40 <= len(texto.split()) <= 110):
        avis.append(f"texto de publicación con {len(texto.split())} palabras (sugerido 60–90)")
    if "Fuente:" not in texto or "datos.gov.co" not in texto:
        err.append("el texto de publicación debe citar «Fuente: … www.datos.gov.co»")
    if len(texto) > 2200:
        err.append("texto de publicación de más de 2.200 caracteres (límite de Instagram)")
    # Toda cifra del texto de publicación debe aparecer en la narración, la portada o los datos del cuerpo.
    base = json.dumps(guion, ensure_ascii=False)
    for num in set(re.findall(r"\d[\d.,]*\d|\d", texto)):
        if num not in base.replace(texto, ""):
            avis.append(f"la cifra {num} del texto no aparece en la narración ni en la portada")
    # Texto noticioso con fuente oficial y hashtags estratégicos (config/hashtags.json)
    import os
    ht = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "hashtags.json")))
    tags = re.findall(r"#[\wÁÉÍÓÚÑáéíóúñü]+", texto)
    if not (2 <= len(tags) <= ht.get("maximo", 3)):
        err.append(f"{len(tags)} hashtags (máximo {ht.get('maximo', 3)}: #DataColombia + 1 temático + 1 geográfico o #DatosAbiertos)")
    for f in ht["fijos"]:
        if f not in tags:
            err.append(f"falta el hashtag fijo {f}")
    for v in ht["vetados"]:
        if v.lower() in [t.lower() for t in tags]:
            err.append(f"hashtag vetado {v}")
    cuerpo_txt = texto.split("Fuente:")[0]
    lead = re.split(r"(?<=[.!?])\s", cuerpo_txt.strip())[0] if cuerpo_txt.strip() else ""
    if not re.search(r"\d", lead) or len(lead.split()) > 40:
        err.append("la primera frase debe ser un lead noticioso con la cifra principal (máximo 40 palabras)")
    entidades = [f.get("entidad", "") for f in guion.get("fuentes", [])]
    if entidades and not any(e and e in texto for e in entidades):
        err.append("la línea «Fuente:» debe nombrar la entidad oficial que emite los datos: " + "; ".join(entidades))
    if not re.search(r"Consulta: \d", texto):
        err.append("falta «Consulta: <fecha>» en el texto")
    for u in re.findall(r"(?:https?://)?(?:www\.)?([a-z0-9.-]+\.[a-z]{2,})(?:/\S*)?", texto.lower()):
        if not (u.endswith(".gov.co") or u.endswith(".gob.co") or u in ("datos.gov.co",)):
            err.append(f"enlace no oficial en el texto: {u} (solo fuentes oficiales .gov.co)")
    for w in ("impactante", "alarmante", "increíble", "brutal", "escalofriante", "aterrador", "pero mira", "no vas a creer"):
        if w in texto.lower():
            err.append(f"lenguaje sensacionalista en el texto: «{w}»")
    import sys as _s; _s.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
    from buffer import texto_corto
    if len(texto_corto(guion)) > 500:
        err.append("la versión para Threads supera 500 caracteres: acorta el lead o agrega «texto_threads»")
    if guion.get("sensible") and not re.search(r"\b(155|141|122|123|106|192)\b", texto):
        err.append("tema sensible sin líneas de atención en el texto")
    if guion.get("sensible") and re.search(r"[\U0001F300-\U0001FAFF]", texto):
        err.append("tema sensible con emojis")
    if not (guion.get("expediente") or {}).get("pregunta"):
        avis.append("falta el bloque «expediente» con la pregunta, el método y las limitaciones")
    if guion.get("fuentes") and not all(f.get("consulta") for f in guion["fuentes"]):
        avis.append("alguna fuente no indica «consulta» (datos/<nombre>.json): el expediente no podrá mostrar la consulta")
    from buffer import texto_red
    cfg_ = json.load(open(os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "config", "config.json")))
    for red in ("instagram", "tiktok"):
        if len(texto_red(guion, red, cfg_)) > 2200:
            err.append(f"el texto para {red} supera 2.200 caracteres")
    return err, avis
