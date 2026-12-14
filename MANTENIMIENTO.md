# Mantenimiento · Data Colombia

Guía para que el flujo siga funcionando con el tiempo. El procedimiento diario está en `CLAUDE.md`; aquí están la revisión de salud, la renovación de credenciales y qué hacer cuando algo falla.

## Revisión de salud (semanal, o cuando algo no salió)
1. **Tareas programadas** (en Claude): «piezas del día» (02:53 diario) y «plan de la semana» (domingos 15:47). `list_triggers`: el último disparo debe ser SUCCEEDED.
2. **Flujos de GitHub**: `gh api "repos/datacolombia/datacolombia.github.io/actions/runs?per_page=30" --jq '.workflow_runs[] | [.name,.conclusion,.created_at] | @tsv'`. Mira en especial *Publicar en Facebook* (cada 20 min), *Consultar datos abiertos* (01:17), *Producir episodio*, *Producir carrusel* y *Estadísticas de Buffer* (domingos).
3. **Publicaciones del día**: `estado.json` de cada pieza (`buffer`, `facebook`, `enlaces_publicados`). Si una pieza ya salió, su guion o carrusel debe estar en `"estado": "publicado"`.
4. **Plan**: existe `plan/<semana>.json` con la fecha de hoy y `python pipeline/historial.py plan plan/<semana>.json` sale sin errores.
5. **Sitio**: https://datacolombia.github.io muestra la publicación más reciente.

## Credenciales (las crea y renueva el usuario; Claude nunca las escribe ni las lee)
Todas son secretos de GitHub: https://github.com/datacolombia/datacolombia.github.io/settings/secrets/actions

| Secreto | Para qué | Síntoma cuando falla | Cómo se renueva |
|---|---|---|---|
| `BUFFER_API_KEY` | Programar en TikTok, Instagram y Threads | *Producir* o *Producir carrusel* fallan en «Programar en Buffer» con error de autorización | Buffer → Settings → API → nueva clave; reemplazar el secreto |
| `ELEVENLABS_API_KEY` | Voz de la narradora | *Producir episodio* falla en la voz (401 o sin créditos) | elevenlabs.io → Profile → API keys; revisar créditos del plan |
| `FB_PAGE_TOKEN` | Publicar en la página de Facebook | *Publicar en Facebook* imprime «Meta respondió 190» (clave inválida o vencida) | Ver abajo |

### Renovar la clave de Facebook (`FB_PAGE_TOKEN`)
Se invalida si cambias la contraseña de Facebook, si quitas la app o si cambian tus permisos en la página.
1. https://developers.facebook.com/tools/explorer/2623513261462501/ (app «Data Colombia»). En *Permissions*: `pages_show_list`, `pages_manage_posts`, `pages_read_engagement` y, desde el 14 dic. 2026, **`read_insights`** (sin él, *Estadísticas de Buffer* no puede leer las métricas de Facebook: «(#200) read_insights permission missing»).
2. **Generate Access Token** → «Opt in to current Pages only» → solo **Data Colombia**.
3. Depurador https://developers.facebook.com/tools/debug/accesstoken/ → **Extend Access Token** (la clave de usuario extendida dura unos 60 días: es normal).
4. En el Explorer, con la clave extendida: `1394221123782327?fields=name,access_token` (la página la administra el portafolio, por eso `me/accounts` sale vacío). Copia el `access_token`; en el depurador debe decir *Expires: Never*.
5. Reemplaza el secreto `FB_PAGE_TOKEN` y corre *Publicar en Facebook* con `accion = comprobar`: debe responder «Clave válida para la página «Data Colombia»».

## Fallas frecuentes
- **Instagram rechaza el carrusel en Buffer** («does not support the 'carousel' post type»): el tipo correcto es `post` con varias imágenes (ya corregido en `pipeline/buffer.py`).
- **Buffer recibe imágenes viejas** tras rehacer un carrusel: las URLs llevan `?v=<huella>` y el flujo espera a que GitHub Pages sirva la versión nueva.
- **Una pieza se volvió a producir sin querer** (créditos de voz): la pieza no estaba en `"estado": "publicado"`.
- **Reprogramar una pieza** ya programada: primero *Cancelar publicación* (`cancelar.yml`, sirve para DC- y CR-), luego `"estado": "listo"` y push. `buffer.py` no reprograma un canal que ya tiene publicación en `estado.json`.
- **Republicación Instagram → Facebook**: Meta no dejó unir @datosquecuentan a la cuenta de Meta del perfil personal; por eso Facebook va por la API (`facebook.yml`). Si en el futuro se une, no actives las dos cosas a la vez (saldría doble).
- **Publicación manual de respaldo en Facebook**: Meta Business Suite → Crear reel; en «Publicar en» deja solo la página (quita Instagram si ya salió allí). Anota el enlace en `estado.json` → `enlaces_publicados.facebook` para que el flujo no lo repita.

- **Buffer pierde la autorización de Instagram o Threads** (por ejemplo, después de cambios de seguridad en Meta): *Estado en Buffer* muestra «lost authorization». El editor pulsa *Refresh Connection* en Buffer → Settings → Channels para **cada** canal (Instagram y Threads son conexiones distintas). Luego la publicación fallida se reintenta con *Retry Now* o, si Buffer pide reprogramar, *Editar → Now → Publish Now*.
- **El cron de GitHub no corre en este repositorio** (no hay ninguna corrida `schedule` registrada, ni antes ni después del traslado). Respaldo: la tarea diaria despacha `datos.yml` si no corrió hoy (y los domingos `descubrir.yml` y `estadisticas.yml`), y Facebook usa el relevo `facebook.yml accion=esperar` (espera la hora de cada pieza, publica y se relanza; lo lanzan producir y carrusel). Para revisar: `gh api "…/actions/runs?event=schedule&per_page=10"` y `…/workflows/facebook.yml/runs`.

## Fotos propias
Reglas en `fotos/README.md`. Entrega en `fotos/entrantes/AAAA-MM-DD/` antes de las 22:00 del día anterior; banco reutilizable en `fotos/banco/<sección>/`. Sin crédito de autor: solo «Imagen de referencia».
