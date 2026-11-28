"""Compara configuraciones de voz contra la referencia elegida por el usuario (config/voz_referencia.mp3).

Genera el mismo texto con cada candidata, mide tono (mediana y variación), timbre (centroide y MFCC),
ritmo, y deja las muestras en pruebas_voz/ con resultado.json ordenado de más a menos parecida.
"""
import base64, json, os, sys
import numpy as np, librosa

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipeline"))
import voz as V

TEXTO = ("Entre enero y agosto se denunciaron casi ciento ochenta y un mil hurtos a personas en Colombia. "
         "Son siete coma dos por ciento menos que en el mismo periodo del año pasado.")
VOZ = "LDiVNBR2CSRy9OaE1TXD"
CANDIDATAS = {
    "A_v2_actual": {"model_id": "eleven_multilingual_v2", "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0, "use_speaker_boost": True, "speed": 1.0}},
    "B_v3_natural": {"model_id": "eleven_v3", "voice_settings": {"stability": 0.5, "similarity_boost": 0.75, "style": 0.0, "use_speaker_boost": True}},
    "C_v2_expresiva": {"model_id": "eleven_multilingual_v2", "voice_settings": {"stability": 0.35, "similarity_boost": 0.9, "style": 0.15, "use_speaker_boost": True, "speed": 1.0}},
    "D_v3_creativa": {"model_id": "eleven_v3", "voice_settings": {"stability": 0.0, "similarity_boost": 0.75, "style": 0.0, "use_speaker_boost": True}},
}


def rasgos(p):
    y, sr = librosa.load(p, sr=22050, mono=True)
    y, _ = librosa.effects.trim(y, top_db=35)
    f0, _, _ = librosa.pyin(y, fmin=120, fmax=400, sr=sr, frame_length=1024)
    f0 = f0[~np.isnan(f0)]
    mf = librosa.feature.mfcc(y=y, sr=sr, n_mfcc=20)
    return {"f0": float(np.median(f0)), "f0_var": float(np.std(12 * np.log2(f0 / np.median(f0)))),
            "centroide": float(np.median(librosa.feature.spectral_centroid(y=y, sr=sr)[0])),
            "mfcc": mf.mean(axis=1), "mfcc_sd": mf.std(axis=1), "dur": len(y) / sr}


def main():
    clave = os.environ["ELEVENLABS_API_KEY"]
    out = os.path.join(RAIZ, "pruebas_voz"); os.makedirs(out, exist_ok=True)
    ref = rasgos(os.path.join(RAIZ, "config", "voz_referencia.mp3"))
    ref_cps = 303 / 19.33  # caracteres hablados por segundo de la referencia
    res = []
    for nombre, c in CANDIDATAS.items():
        cfg = {"voice_id": VOZ, "output_format": "mp3_44100_128", **c}
        mp3 = os.path.join(out, nombre + ".mp3")
        try:
            if not os.path.exists(mp3):
                r = V._llamar(clave, cfg, TEXTO, "", "", c["voice_settings"].get("speed", 1.0))
                open(mp3, "wb").write(base64.b64decode(r["audio_base64"]))
                ts = bool(r.get("alignment"))
            else:
                ts = None
            f = rasgos(mp3)
            d_mfcc = float(np.linalg.norm(f["mfcc"] - ref["mfcc"]) + 0.5 * np.linalg.norm(f["mfcc_sd"] - ref["mfcc_sd"]))
            cps = len(TEXTO) / f["dur"]
            puntaje = (d_mfcc / 10 + abs(12 * np.log2(f["f0"] / ref["f0"])) / 2 + abs(f["f0_var"] - ref["f0_var"])
                       + abs(f["centroide"] - ref["centroide"]) / 300 + abs(cps - ref_cps) / 2)
            res.append({"candidata": nombre, "config": c, "marcas_de_tiempo": ts, "distancia_total": round(float(puntaje), 2),
                        "dist_timbre_mfcc": round(d_mfcc, 1), "f0": round(f["f0"], 1), "f0_ref": round(ref["f0"], 1),
                        "variacion_tono": round(f["f0_var"], 2), "variacion_ref": round(ref["f0_var"], 2),
                        "centroide": round(f["centroide"]), "centroide_ref": round(ref["centroide"]),
                        "caracteres_por_s": round(cps, 1), "ref_caracteres_por_s": round(ref_cps, 1)})
            print(res[-1])
        except SystemExit as e:
            res.append({"candidata": nombre, "error": str(e)}); print(nombre, e)
    res.sort(key=lambda r: r.get("distancia_total", 1e9))
    json.dump(res, open(os.path.join(out, "resultado.json"), "w"), ensure_ascii=False, indent=1)


if __name__ == "__main__":
    main()
