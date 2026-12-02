# datacolombia-pipeline

Flujo automático de **Data Colombia · Datos que cuentan**: datos abiertos de datos.gov.co → video vertical de 20–30 s con voz (ElevenLabs) → TikTok, Instagram y Threads (Buffer), de lunes a sábado.

## Cómo funciona

| Paso | Quién | Dónde |
|---|---|---|
| 0. Descubrimiento semanal en todo el catálogo (≈8.500 conjuntos): ranking de temas con señales | GitHub Actions `descubrir.yml` (domingos 05:23) | `datos/_candidatos.json` |
| 1. Consulta diaria de los conjuntos del catálogo (esquemas, fecha de actualización) y de cada archivo de `consultas/` | GitHub Actions `datos.yml` (04:17, hora de Bogotá; también al subir una consulta nueva) | `datos/` |
| 2. Elegir el hallazgo del día, verificarlo, escribir guion, narración, composición y texto de publicación | Tarea programada de Claude (lunes a sábado, ~06:40) | `episodios/DC-NNN/` |
| 3. Voz, subtítulos sincronizados, render, portada, música, mezcla, ensamblaje y controles de calidad | GitHub Actions `producir.yml` (se dispara al subir el guion) | `build/`, vistas previas en `episodios/DC-NNN/preview/` |
| 4. Publicar el MP4 en GitHub Pages y programarlo en Buffer para la hora `publicar_en` | `producir.yml` (solo si `config/config.json` → `"publicar": true`) | `episodios/DC-NNN/estado.json` |
| 5. Aviso con vista previa al menos 4 h antes; cancelar si hace falta | Tarea de Claude / `cancelar.yml` | |

**Control «a»:** cada video queda programado y sale solo. Para frenarlo: borrarlo en la app de Buffer, pedírselo a Claude o correr *Actions → Cancelar publicación* con el código.

**Modo prueba:** con `"publicar": false` se produce todo pero no se programa nada.

## Contrato de un episodio (`episodios/DC-NNN/`)

`guion.json`
```json
{
  "codigo": "DC-012",
  "estado": "listo",                       // "listo" dispara la producción
  "publicar_en": "2026-12-01T12:30:00-05:00",
  "sensible": false,                       // true: música más baja, líneas de atención, sin emojis
  "tecnica": "tarjetas",
  "tema": "Homicidios por tipo de arma",       // obligatorios (historial y plan)
  "enfoque": "modalidad",                      // ver ENFOQUES en pipeline/historial.py
  "territorio": "Colombia",
  "graficas": [{"escena": 1, "tipo": "cifra", "contenido": "..."}],
  "fuentes": [{"entidad": "Ministerio de Defensa Nacional", "dataset": "4rxi-8m8d", "consulta": "datos/hurto_mensual.json"}],
  "portada": {"titulo": ["Línea 1", "Línea 2"], "tema": "...", "hallazgo_num": "+40,2 %", "hallazgo_txt": "...",
              "periodo": "...", "fecha": "27 nov. 2026", "lectura": "... (opcional, ≤ 60 caracteres)", "entidades": "Nombre oficial",
              "foto": "fotos/entrantes/2026-12-03/vias_01.jpg", "foto_lugar": "Bogotá",   // opcional: foto propia en la portada
              "grafica": 0},                    // opcional: tarjeta (índice o tipo) cuya gráfica va en la portada si no hay foto
  "escenas": [{"narracion": "Frase que dice la voz.", "min": 3.5}],   // una escena = una tarjeta/plano
  "cierre": 2.0,
  "voz_grabada": "voz/grabacion.mp3",      // opcional: usa una grabación entregada en vez de ElevenLabs
  "texto_publicacion": "Hallazgo... \nFuente: <Entidad>, datos abiertos en www.datos.gov.co. Consulta: <fecha>.\n#DatosAbiertos #Colombia #DataColombia #Tema"
}
```

`cuerpo/index.html`: composición HyperFrames (1080×1920, 30 fps). Debe usar:
- `const D = __DATA__;` — el flujo inyecta `cuerpo/datos.json` + `T` (segundo de inicio de cada escena y, al final, del cierre), `caps` (`[inicio, fin, texto]` de los subtítulos sincronizados con la voz) y `DUR`.
- `__DUR__` en los `data-duration` y `tl.to({}, {duration: 0.01}, D.DUR - 0.01)`.
- La escena `i` ocupa de `D.T[i]` a `D.T[i+1]`; el cierre con logo empieza en `D.T[D.T.length-1]`.
- Plantilla base de 25 s: `kit/tecnicas25/tarjetas/` (tarjeta con cifra, barras 2D `barras` o 3D `barras3d` con three.js, o frase con `[resaltado]`). Las técnicas largas de `kit/tecnicas/` sirven de referencia y deben adaptarse a `D.T`.

Duración: portada 1,5 s + cuerpo + cierre ≤ 30 s. La voz entra 0,25 s después de cada inicio de escena; si no cabe, se repite a velocidad 1,12 y, si aun así no cabe, la producción falla y hay que acortar la narración (unas 50 palabras en total).

## Plan semanal e historial

- `plan/<AAAA-Www>.json` y `.md`: tema, enfoque, gráficas, fuentes, hallazgo preliminar, hashtags y alternativa por día. Se prepara los domingos (tarea «Data Colombia · plan de la semana») y la tarea diaria lo sigue.
- `estado/historial.json`: todos los videos (DC-001 en adelante) con conjunto, enfoque, territorio y hallazgo. `pipeline/historial.py` bloquea repeticiones (mismo conjunto < 7 días; mismo conjunto y enfoque < 30 días; misma cifra principal < 90 días) y registra cada episodio al producirlo o programarlo.

## Controles automáticos (pipeline/qa.py)

Duración ≤ 30 s, 1080×1920, audio presente, sonoridad −20 a −13 LUFS, subtítulos ≤ 42 caracteres, título sin palabras vetadas ni preguntas, texto con «Fuente: … www.datos.gov.co», cifras del texto presentes en la narración o la portada, temas sensibles con líneas de atención y sin emojis.

## Secretos

`ELEVENLABS_API_KEY`, `BUFFER_API_KEY` (Settings → Secrets and variables → Actions). Voz: «Data Colombia - Narradora» (diseñada con Voice Design, propia de la cuenta), `LDiVNBR2CSRy9OaE1TXD`, Eleven Multilingual v2. En el plan Free no se pueden usar voces de la biblioteca (como «Icónica») por API.

## Prueba local

```
pip install numpy scipy pyloudnorm num2words
export HYPERFRAMES_BROWSER_PATH=<ruta a chrome>
python pipeline/producir.py _ejemplo --sin-voz
```

## Formatos, secciones y carrusel (desde el 28 nov. 2026)

- **Huella del video** (en `guion.json` y en el plan): `formato` (A, E, F, G, H; B, C y D en fase 2), `apertura` (desde el 2 dic. 2026 siempre «portada»: `config.video.portada_siempre`), `sonido` (pad, pulso, piano), `duracion` (corta, media, larga), `fondo` (marfil, navy), `transicion` (fundido, corte, barrido). `pipeline/historial.py` la compara con los videos anteriores y bloquea la monotonía.
- **Secciones** (`config/secciones.json`): `seccion` y, opcional, `codigo_seccion`; el código editorial `DC-<SECCIÓN>-<NNN>` aparece en la portada y en `produccion.json`. `"serie": "no-cuentan"` permite 45 s y 550 caracteres.
- **Tarjetas nuevas**: `comparar`, `item`, `pictograma`, `frecuencia`, `histograma3d_foco` (ver `episodios/_formatos/`).
- **Calendario**: 6 videos (lunes a sábado) y 1 carrusel (domingo). Redes: @datosquecuentan; marca: Data Colombia.
- **Carrusel** (`carruseles/CR-NNN/carrusel.json`, ejemplo en `carruseles/_ejemplo/`): `python pipeline/carrusel.py CR-NNN`; el flujo `carrusel.yml` lo captura en 1080×1350, lo sube a Pages y lo programa en Instagram si `publicar` es true.
- **Texto por red**: `buffer.py` agrega el llamado a la acción de `config.buffer.cta` antes de «Fuente:» y usa la versión corta en Threads.
- **Temas sensibles**: quedan como borrador en Buffer hasta que el usuario diga «aprueba DC-NNN» (`buffer-aprobar.yml`).

## Narrativa, fuente en pantalla y expediente (desde el 28 nov. 2026)

- Método DQC: pregunta → evidencia → descubrimiento → significado. Preguntas informativas permitidas (también en el título, empezando por «¿»); exclamaciones no.
- Línea «Fuente: entidad · periodo» automática bajo el encabezado del video (`D.fuente`, desde `fuentes` y `portada.periodo`).
- Expediente de datos: bloque `expediente` en el guion o carrusel; `pipeline/expediente.py CÓDIGO` genera la página que se publica en `expedientes/` de GitHub Pages, con índice.
- Estadísticas: `pipeline/estadisticas.py` agrega tiempo medio, guardados, compartidos, vistas frente a la mediana del canal y un cruce por formato.
