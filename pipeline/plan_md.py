"""Convierte plan/AAAA-Www.json en un documento legible plan/AAAA-Www.md."""
import json, sys, os

TIPOS = {"barras3d": "Barras 3D", "barras": "Barras 2D", "cifra": "Cifra grande", "frase": "Frase resaltada"}


def main(ruta):
    p = json.load(open(ruta))
    L = [f"# Plan de la semana {p['semana']} · {p['desde']} a {p['hasta']}", "", p.get("nota", ""), "",
         "| Fecha | Hora | Tema | Enfoque | Fuente | Estado de los datos |", "|---|---|---|---|---|---|"]
    for d in p["dias"]:
        L.append(f"| {d['dia'].capitalize()} {d['fecha'][8:]}/{d['fecha'][5:7]} | {d['hora']} | {d['tema']} | {d['enfoque']} | "
                 f"{'; '.join(f['entidad'] for f in d['fuentes'])} | {d['estado_datos']} |")
    for d in p["dias"]:
        L += ["", f"## {d['dia'].capitalize()} {d['fecha']} · {d['hora']} · {d['tema']}", "",
              f"- **Pregunta de análisis:** {d['pregunta']}",
              f"- **Hallazgo preliminar:** {d['hallazgo_preliminar']}",
              f"- **Gráficas:** " + " → ".join(f"{g['escena']}. {TIPOS.get(g['tipo'], g['tipo'])}: {g['contenido']}" for g in d["graficas"]),
              f"- **Hashtags:** {' '.join(d['hashtags'])}",
              f"- **Riesgos:** {d['riesgos']}", f"- **Alternativa:** {d['alternativa']}"]
    open(ruta[:-5] + ".md", "w").write("\n".join(L) + "\n")


if __name__ == "__main__":
    main(sys.argv[1])
