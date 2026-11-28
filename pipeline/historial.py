"""Historial de videos y reglas contra repeticiones.

Reglas (ventanas en días, contadas desde la fecha de publicación prevista):
- mismo conjunto de datos: no antes de 7 días;
- mismo conjunto + mismo enfoque: no antes de 30 días;
- mismo tema + mismo territorio: aviso si es antes de 14 días;
- mismo hallazgo (cifra principal) del mismo conjunto: no antes de 90 días.

Uso:
  python pipeline/historial.py revisar DC-014          # revisa un episodio contra el historial
  python pipeline/historial.py plan plan/2026-W49.json  # revisa un plan semanal completo
  python pipeline/historial.py registrar DC-014 [estado]
"""
import datetime as dt, json, os, re, sys

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUTA = os.path.join(RAIZ, "estado", "historial.json")
ENFOQUES = {
    "interanual": "mismo periodo frente al año anterior",
    "serie_historica": "evolución de varios años",
    "ultimo_mes": "último mes cerrado frente a meses previos",
    "dia_semana": "distribución por día de la semana u hora",
    "territorio_ranking": "ranking de departamentos, municipios o ciudades",
    "territorio_serie": "evolución de un territorio concreto",
    "por_sexo": "diferencias por sexo",
    "por_edad": "diferencias por edad o grupo etario",
    "modalidad": "por modalidad, arma, tipo o categoría",
    "cruce": "razón o comparación entre dos bases",
    "clima_mensual": "balance mensual del clima",
    "evento": "evento puntual (sismo, emergencia)",
    "proporcion": "una cifra puesta en proporción (por cada 100.000, por día)",
    "contratacion": "montos, modalidades o proveedores de contratación pública",
}
VENTANAS = {"dataset": 7, "dataset_enfoque": 30, "tema_territorio": 14, "hallazgo": 90}


def cargar():
    return json.load(open(RUTA)) if os.path.exists(RUTA) else {"videos": []}


def _fecha(x):
    return dt.date.fromisoformat(str(x)[:10])


def _norm(s):
    return re.sub(r"\s+", " ", (s or "").lower()).strip()


def datasets_de(g):
    return sorted({f.get("dataset") for f in g.get("fuentes", []) if f.get("dataset")} | set(g.get("datasets", [])))


def revisar(item, videos, excluir=None):
    """item: dict con codigo, fecha (o publicar_en), datasets/fuentes, enfoque, tema, territorio, hallazgo."""
    err, avis = [], []
    f0 = _fecha(item.get("fecha") or item.get("publicar_en"))
    ds = set(datasets_de(item))
    enf = item.get("enfoque")
    if enf not in ENFOQUES:
        err.append(f"enfoque «{enf}» no válido; usa uno de: {', '.join(ENFOQUES)}")
    hall = _norm(item.get("hallazgo") or (item.get("portada") or {}).get("hallazgo_num"))
    for v in videos:
        if v.get("codigo") in (item.get("codigo"), excluir) or v.get("estado") in ("cancelado", "prueba"):
            continue
        if v.get("publicado") is False:
            continue
        dias = abs((f0 - _fecha(v["fecha"])).days)
        comunes = ds & set(v.get("datasets", []))
        if comunes and dias < VENTANAS["dataset"]:
            err.append(f"{v['codigo']} usó {', '.join(comunes)} hace {dias} días (mínimo {VENTANAS['dataset']})")
        if comunes and enf == v.get("enfoque") and dias < VENTANAS["dataset_enfoque"]:
            err.append(f"{v['codigo']} ya hizo el enfoque «{enf}» con {', '.join(comunes)} hace {dias} días (mínimo {VENTANAS['dataset_enfoque']})")
        if _norm(item.get("tema")) == _norm(v.get("tema")) and _norm(item.get("territorio")) == _norm(v.get("territorio")) and dias < VENTANAS["tema_territorio"]:
            avis.append(f"mismo tema y territorio que {v['codigo']} hace {dias} días")
        if comunes and hall and hall.split()[0] in _norm(v.get("hallazgo")) and dias < VENTANAS["hallazgo"]:
            err.append(f"la cifra principal «{hall.split()[0]}» ya se contó en {v['codigo']} hace {dias} días")
    return err, avis


def entrada(g, estado):
    p = g.get("portada", {})
    return {"codigo": g["codigo"], "fecha": g["publicar_en"][:10], "tema": g.get("tema") or p.get("tema"), "datasets": datasets_de(g),
            "enfoque": g.get("enfoque"), "territorio": g.get("territorio"), "periodo": p.get("periodo"),
            "hallazgo": f"{p.get('hallazgo_num', '')} {p.get('hallazgo_txt', '')}".strip(), "tecnica": g.get("tecnica"),
            "graficas": g.get("graficas"), "publicado": estado == "programado" or None, "estado": estado, "sensible": g.get("sensible", False)}


def registrar(codigo, estado):
    h = cargar()
    g = json.load(open(os.path.join(RAIZ, "episodios", codigo, "guion.json")))
    h["videos"] = [v for v in h["videos"] if v["codigo"] != codigo] + [entrada(g, estado)]
    h["videos"].sort(key=lambda v: (v["fecha"], v["codigo"]))
    json.dump(h, open(RUTA, "w"), ensure_ascii=False, indent=1)


def main():
    acc = sys.argv[1]
    h = cargar()
    if acc == "revisar":
        g = json.load(open(os.path.join(RAIZ, "episodios", sys.argv[2], "guion.json")))
        e, a = revisar(g, h["videos"])
    elif acc == "plan":
        plan = json.load(open(sys.argv[2]))
        e, a, previos = [], [], list(h["videos"])
        principal = [d["graficas"][0]["tipo"] for d in plan["dias"]]
        todas = [g["tipo"] for d in plan["dias"] for g in d["graficas"]]
        for t in set(principal):
            if principal.count(t) > 2:
                e.append(f"la gráfica principal «{t}» se usa {principal.count(t)} días (máximo 2 por semana)")
        barras = sum(1 for t in principal if t in ("barras", "barras3d"))
        if barras > 2:
            e.append(f"{barras} días con barras como gráfica principal (máximo 2)")
        tres_d = {t for t in todas if t in ("mapa3d", "linea3d", "histograma3d")}
        if len(tres_d) < 2:
            e.append("la semana debe incluir al menos dos de: mapa3d, linea3d, histograma3d")
        for d in plan["dias"]:
            if len(d.get("hashtags", [])) > 3:
                e.append(f"{d['fecha']}: {len(d['hashtags'])} hashtags (máximo 3)")
        for d in plan["dias"]:
            ee, aa = revisar(d, previos)
            e += [f"{d['fecha']}: {x}" for x in ee]; a += [f"{d['fecha']}: {x}" for x in aa]
            previos.append({**d, "codigo": d.get("codigo", "plan-" + d["fecha"]), "datasets": datasets_de(d), "publicado": True})
    elif acc == "registrar":
        registrar(sys.argv[2], sys.argv[3] if len(sys.argv) > 3 else "producido"); return
    for x in e:
        print("ERROR:", x)
    for x in a:
        print("AVISO:", x)
    print("sin repeticiones" if not e else f"{len(e)} repeticiones")
    sys.exit(1 if e else 0)


if __name__ == "__main__":
    main()
