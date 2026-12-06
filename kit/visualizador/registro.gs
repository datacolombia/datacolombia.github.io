/**
 * Registro de descargas del visualizador de contratación pública (https://datacolombia.github.io/secop.html).
 *
 * Se pega en Extensiones → Apps Script de una hoja de Google del responsable y se implementa como aplicación web
 * (Ejecutar como: Yo · Quién tiene acceso: Cualquier persona). Ver kit/visualizador/REGISTRO.md.
 *
 * Recibe el token de «Iniciar sesión con Google», lo verifica con Google (que sea para nuestro ID de cliente, que no
 * haya vencido y que el correo esté verificado) y agrega una fila a la hoja «Descargas». Nunca recibe contraseñas.
 */
const CLIENT_ID = 'PEGAR_AQUI_EL_ID_DE_CLIENTE.apps.googleusercontent.com';
// Si el script no está dentro de la hoja (proyecto independiente), pon aquí el ID de la hoja (está en su URL).
const HOJA_ID = '';
const ORIGEN = 'https://datacolombia.github.io';
const HOJA = 'Descargas';
const COLUMNAS = ['fecha', 'correo', 'nombre', 'perfil', 'boletin', 'autorizacion', 'politica_version', 'informe',
  'anio', 'departamento', 'mes', 'modalidad', 'persona_natural', 'servicios', 'rango_valor', 'entidad', 'contratista_nit', 'enlace'];

function doPost(e) {
  try {
    const d = JSON.parse(e.postData.contents);
    if (d.origen !== ORIGEN) return salida({ok: false, error: 'origen'});
    const info = verificar(d.credential);
    if (!info) return salida({ok: false, error: 'token'});
    if (d.autorizacion !== true) return salida({ok: false, error: 'sin autorización'});
    const f = d.filtros || {};
    const fila = [new Date(), info.email, info.name || '', limpiar(d.perfil), d.boletin ? 'sí' : 'no', 'sí', limpiar(d.politica_version),
      limpiar(d.informe), limpiar(f.anio), limpiar(f.dpto), limpiar(f.mes), limpiar(f.f), limpiar(f.n), limpiar(f.s), limpiar(f.r),
      limpiar(f.ent), limpiar(f.nit), limpiar(d.enlace)];
    const lock = LockService.getScriptLock(); lock.waitLock(10000);
    try { hoja().appendRow(fila); } finally { lock.releaseLock(); }
    return salida({ok: true});
  } catch (err) {
    return salida({ok: false, error: String(err).slice(0, 200)});
  }
}

function doGet() { return salida({ok: true, servicio: 'registro de descargas Data Colombia'}); }

// Verificación del token de Google: firma y vigencia (las comprueba Google), destinatario (aud) y correo verificado.
function verificar(token) {
  if (!token || typeof token !== 'string' || token.length > 5000) return null;
  const r = UrlFetchApp.fetch('https://oauth2.googleapis.com/tokeninfo?id_token=' + encodeURIComponent(token), {muteHttpExceptions: true});
  if (r.getResponseCode() !== 200) return null;
  const t = JSON.parse(r.getContentText());
  const valido = t.aud === CLIENT_ID && (t.iss === 'accounts.google.com' || t.iss === 'https://accounts.google.com') &&
    String(t.email_verified) === 'true' && Number(t.exp) * 1000 > Date.now();
  return valido ? {email: t.email, name: t.name} : null;
}

function hoja() {
  const libro = HOJA_ID ? SpreadsheetApp.openById(HOJA_ID) : SpreadsheetApp.getActiveSpreadsheet();
  let h = libro.getSheetByName(HOJA);
  if (!h) { h = libro.insertSheet(HOJA); h.appendRow(COLUMNAS); h.setFrozenRows(1); }
  return h;
}

// Evita fórmulas inyectadas en la hoja y textos excesivos.
function limpiar(v) {
  if (v === undefined || v === null) return '';
  let s = String(v).slice(0, 300);
  if (/^[=+\-@]/.test(s)) s = "'" + s;
  return s;
}

function salida(o) { return ContentService.createTextOutput(JSON.stringify(o)).setMimeType(ContentService.MimeType.JSON); }
