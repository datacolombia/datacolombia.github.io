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
        p["codigo"] = codigo_de(p.get("text") or "")
    datos = {"descargado": datetime.now(BOG).isoformat(timespec="minutes"), "publicaciones": posts}
    datos["facebook"] = descargar_facebook()
    json.dump(datos, open(J, "w"), ensure_ascii=False, indent=1)
    return posts


def codigo_de(texto):
    """Código de la pieza: del enlace al expediente (datacolombia.github.io/DC-019.html) o de una palabra DC-/CR-/P-."""
    import re
    m = re.search(r"datacolombia\.github\.io/((?:DC|CR|P)-\d+)", texto)
    if m:
        return m.group(1)
    return next((w.strip(".,") for w in texto.split() if w.startswith(("DC-", "P-", "CR-"))), None)


METRICAS_FB = {
    # post_impressions_unique y total_video_impressions fueron retiradas por Meta (Graph API v25, 2026): se usan las de vistas de medios.
    "reel": ["blue_reels_play_count", "post_video_avg_time_watched", "post_video_social_actions", "post_video_followers"],
    "otro": ["post_total_media_view_unique", "post_media_view", "post_clicks", "post_reactions_by_type_total"],
}


def descargar_facebook():
    """Métricas de Facebook (desde el 14 dic. 2026) con la clave de la página que ya usa facebook.yml (FB_PAGE_TOKEN).
    Lee cada pieza publicada (estado.json → facebook.id). Si la clave no tiene permiso de lectura o una métrica no existe,
    lo anota y sigue: nunca hace fallar el flujo."""
    if not os.environ.get("FB_PAGE_TOKEN"):
        return {"nota": "sin FB_PAGE_TOKEN en este flujo"}
    import glob
    from facebook import graph
    out, errores = [], []
    for ruta in sorted(glob.glob(os.path.join(RAIZ, "episodios", "*", "estado.json")) + glob.glob(os.path.join(RAIZ, "carruseles", "*", "estado.json"))):
        fb = (json.load(open(ruta)).get("facebook") or {})
        if not isinstance(fb, dict) or not fb.get("id"):
            continue
        codigo = os.path.basename(os.path.dirname(ruta))
        tipo = "reel" if fb.get("tipo") == "reel" else "otro"
        m = {}
        for nombre in METRICAS_FB[tipo]:
            try:
                r = graph(f"{fb['id']}/{'video_insights' if tipo == 'reel' else 'insights'}", {"metric": nombre}, metodo="GET")
                for d in r.get("data", []):
                    v = (d.get("values") or [{}])[0].get("value")
                    m[d.get("name", nombre)] = v
            except Exception as e:  # noqa: BLE001
                errores.append(f"{codigo} {nombre}: {str(e)[:120]}")
        out.append({"codigo": codigo, "tipo": tipo, "id": fb["id"], "publicado": fb.get("publicado"), "m": m})
    return {"publicaciones": out, "errores": errores[:20]}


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
    L += indicadores(D, filas)
    open(os.path.join(RAIZ, "estado", "estadisticas.md"), "w").write("\n".join(L) + "\n")
    print("\n".join(L))
    return rec


METAS = {"retencion_tiktok": (21, 35, 45), "mediana_tiktok": (151, 200, 400), "compartidos_1000": (0, 1, 3),
         "seguidores_1000_tiktok": (4.4, 6, 10), "alcance_instagram": (2, 30, 100), "mediana_threads": (18, 30, 60),
         "cuentas_facebook": (1, 15, 80)}  # (línea base 2 nov.–12 dic. 2026, meta 30 días, meta 90 días)


def duracion_de(codigo):
    try:
        return json.load(open(os.path.join(RAIZ, "episodios", codigo, "produccion.json"))).get("duracion")
    except Exception:  # noqa: BLE001
        return None


def relato_de(codigo):
    """Serie y tipo de giro de la pieza (campos del plan de integración, desde el 14 dic. 2026)."""
    for ruta in (os.path.join(RAIZ, "episodios", codigo or "", "guion.json"), os.path.join(RAIZ, "carruseles", codigo or "", "carrusel.json")):
        if codigo and os.path.exists(ruta):
            g = json.load(open(ruta))
            return g.get("serie"), str((g.get("giro") or {}).get("tipo") or "") or None
    return None, None


def indicadores(D, filas):
    """Indicadores del plan de fortalecimiento: retención, compartidos y seguidores por cada 1.000 vistas, por red, serie y giro."""
    L = ["", "## Indicadores frente a las metas (publicaciones con 48 h o más)", "",
         "| Indicador | Valor | Línea base | Meta 30 días | Meta 90 días |", "|---|---|---|---|---|"]
    maduras = [(p, f) for p, f in zip([p for p in D["publicaciones"] if p.get("sentAt")], filas) if f["edad_h"] >= 48]
    def med(xs):
        xs = [x for x in xs if x is not None]
        return round(st.median(xs), 1) if xs else None
    tt = [(p, f) for p, f in maduras if f["canal"] == "tiktok"]
    ret = []
    for p, f in tt:
        cod = p.get("codigo") or codigo_de(p.get("text") or "") or ""
        dur = duracion_de(cod) if cod.startswith("DC-") else None
        if dur and f.get("tiempo_medio"):
            ret.append(100 * f["tiempo_medio"] / dur)
    vistas = sum((f["vistas"] or 0) for _, f in maduras)
    comp = sum((f["compartidos"] or 0) for _, f in maduras)
    seg_tt = sum((p["m"].get("follows") or 0) for p, _ in tt)
    vistas_tt = sum((f["vistas"] or 0) for _, f in tt)
    fb = (D.get("facebook") or {}).get("publicaciones") or []
    cuentas_fb = med([(x["m"] or {}).get("post_total_media_view_unique") for x in fb if x.get("tipo") != "reel"])
    valores = {"retencion_tiktok": med(ret), "mediana_tiktok": med([f["vistas"] for _, f in tt]),
               "compartidos_1000": round(1000 * comp / vistas, 2) if vistas else None,
               "seguidores_1000_tiktok": round(1000 * seg_tt / vistas_tt, 1) if vistas_tt and seg_tt else None,
               "alcance_instagram": med([p["m"].get("reach") for p, f in maduras if f["canal"] == "instagram"]),
               "mediana_threads": med([f["vistas"] for _, f in maduras if f["canal"] == "threads"]),
               "cuentas_facebook": cuentas_fb}
    nombres = {"retencion_tiktok": "Retención media de reels en TikTok (%)", "mediana_tiktok": "Mediana de vistas por pieza en TikTok",
               "compartidos_1000": "Compartidos por cada 1.000 vistas (todas las redes de Buffer)",
               "seguidores_1000_tiktok": "Seguidores por cada 1.000 vistas en TikTok (si Buffer lo entrega)",
               "alcance_instagram": "Mediana de alcance en Instagram", "mediana_threads": "Mediana de visualizaciones en Threads",
               "cuentas_facebook": "Cuentas únicas por publicación en Facebook (carruseles y fotos)"}
    for k, (base, m30, m90) in METAS.items():
        v = valores.get(k)
        L.append(f"| {nombres[k]} | {'—' if v is None else v} | {base} | {m30} | {m90} |")
    grupos = {}
    for p, f in maduras:
        serie, giro = relato_de(p.get("codigo") or codigo_de(p.get("text") or ""))
        if f.get("x_mediana") is None:
            continue
        if serie:
            grupos.setdefault(("serie", serie), []).append(f["x_mediana"])
        if giro:
            grupos.setdefault(("giro", giro), []).append(f["x_mediana"])
    if grupos:
        L += ["", "### Por serie y tipo de giro (vistas frente a la mediana del canal)", ""]
        L += [f"- {t} {n}: {len(v)} publicaciones, mediana ×{st.median(v):.2f}" for (t, n), v in sorted(grupos.items())]
    errs = (D.get("facebook") or {}).get("errores") or []
    if errs:
        L += ["", f"Facebook: {len(errs)} métricas no se pudieron leer (permisos o métricas retiradas por Meta). Primera: {errs[0]}"]
    elif (D.get("facebook") or {}).get("nota"):
        L += ["", "Facebook: " + D["facebook"]["nota"]]
    return L


if __name__ == "__main__":
    if len(sys.argv) < 2 or sys.argv[1] != "analizar":
        descargar()
    analizar()
