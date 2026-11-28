# Procedimiento diario · Data Colombia (tarea programada, lunes a sábado)

Ejecución desatendida: no hagas preguntas. Decide con estas reglas y deja constancia en `estado/bitacora.md` y en el aviso final.
Lee primero `README.md` (contrato de episodio) y `config/config.json`. Si existen las skills **produccion-mensual-datos-abiertos** y **kit-publicacion-datos-que-cuentan**, cárgalas para el criterio editorial y de lenguaje; las reglas de este archivo prevalecen sobre ellas en duración (≤ 30 s), voz y publicación (Buffer, sin confirmación por video).

## 0 · Planificación semanal (tarea de los domingos)
- Después del descubrimiento del domingo, prepara `plan/<AAAA-Www>.json` para lunes a sábado siguiendo la parrilla (sección 2), con la misma estructura de `plan/2026-W49.json`: por día, fecha, hora, formato, tema, `enfoque` (lista en `pipeline/historial.py`), territorio, fuentes (entidad + dataset), pregunta de análisis, hallazgo preliminar con cifras reales consultadas, estado de los datos, gráficas por escena (`mapa3d`, `linea3d`, `histograma3d`, `barras3d`, `barras`, `cifra`, `frase`), sensible, hashtags (máximo 3, ver `config/hashtags.json`), riesgos y alternativa.
- Consulta los datos necesarios (archivos en `consultas/`, flujo *Consultar datos abiertos*) para que los hallazgos preliminares sean reales; marca «por verificar» lo que dependa de datos aún no publicados o de saltos atípicos.
- **Sin repeticiones:** `python pipeline/historial.py plan plan/<semana>.json` debe salir sin errores (mismo conjunto ≥ 7 días, mismo conjunto y enfoque ≥ 30 días, misma cifra principal ≥ 90 días). Varía los enfoques y las gráficas: la gráfica principal de cada día no se repite más de 2 veces en la semana, máximo 2 días con barras (2D o 3D) como principal y al menos dos de mapa3d, linea3d e histograma3d (el revisor del plan lo exige).
- `python pipeline/plan_md.py plan/<semana>.json`, push, y envía al usuario con SendUserMessage la tabla de la semana (día, hora, tema, enfoque, gráficas principales, estado de los datos) con el enlace `https://github.com/diegopenia/datacolombia-pipeline/blob/main/plan/<semana>.md`. Indica que puede pedir cambios antes del lunes.

## 1 · Preparar
- Fecha y hora con la herramienta de hora (zona America/Bogota). Día de la semana → formato de la parrilla.
- `git pull`. Revisa `datos/_disponibilidad.json` (fecha de actualización de cada conjunto) y los episodios existentes en `episodios/` (código, tema, fuente, `estado.json`).
- Código nuevo: el mayor `DC-NNN` entre `episodios/` y `estado/historial.json`, más uno (DC-001 a DC-012 ya existen: el primero del flujo es DC-013). `P-NNN` son pruebas.
- **Plan de la semana:** abre `plan/<semana>.json` (el que incluye la fecha de hoy en `dias`) y produce exactamente el día que toca: tema, enfoque, fuentes, gráficas, hora y hashtags. Solo te apartas si los datos no pasan los controles: entonces usa la `alternativa` (o el siguiente candidato del descubrimiento), verifícala con `python pipeline/historial.py` y explica el cambio en el aviso y en el plan (`"cambio": "..."` en ese día). Si no hay plan para hoy, haz primero la planificación de la sección 0 para lo que queda de la semana.

## 2 · Parrilla semanal
| Día | Formato | Hora de publicación (`publicar_en`) |
|---|---|---|
| Lunes | Clima de la semana anterior (IDEAM: lluvia o temperatura, con control de calidad) | 12:30 |
| Martes | Seguridad: hurto u homicidio, último mes cerrado | 18:30 |
| Miércoles | Delitos informáticos o fraude digital | 12:30 |
| Jueves | **Tema nuevo del descubrimiento** (`datos/_candidatos.json`) o cruce entre dos fuentes | 18:30 |
| Viernes | Territorio: departamento o municipio destacado (incluida la contratación de Cúcuta, `esjx-krut`) o día de la semana | 12:30 |
| Sábado | Histórico o serie larga (no sensible), o un segundo tema del descubrimiento | 11:30 |

Temas sensibles (víctimas, desaparecidos, violencia sexual) solo de lunes a viernes a las 12:30, con `"sensible": true`. No repitas el mismo conjunto de datos dos días seguidos. Fechas conmemorativas mandan (25 de noviembre: violencia contra las mujeres). Si el formato del día no tiene un hallazgo que pase los controles, usa otro formato y dilo en la bitácora.

## 3 · Datos y verificación
- **Descubrimiento automático** (`descubrir.yml`, domingos 05:23): recorre el catálogo completo de datos.gov.co (≈8.500 conjuntos), descarta lo administrativo, lo desactualizado y lo que no tiene fecha, puntúa por tema (`config/temas.json`), frescura y popularidad, y perfila los mejores 30 con serie mensual, variación interanual, mes atípico y principal categoría. Resultado: `datos/_candidatos.json` (con `notas` de método) y `datos/descubrimiento/<id>.json`. Al menos 1–2 videos por semana deben salir de aquí. Antes de usar un candidato: lee su esquema y descripción en datos.gov.co (`/api/views/<id>.json` vía una consulta), confirma qué cuenta cada fila, verifica la serie con tus propias consultas y desconfía de saltos que coincidan con cambios de registro. Si un conjunto descubierto funciona bien, agrégalo a `config/catalogo.json` con sus notas de uso.
- Los datos llegan con el flujo `datos.yml` (04:17). Para una consulta nueva: crea `consultas/<nombre>.json` (solo agregados, SoQL; ver `pipeline/consultar.py`), haz push y espera a que termine *Consultar datos abiertos* (gh api …/actions/runs); luego `git pull` y lee `datos/<nombre>.json`. Columnas de cada conjunto en `datos/_esquemas/<id>.json`.
- Controles obligatorios: último mes preliminar (compara con el mismo mes del año anterior; si cae mucho, usa el periodo cerrado anterior), rezago de registro en bases por fecha del hecho, años incompletos, misma muestra en ambos periodos, cifras recalculadas desde los datos con código. Cada titular se valida contra la serie completa.
- Entidad emisora: nombre oficial sin siglas ni ciudad («Ministerio de Defensa Nacional»).

## 4 · Escribir el episodio (`episodios/DC-NNN/`)
- `cuerpo/index.html`: copia `kit/tecnicas25/tarjetas/index.html` (3–4 tarjetas). Cada tarjeta tiene cifra (`big`) o frase (`frase` con `[resaltado]`) y, como máximo, UNA gráfica: `barras` (2D), o en 3D con three.js (luz, sombras, cámara en movimiento): `barras3d` (`[[etiqueta, valor]]`, 3–6 periodos), `mapa3d` (`{"DEPARTAMENTO": valor}`, relieve por departamento y leyenda de los 3 primeros; `mapa3d_top`), `linea3d` (`[[etiqueta, valor]]`, 8–40 puntos; se dibuja de izquierda a derecha; `linea3d_marcas` para etiquetar puntos; `linea3d_desde_cero` si la base debe ser cero) o `histograma3d` (`{"filas": [...], "columnas": [...], "valores": [[...]]}`, p. ej. año × mes o arma × año). Usa la gráfica que indica el plan. Puedes adaptar otra técnica de `kit/tecnicas/` siempre que respete `D.T`, `D.caps`, `__DATA__` y `__DUR__`.
- `cuerpo/datos.json`: tema y tarjetas (una por escena), cifras exactas.
- `guion.json` según el contrato, con `tema`, `enfoque`, `territorio` y `graficas` copiados del plan (el flujo rechaza el episodio si falta alguno o si repite información reciente del historial). Narración: 3–4 escenas, **máximo 300 caracteres hablados** en total (las cifras se leen en palabras: redondea en la voz, «casi 181.000», y deja la cifra exacta en pantalla). Lenguaje periodístico y sobrio, sin «pero mira», «récord», preguntas llamativas. Sin fuentes en el video.
- **Pronunciación natural (obligatorio):** escribe la narración tal como la diría una presentadora colombiana, con cada palabra y cifra bien dicha. El flujo convierte las cifras a palabras con concordancia («casi 181.000 hurtos» → «ciento ochenta y un mil hurtos»; «21 municipios» → «veintiún municipios»; «31 víctimas» → «treinta y una víctimas»; «7,2 %» → «siete coma dos por ciento») y bloquea lecturas dudosas antes de gastar créditos (`pipeline/test_lectura.py`, `revisar_lectura`). Después de producir, lee `texto_hablado` en `produccion.json` palabra por palabra: si algo sonaría raro (siglas, años seguidos de sustantivo como «2021 casos», abreviaturas, nombres propios difíciles), reescribe la narración con palabras («dos mil veintiún casos» no: «2.021 casos»; siglas desarrolladas; «Bogotá D. C.» → «Bogotá») y vuelve a producir. Nunca dejes en la voz siglas, símbolos, rangos con guion ni cifras con más de tres grupos.
- **Voz grabada:** si el usuario entrega una grabación, cópiala a `episodios/DC-NNN/voz/grabacion.mp3`, pon `"voz_grabada": "voz/grabacion.mp3"` en el guion y escribe las escenas con exactamente lo que dice la grabación (cortada en sus pausas); no se gastan créditos.
- Portada: título de 2 líneas sobrio y descriptivo; `hallazgo_num` corto; `fecha` = fecha de consulta.
- `texto_publicacion` (perspectiva noticiosa, siempre): 60–90 palabras antes de la fuente.
  1. **Lead**: primera frase con el hecho y la cifra principal (qué, cuánto, dónde, cuándo), máximo 40 palabras, sin adjetivos llamativos.
  2. **Contexto**: comparación (año anterior, serie) y, si aporta, un dato de contexto **solo de fuente oficial** (entidades públicas, normas, boletines en dominios .gov.co), verificado ese día con WebSearch/WebFetch y citado por su nombre. Nunca de prensa, redes ni blogs.
  3. **Método**: qué cuenta la base (casos denunciados, víctimas registradas, procesos publicados), si hay meses preliminares o cambios de registro.
  4. «Fuente: <Entidad emisora oficial>, datos abiertos en www.datos.gov.co. Consulta: <fecha>.»
  5. **Hashtags: máximo 3** (`config/hashtags.json`): #DataColombia + 1 temático específico del tema + 1 geográfico si hay territorio concreto (o #DatosAbiertos si es nacional). Nunca #fyp, #viral, #parati ni hashtags sin relación.
  Temas sensibles: líneas de atención (155, 141 ICBF, 122 Fiscalía) y sin emojis. El flujo revisa lead, fuente, consulta, enlaces solo oficiales, hashtags y lenguaje sensacionalista, y rechaza el texto si falla.
- `"estado": "listo"`. Prueba local opcional: `python pipeline/producir.py DC-NNN --sin-voz` (sin gastar créditos).

## 5 · Producir y revisar
- Commit y push (`git pull --rebase` antes). El flujo *Producir episodio* arranca solo. Espera a que termine (≈4 min).
- Si falla, lee el log (`gh api repos/diegopenia/datacolombia-pipeline/actions/runs/<id>/logs`), corrige y vuelve a subir (máximo 2 reintentos). Errores típicos: narración larga, subtítulo largo, texto sin fuente.
- `git pull` y mira **todas** las imágenes de `episodios/DC-NNN/preview/` con Read: textos cortados o superpuestos, cifras correctas, cierre con logo. Si algo está mal y el episodio quedó programado, corre *Cancelar publicación* (`gh api -X POST …/actions/workflows/cancelar.yml/dispatches -f ref=main -f inputs[codigo]=DC-NNN`), corrige y vuelve a producir.

## 6 · Avisar (control «a»)
- Envía con SendUserMessage: código, título, hallazgo en una línea, hora de publicación, canales, enlace al video `https://diegopenia.github.io/datacolombia-pipeline/videos/DC-NNN.mp4`, avisos de calidad y cómo cancelar («dime "cancela DC-NNN"» o *Actions → Cancelar publicación*). Si `config.publicar` es false, di que es modo prueba y que no se programó nada.
- Adjunta con SendUserFile una hoja de contacto de las vistas previas.
- Agrega una línea a `estado/bitacora.md` (fecha, código, tema, fuente, hora, estado, créditos de voz usados) y haz push.
