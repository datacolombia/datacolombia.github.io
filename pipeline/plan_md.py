"""Convierte plan/AAAA-Www.json en un documento legible plan/AAAA-Www.md."""
import json, sys, os

TIPOS = {"barras3d": "Barras 3D", "barras": "Barras 2D", "cifra": "Cifra grande", "frase": "Frase resaltada", "mapa3d": "Mapa 3D", "linea3d": "Línea de tiempo 3D", "histograma3d": "Histograma 3D", "comparar": "Antes y ahora", "item": "Tres datos", "frecuencia": "Escala humana (reloj)", "pictograma": "Pictograma", "portada": "Portada"}
FORMATOS = {"A": "Cifra protagonista", "E": "Antes y ahora", "F": "Escala humana", "G": "Tres datos", "H": "Patrón en el calendario", "B": "Recorrido en el tiempo", "C": "Cuenta regresiva", "D": "Recorrido por el mapa", "carrusel": "Carrusel de Instagram"}


def main(ruta):
    p = json.load(open(ruta))
    L = [f"# Plan de la semana {p['semana']} · {p['desde']} a {p['hasta']}", "", p.get("nota", ""), "",
         "| Fecha | Hora | Pieza y formato | Tema | Enfoque | Gráfica principal | Estado de los datos |", "|---|---|---|---|---|---|---|"]
    for d in p["dias"]:
        L.append(f"| {d['dia'].capitalize()} {d['fecha'][8:]}/{d['fecha'][5:7]} | {d['hora']} | {("Carrusel" if d.get("pieza") == "carrusel" else "Video " + d.get("formato", "") + " · " + FORMATOS.get(d.get("formato"), ""))}{" (hecho: " + d["hecho"] + ")" if d.get("hecho") else ""}{" (no va: " + d["omitido"] + ")" if d.get("omitido") else ""} | {("~~" + d['tema'] + "~~") if d.get("omitido") else d['tema']} | {d['enfoque']} | "
                 f"{TIPOS.get(d['graficas'][0]['tipo'], d['graficas'][0]['tipo'])} | {d['estado_datos'].split(':')[0]} |")
    for d in [x for x in p["dias"] if not x.get("omitido")]:
        L += ["", f"## {d['dia'].capitalize()} {d['fecha']} · {d['hora']} · {d['tema']}", "",
              f"- **Pregunta de análisis:** {d['pregunta']}",
              f"- **Hallazgo preliminar:** {d['hallazgo_preliminar']}",
              f"- **Gráficas:** " + " → ".join(f"{g['escena']}. {TIPOS.get(g['tipo'], g['tipo'])}: {g['contenido']}" for g in d["graficas"]),
              f"- **Hashtags:** {' '.join(d['hashtags'])}",
              f"- **Sección · rasgos:** {d.get('seccion', '')} · sonido {d.get('sonido', '')}, duración {d.get('duracion', '')}, fondo {d.get('fondo', '')}, transición {d.get('transicion', '')}",
              f"- **Riesgos:** {d['riesgos']}", f"- **Alternativa:** {d['alternativa']}"] + ([f"- **Cambio:** {d['cambio']}"] if d.get("cambio") else [])
    fotos = [d for d in p["dias"] if d.get("foto") and d["foto"].get("plazo") and not d.get("omitido") and not d.get("hecho")]
    if fotos:
        L += ["", "## Tareas fotográficas", "", "Cada carrusel lleva al menos 3 fotos; los reels, una en la portada si llega. Entrega en `fotos/entrantes/AAAA-MM-DD/` con la fecha de la pieza (ver `fotos/README.md`).", "",
              "| Pieza | Fotos (mínimo) | Qué fotografiar | Entregar antes de |", "|---|---|---|---|"]
        for d in fotos:
            fo = d["foto"]; que = "<br>".join(f"{i + 1}. {x}" for i, x in enumerate(fo["lista"])) if fo.get("lista") else fo.get("sugerencia", "")
            L.append(f"| {d['dia'].capitalize()} {d['fecha'][8:]}/{d['fecha'][5:7]} · {d['hora']} · {d['tema']} | {fo.get('minimo', 1)} | {que} | {fo['plazo']} |")
    open(ruta[:-5] + ".md", "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
