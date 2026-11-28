"""Estadísticas de las publicaciones enviadas por Buffer y análisis por canal, franja horaria y día.

Uso: python pipeline/estadisticas.py            → descarga (necesita BUFFER_API_KEY) y analiza
     python pipeline/estadisticas.py analizar   → solo analiza estado/estadisticas.json
Salida: estado/estadisticas.json (publicaciones con métricas) y estado/estadisticas.md (resumen y recomendación).
Regla: una franja solo se recomienda con al menos 5 publicaciones con 48 h de antigüedad en ese canal; antes, se rota.
"""
import json, os, sys, statistics as st
from datetime import datetime, timedelta, timezone

RAIZ = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(RAIZ, "pipeline"))
BOG = timezone(timedelta(hours=-5))
J = os.path.join(RAIZ, "estado", "estadisticas.json")
MIN_POR_FRANJA = 5
FRANJAS = [("madrugada", 0, 7), ("mañana", 7, 11), ("mediodía", 11, 14), ("tarde", 14, 18), ("noche", 18, 22), ("tarde noche", 22, 24)]
DIAS = ["lunes", "martes", "miércoles", "jueves", "viernes", "sábado", "domingo"]

Q = """query($input: PostsInput!, $after: String) { posts(input: $input, first: 50, after: $after) {
  edges { node { id channelService sentAt dueAt text externalLink metricsUpdatedAt metrics { name type value unit } } }
  pageInfo { hasNextPage endCursor } } }"""


def descargar():
    from buffer import gql
    org = gql("{ account { organizations { id } } }")["account"]["organizations"][0]["id"]
    posts, after = [], None
    while True:
        r = gql(Q, {"input": {"organizationId": org, "filter": {"status": ["sent"]}}, "after": after})["posts"]
        posts += [e["node"] for e in r["edges"]]
        if not r["pageInfo"]["hasNextPage"]:
            break
        after = r["pageInfo"]["endCursor"]
    for p in posts:
        p["m"] = {m["type"]: m["value"] for m in (p.pop("metrics") or []) if m.get("value") is not None}
        p["codigo"] = next((w.strip(".,") for w in (p.get("text") or "").split() if w.startswith(("DC-", "P-", "CR-"))), None)
    json.dump({"descargado": datetime.now(BOG).isoformat(timespec="minutes"), "publicaciones": posts}, open(J, "w"), ensure_ascii=False, indent=1)
    return posts


def franja(h):
    return next(n for n, a, b in FRANJAS if a <= h < b)


def analizar():
    D = json.load(open(J)); ahora = datetime.now(BOG)
    filas = []
    for p in D["publicaciones"]:
        if not p.get("sentAt"):
            continue
        t = datetime.fromisoformat(p["sentAt"].replace("Z", "+00:00")).astimezone(BOG)
        mu = p.get("metricsUpdatedAt")
        if not mu or (datetime.fromisoformat(mu.replace("Z", "+00:00")).astimezone(BOG) - t) < timedelta(hours=1):
            p["m"] = {}  # métricas tomadas al publicar: Buffer aún no las actualiza
        filas.append({"canal": p["channelService"], "hora": t.strftime("%H:%M"), "franja": franja(t.hour), "dia": DIAS[t.weekday()],
                      "edad_h": round((ahora - t).total_seconds() / 3600), "vistas": p["m"].get("views") or p["m"].get("impressions") or p["m"].get("reach"),
                      "interaccion": sum(p["m"].get(k, 0) or 0 for k in ("likes", "comments", "shares", "saves", "reposts", "quotes", "reactions")),
                      "tiempo_medio": p["m"].get("averageTimeWatched"), "guardados": p["m"].get("saves"), "compartidos": (p["m"].get("shares") or 0) + (p["m"].get("reposts") or 0),
                      "fecha": t.strftime("%Y-%m-%d"), "texto": (p.get("text") or "")[:60]})
    # Rendimiento relativo: vistas frente a la mediana del propio canal (≥ 2 = publicación destacada)
    for canal in {f["canal"] for f in filas}:
        vs = [f["vistas"] for f in filas if f["canal"] == canal and f["vistas"] is not None and f["edad_h"] >= 48]
        med = st.median(vs) if vs else None
        for f in filas:
            if f["canal"] == canal:
                f["x_mediana"] = round(f["vistas"] / med, 2) if med and f["vistas"] is not None else None
    L = [f"# Estadísticas de publicación · {D['descargado']}", "", f"{len(filas)} publicaciones enviadas con Buffer.", "",
         "| Canal | Fecha | Hora | Franja | Día | Edad (h) | Vistas | × mediana del canal | Tiempo medio (s) | Guardados | Compartidos | Interacciones |",
         "|---|---|---|---|---|---|---|---|---|---|---|---|"]
    for f in sorted(filas, key=lambda x: (x["canal"], x["fecha"])):
        g_ = lambda k: "—" if f.get(k) is None else (f"{f[k]:.1f}" if isinstance(f[k], float) else f[k])
        L.append(f"| {f['canal']} | {f['fecha']} | {f['hora']} | {f['franja']} | {f['dia']} | {f['edad_h']} | {g_('vistas')} | {g_('x_mediana')} | {g_('tiempo_medio')} | {g_('guardados')} | {g_('compartidos')} | {f['interaccion']} |")
    L += ["", "## Por canal y franja (publicaciones con 48 h o más)", ""]
    rec = {}
    for canal in sorted({f["canal"] for f in filas}):
        L.append(f"**{canal}**")
        maduras = [f for f in filas if f["canal"] == canal and f["edad_h"] >= 48 and f["vistas"] is not None]
        grupos = {}
        for f in maduras:
            grupos.setdefault(f["franja"], []).append(f["vistas"])
        for g, v in sorted(grupos.items()):
            L.append(f"- {g}: {len(v)} publicaciones, mediana {st.median(v):.0f} vistas")
        validas = {g: st.median(v) for g, v in grupos.items() if len(v) >= MIN_POR_FRANJA}
        if len(validas) >= 2:
            mejor = max(validas, key=validas.get); rec[canal] = mejor
            L.append(f"- Recomendación: franja **{mejor}** (mediana {validas[mejor]:.0f} vistas).")
        else:
            L.append(f"- Sin datos suficientes: hacen falta al menos {MIN_POR_FRANJA} publicaciones de 48 h en dos franjas o más. Mientras tanto, se rotan las franjas.")
        L.append("")
    # Por formato (huella del historial): vistas relativas a la mediana del canal
    try:
        H = {v["codigo"]: v for v in json.load(open(os.path.join(RAIZ, "estado", "historial.json")))["videos"]}
        por_fmt = {}
        for p, f in zip([p for p in D["publicaciones"] if p.get("sentAt")], filas):
            h = (H.get(p.get("codigo") or "") or {}).get("huella") or {}
            if h.get("formato") and f.get("x_mediana") is not None:
                por_fmt.setdefault((f["canal"], h["formato"]), []).append(f["x_mediana"])
        if por_fmt:
            L += ["## Por formato (vistas frente a la mediana del canal)", ""]
            L += [f"- {c} · formato {fm}: {len(v)} publicaciones, mediana ×{st.median(v):.2f}" for (c, fm), v in sorted(por_fmt.items())]
            L.append("")
    except Exception as e:  # noqa: BLE001
        L.append(f"(sin cruce por formato: {e})")
    open(os.path.join(RAIZ, "estado", "estadisticas.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    return rec


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] != "analizar":
        descargar()
    analizar()
