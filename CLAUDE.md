# Procedimiento diario · Data Colombia (tarea programada, lunes a sábado)

Ejecución desatendida: no hagas preguntas. Decide con estas reglas y deja constancia en `estado/bitacora.md` y en el aviso final.
Lee primero `README.md` (contrato de episodio) y `config/config.json`. Si existen las skills **produccion-mensual-datos-abiertos** y **kit-publicacion-datos-que-cuentan**, cárgalas para el criterio editorial y de lenguaje; las reglas de este archivo prevalecen sobre ellas en duración (≤ 30 s), voz y publicación (Buffer, sin confirmación por video).

## 1 · Preparar
- Fecha y hora con la herramienta de hora (zona America/Bogota). Día de la semana → formato de la parrilla.
- `git pull`. Revisa `datos/_disponibilidad.json` (fecha de actualización de cada conjunto) y los episodios existentes en `episodios/` (código, tema, fuente, `estado.json`).
- Código nuevo: el mayor `DC-NNN` de `episodios/` más uno (DC-009 a DC-011 ya existen fuera del repositorio: nunca uses un número menor que 013).

## 2 · Parrilla semanal
| Día | Formato | Hora de publicación (`publicar_en`) |
|---|---|---|
| Lunes | Clima de la semana anterior (IDEAM: lluvia o temperatura, con control de calidad) | 12:30 |
| Martes | Seguridad: hurto u homicidio, último mes cerrado | 18:30 |
| Miércoles | Delitos informáticos o fraude digital | 12:30 |
| Jueves | Cruce entre dos fuentes o migración (detenidos en el exterior) | 18:30 |
| Viernes | Territorio: departamento o municipio destacado, o día de la semana | 12:30 |
| Sábado | Histórico o serie larga (no sensible) | 11:30 |

Temas sensibles (víctimas, desaparecidos, violencia sexual) solo de lunes a viernes a las 12:30, con `"sensible": true`. No repitas el mismo conjunto de datos dos días seguidos. Fechas conmemorativas mandan (25 de noviembre: violencia contra las mujeres). Si el formato del día no tiene un hallazgo que pase los controles, usa otro formato y dilo en la bitácora.

## 3 · Datos y verificación
- Los datos llegan con el flujo `datos.yml` (04:17). Para una consulta nueva: crea `consultas/<nombre>.json` (solo agregados, SoQL; ver `pipeline/consultar.py`), haz push y espera a que termine *Consultar datos abiertos* (gh api …/actions/runs); luego `git pull` y lee `datos/<nombre>.json`. Columnas de cada conjunto en `datos/_esquemas/<id>.json`.
- Controles obligatorios: último mes preliminar (compara con el mismo mes del año anterior; si cae mucho, usa el periodo cerrado anterior), rezago de registro en bases por fecha del hecho, años incompletos, misma muestra en ambos periodos, cifras recalculadas desde los datos con código. Cada titular se valida contra la serie completa.
- Entidad emisora: nombre oficial sin siglas ni ciudad («Ministerio de Defensa Nacional»).

## 4 · Escribir el episodio (`episodios/DC-NNN/`)
- `cuerpo/index.html`: copia `kit/tecnicas25/tarjetas/index.html` (3–4 tarjetas: cifra con barras opcionales, cifra sola, o frase con `[resaltado]`). Puedes adaptar otra técnica de `kit/tecnicas/` siempre que respete `D.T`, `D.caps`, `__DATA__` y `__DUR__`.
- `cuerpo/datos.json`: tema y tarjetas (una por escena), cifras exactas.
- `guion.json` según el contrato. Narración: 3–4 escenas, **máximo 300 caracteres hablados** en total (las cifras se leen en palabras: redondea en la voz, «casi 181.000», y deja la cifra exacta en pantalla). Lenguaje periodístico y sobrio, sin «pero mira», «récord», preguntas llamativas. Sin fuentes en el video.
- Portada: título de 2 líneas sobrio y descriptivo; `hallazgo_num` corto; `fecha` = fecha de consulta.
- `texto_publicacion`: 60–90 palabras, hallazgo con cifras, periodo, matices de método, «Fuente: <Entidad>, datos abiertos en www.datos.gov.co. Consulta: <fecha>.» y hashtags `#DatosAbiertos #Colombia #DataColombia #<Tema>`. Temas sensibles: líneas de atención (155, 141 ICBF, 122 Fiscalía) y sin emojis.
- `"estado": "listo"`. Prueba local opcional: `python pipeline/producir.py DC-NNN --sin-voz` (sin gastar créditos).

## 5 · Producir y revisar
- Commit y push (`git pull --rebase` antes). El flujo *Producir episodio* arranca solo. Espera a que termine (≈4 min).
- Si falla, lee el log (`gh api repos/diegopenia/datacolombia-pipeline/actions/runs/<id>/logs`), corrige y vuelve a subir (máximo 2 reintentos). Errores típicos: narración larga, subtítulo largo, texto sin fuente.
- `git pull` y mira **todas** las imágenes de `episodios/DC-NNN/preview/` con Read: textos cortados o superpuestos, cifras correctas, cierre con logo. Si algo está mal y el episodio quedó programado, corre *Cancelar publicación* (`gh api -X POST …/actions/workflows/cancelar.yml/dispatches -f ref=main -f inputs[codigo]=DC-NNN`), corrige y vuelve a producir.

## 6 · Avisar (control «a»)
- Envía con SendUserMessage: código, título, hallazgo en una línea, hora de publicación, canales, enlace al video `https://diegopenia.github.io/datacolombia-pipeline/videos/DC-NNN.mp4`, avisos de calidad y cómo cancelar («dime "cancela DC-NNN"» o *Actions → Cancelar publicación*). Si `config.publicar` es false, di que es modo prueba y que no se programó nada.
- Adjunta con SendUserFile una hoja de contacto de las vistas previas.
- Agrega una línea a `estado/bitacora.md` (fecha, código, tema, fuente, hora, estado, créditos de voz usados) y haz push.
