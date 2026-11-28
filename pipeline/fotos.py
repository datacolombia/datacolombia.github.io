"""Fotos propias (opcionales) para videos y carruseles.

El fotógrafo sube las fotos a fotos/entrantes/AAAA-MM-DD/ (fecha de la pieza) en el repositorio.
preparar() las copia a la carpeta de render re-codificadas con ffmpeg: corrige la orientación, ajusta el tamaño
y quita todos los metadatos (EXIF, ubicación GPS, cámara). La pieza nunca depende de que haya fotos.
"""
import os, subprocess

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
EXT = (".jpg", ".jpeg", ".png", ".webp", ".heic", ".tif", ".tiff")


def disponibles(fecha):
    """Fotos entregadas para una fecha (AAAA-MM-DD), en orden de nombre."""
    d = os.path.join(RAIZ, "fotos", "entrantes", fecha)
    return sorted(os.path.join("fotos", "entrantes", fecha, f) for f in os.listdir(d) if f.lower().endswith(EXT)) if os.path.isdir(d) else []


def banco(seccion):
    """Fotos del banco para una sección editorial (fotos/banco/<sección>/)."""
    d = os.path.join(RAIZ, "fotos", "banco", seccion or "")
    return sorted(os.path.join("fotos", "banco", seccion, f) for f in os.listdir(d) if f.lower().endswith(EXT)) if seccion and os.path.isdir(d) else []


def preparar(ruta_repo, destino_dir, ancho=1440):
    """Re-codifica una foto del repositorio a JPG sin metadatos en destino_dir/fotos/; devuelve la ruta relativa para la plantilla."""
    src = os.path.join(RAIZ, ruta_repo)
    if not os.path.exists(src):
        return None
    os.makedirs(os.path.join(destino_dir, "fotos"), exist_ok=True)
    nombre = os.path.splitext(os.path.basename(src))[0] + ".jpg"
    dst = os.path.join(destino_dir, "fotos", nombre)
    r = subprocess.run(["ffmpeg", "-y", "-loglevel", "error", "-i", src, "-map_metadata", "-1", "-vf", f"scale='min({ancho},iw)':-2", "-q:v", "3", dst])
    return f"fotos/{nombre}" if r.returncode == 0 and os.path.exists(dst) else None
