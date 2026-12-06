# Registro con Google para descargar informes del visualizador

Las gráficas, el buscador y los historiales de `secop.html` son libres. Para descargar los Excel (informe filtrado e historial de contratista), la persona inicia sesión con Google, autoriza el tratamiento de sus datos y cada descarga queda en una hoja de Google del responsable.

Se activa solo cuando `config/visualizador.json` tiene **los tres** datos: `google_client_id`, `registro_url` y `responsable` (nombre y correo). Mientras falte uno, las descargas siguen libres y no se pide nada. La política se publica en `privacidad.html` desde `kit/visualizador/privacidad.html`.

## 1 · Credencial de Google (Google Cloud Console, ~10 min)
1. Entra a https://console.cloud.google.com con la cuenta del proyecto y crea un proyecto llamado «Data Colombia».
2. **Google Auth Platform → Branding** (o *APIs y servicios → Pantalla de consentimiento de OAuth*):
   - Tipo de usuario: **Externo**.
   - Nombre de la app: **Data Colombia**; correo de asistencia; logo opcional.
   - Página principal: `https://datacolombia.github.io`.
   - Política de privacidad: `https://datacolombia.github.io/privacidad.html`.
3. **Público (Audience)**: pulsa **Publicar app** (estado «En producción»). Si queda en «Prueba», solo podrán entrar los usuarios de prueba. Con los permisos básicos (`openid`, `email`, `profile`) Google no exige verificación.
4. **Clientes → Crear cliente** (o *Credenciales → Crear credenciales → ID de cliente de OAuth*):
   - Tipo: **Aplicación web**.
   - Nombre: «Visualizador SECOP».
   - Orígenes autorizados de JavaScript: `https://datacolombia.github.io` (sin barra al final).
   - No hace falta URI de redireccionamiento.
5. Copia el **ID de cliente**, que termina en `.apps.googleusercontent.com`. No es secreto. **No compartas el «secreto del cliente»**: no se usa.

## 2 · Hoja y script de registro (~5 min)
1. Crea una hoja de Google, por ejemplo «Data Colombia · descargas del visualizador».
2. **Extensiones → Apps Script**: borra el contenido y pega `kit/visualizador/registro.gs`. En la primera línea reemplaza `PEGAR_AQUI_EL_ID_DE_CLIENTE…` por el ID de cliente.
3. **Implementar → Nueva implementación → Aplicación web**:
   - Ejecutar como: **Yo**.
   - Quién tiene acceso: **Cualquier persona**.
   - Autoriza los permisos que pide (la hoja y conexiones externas para verificar el token).
4. Copia la **URL de la aplicación web**, que termina en `/exec`.

## 3 · Activar
Pon en `config/visualizador.json` el ID de cliente, la URL `/exec` y los datos del responsable (nombre, documento y correo para solicitudes de datos), y corre *Publicar expedientes*.

## Qué queda en la hoja «Descargas»
Una fila por descarga con: fecha, correo, nombre, perfil, boletín (sí/no), autorización y versión de la política (prueba de la autorización), tipo de informe, filtros usados, NIT del contratista consultado y enlace.

El script verifica el token con Google: que sea para este ID de cliente, que no esté vencido y que el correo esté verificado. Así nadie puede escribir filas falsas en nombre de otra persona.

## Derechos de los titulares
Las solicitudes llegan al correo del responsable:
- Consultas: 10 días hábiles.
- Reclamos: 15 días hábiles.

Para suprimir a alguien, borra sus filas de la hoja. Solo quien marcó la casilla de seguimiento (columna «boletin» = sí) recibe correos.

## 4 · Avisos de seguimiento (`kit/visualizador/avisos.gs`)
Quien descarga el historial de un contratista, o un informe filtrado por entidad, y marca la casilla de seguimiento recibe un correo los lunes a las 7:00. El correo solo sale si ese NIT o esa entidad firmó contratos nuevos en SECOP en los últimos 21 días que la persona no haya recibido antes.

- **Cuenta:** el script corre en datacolombia.info@gmail.com, así que los correos salen desde ahí. La hoja de registro debe estar compartida con esa cuenta como editora.
- **Instalación:**
  1. En script.google.com, con datacolombia.info, crea un proyecto «Data Colombia - avisos» y pega `avisos.gs`.
  2. Ejecuta `instalar()` y autoriza los permisos. Crea el disparador semanal y las pestañas «Avisos» y «Bajas».
  3. Implementa como aplicación web (Ejecutar como: Yo · Quién tiene acceso: Cualquier persona). Esa URL atiende el enlace «Darme de baja» de cada correo.
- **Prueba:** ejecuta `probarCon('correo@ejemplo.com')`. Envía a esa dirección el aviso de sus seguimientos con contratos de los últimos 120 días, aunque ya se hayan enviado.
- **Registro:**
  - Pestaña «Avisos»: qué contrato se avisó a quién, para no repetirlo.
  - Pestaña «Bajas»: quién se dio de baja; nunca vuelve a recibir avisos.
- **Límites:** MailApp permite unos 100 destinatarios al día en cuentas gratuitas. El script se detiene en 90; si hace falta más, pasar a Bird.
