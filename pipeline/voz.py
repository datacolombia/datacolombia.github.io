"""Narración con ElevenLabs: texto por escena -> MP3 + tiempos por palabra.

- Las cifras se convierten a palabras antes de enviarlas ("17.493" -> "diecisiete mil cuatrocientos noventa y tres",
  "6,2 %" -> "seis coma dos por ciento") para que la locución no lea mal los separadores.
- Los subtítulos usan el texto original (con cifras) y los tiempos de la locución.
- Cada toma se guarda en episodios/<codigo>/voz/ con un hash del texto y los ajustes: si se repite la producción,
  no se gastan créditos otra vez.
"""
import base64, hashlib, json, os, re, subprocess, urllib.error, urllib.request

from num2words import num2words

API = "https://api.elevenlabs.io/v1/text-to-speech/{voice}/with-timestamps?output_format={fmt}"
PUNT = "¡!¿?.,;:…\"'«»()[]—–"


def _n(x):
    return num2words(int(x), lang="es")


def _decimal(ent, dec):
    d = " ".join(num2words(int(c), lang="es") for c in dec) if dec.startswith("0") else num2words(int(dec), lang="es")
    return f"{_n(ent)} coma {d}"


UNIDADES = {"%": "por ciento", "°C": "grados", "°": "grados", "mm": "milímetros", "km": "kilómetros", "km²": "kilómetros cuadrados", "COP": "pesos"}


def normalizar_token(tok):
    """Devuelve la forma hablada de un token (sin tocar la puntuación de los extremos)."""
    m = re.match(r"^([" + re.escape(PUNT) + r"]*)(.*?)([" + re.escape(PUNT) + r"]*)$", tok)
    pre, core, post = m.groups()
    if not core:
        return tok
    signo = ""
    if core[0] in "+−-" and len(core) > 1 and core[1].isdigit():
        signo = "más " if core[0] == "+" else "menos "
        core = core[1:]
    suf = ""
    for u in sorted(UNIDADES, key=len, reverse=True):
        if core.endswith(u) and core[: -len(u)] and core[: -len(u)][-1].isdigit():
            suf = " " + UNIDADES[u]
            core = core[: -len(u)]
            break
    if core in UNIDADES:
        return pre + UNIDADES[core] + post
    if re.fullmatch(r"\d{1,3}(\.\d{3})+", core):
        core = _n(core.replace(".", ""))
    elif re.fullmatch(r"\d{1,3}(\.\d{3})*,\d+", core):
        e, d = core.split(",")
        core = _decimal(e.replace(".", ""), d)
    elif re.fullmatch(r"\d+", core):
        core = _n(core)
    elif re.fullmatch(r"\d+(–|-)\d+", core):
        a, b = re.split("–|-", core)
        core = f"{_n(a)} a {_n(b)}"
    else:
        return tok
    return pre + signo + core + suf + post


def preparar(texto):
    """Tokens originales, texto hablado y el rango de caracteres de cada token en el texto hablado."""
    toks = texto.split()
    partes, rangos, pos = [], [], 0
    for t in toks:
        h = normalizar_token(t)
        partes.append(h)
        rangos.append((pos, pos + len(h)))
        pos += len(h) + 1
    return toks, " ".join(partes), rangos


def _llamar(clave, cfg, texto, prev, sig, velocidad):
    vs = dict(cfg["voice_settings"])
    vs["speed"] = velocidad
    body = {"text": texto, "model_id": cfg["model_id"], "voice_settings": vs}
    if prev:
        body["previous_text"] = prev
    if sig:
        body["next_text"] = sig
    req = urllib.request.Request(
        API.format(voice=cfg["voice_id"], fmt=cfg["output_format"]),
        data=json.dumps(body).encode(), method="POST",
        headers={"xi-api-key": clave, "Content-Type": "application/json", "Accept": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=180) as r:
            return json.loads(r.read().decode())
    except urllib.error.HTTPError as e:
        raise SystemExit(f"ElevenLabs respondió {e.code}: {e.read().decode(errors='replace')[:600]}")


def duracion(path):
    out = subprocess.run(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", path],
                         capture_output=True, text=True, check=True).stdout
    return float(out.strip())


def narrar(escenas, carpeta, cfg, velocidad=None, clave=None):
    """escenas: lista de textos. Devuelve por escena: mp3, duración y palabras [(texto, inicio, fin)]."""
    clave = clave or os.environ.get("ELEVENLABS_API_KEY")
    velocidad = velocidad or cfg["voice_settings"].get("speed", 1.0)
    os.makedirs(carpeta, exist_ok=True)
    preparadas = [preparar(t) for t in escenas]
    res = []
    for i, (toks, hablado, rangos) in enumerate(preparadas):
        prev = preparadas[i - 1][1] if i > 0 else ""
        sig = preparadas[i + 1][1] if i + 1 < len(preparadas) else ""
        firma = json.dumps([hablado, prev, sig, cfg["voice_id"], cfg["model_id"], cfg["voice_settings"], velocidad], sort_keys=True)
        h = hashlib.sha1(firma.encode()).hexdigest()[:10]
        mp3 = os.path.join(carpeta, f"escena_{i + 1:02d}_{h}.mp3")
        js = mp3[:-4] + ".json"
        if not (os.path.exists(mp3) and os.path.exists(js)):
            if not clave:
                raise SystemExit("Falta ELEVENLABS_API_KEY y no hay toma guardada para la escena %d" % (i + 1))
            r = _llamar(clave, cfg, hablado, prev, sig, velocidad)
            open(mp3, "wb").write(base64.b64decode(r["audio_base64"]))
            json.dump({"texto": hablado, "alignment": r.get("alignment") or r.get("normalized_alignment")}, open(js, "w"), ensure_ascii=False)
            print(f"  voz escena {i + 1}: {len(hablado)} caracteres (créditos)")
        al = json.load(open(js))["alignment"]
        ini, fin = al["character_start_times_seconds"], al["character_end_times_seconds"]
        palabras = []
        for t, (a, b) in zip(toks, rangos):
            a = min(a, len(ini) - 1)
            b = min(max(b - 1, a), len(fin) - 1)
            palabras.append((t, float(ini[a]), float(fin[b])))
        res.append({"mp3": mp3, "dur": duracion(mp3), "palabras": palabras, "caracteres": len(hablado)})
    return res


def subtitulos(palabras, offset, maxc=42):
    """Agrupa palabras en líneas de hasta maxc caracteres; corta preferentemente en puntuación."""
    caps, linea, t0, t1 = [], [], None, None

    def cerrar():
        if linea:
            texto = " ".join(linea).replace(" %", " %").replace(" °C", " °C")
            caps.append([round(offset + t0, 2), round(offset + t1 + 0.12, 2), texto])

    for w, a, b in palabras:
        if linea and len(" ".join(linea + [w])) > maxc:
            cerrar(); linea, t0 = [], None
        if t0 is None:
            t0 = a
        linea.append(w); t1 = b
        if w[-1] in ".;:?!" and len(" ".join(linea)) > maxc * 0.45:
            cerrar(); linea, t0 = [], None
    cerrar()
    for i in range(len(caps) - 1):  # sin solapes ni huecos menores de 0,2 s
        if caps[i + 1][0] - caps[i][1] < 0.2:
            caps[i][1] = caps[i + 1][0]
    return caps
