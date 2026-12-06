/**
 * Avisos de seguimiento de Data Colombia: contratos nuevos de un contratista o de una entidad en SECOP.
 *
 * Corre en la cuenta de la marca (datacolombia.info@gmail.com), así que los correos salen desde esa dirección.
 * Lee la hoja de registro (pestaña «Descargas»): quien descargó el historial de un contratista o un informe filtrado
 * por entidad y marcó «boletin = sí» queda suscrito a ese seguimiento. Cada lunes consulta SECOP Integrado (rpmr-utcd)
 * y, si hay contratos firmados en los últimos 21 días que esa persona no ha recibido, le envía un correo.
 * Si no hay nada nuevo no envía nada. Cada correo trae un enlace para darse de baja (pestaña «Bajas»).
 *
 * Instalación (ver kit/visualizador/REGISTRO.md): pegar en un proyecto de Apps Script de datacolombia.info,
 * ejecutar instalar() una vez (pide permisos) e implementar como aplicación web (Ejecutar como: Yo · Cualquiera).
 */
const HOJA_ID = '1TFvTkV5pVcOHoIfRzvFwpv-uS3YUshH4R_bh2YS0_70';
const API = 'https://www.datos.gov.co/resource/rpmr-utcd.json';
const SITIO = 'https://datacolombia.github.io';
const DIAS = 21;          // ventana de búsqueda: SECOP carga contratos con días de rezago
const MAX_LISTA = 15;     // contratos por seguimiento en cada correo
const MAX_CORREOS = 90;   // tope por ejecución (cuota diaria de MailApp en cuentas gratuitas: 100)

function instalar() {
  const p = PropertiesService.getScriptProperties();
  if (!p.getProperty('SECRETO')) p.setProperty('SECRETO', Utilities.getUuid() + Utilities.getUuid());
  ScriptApp.getProjectTriggers().filter(t => t.getHandlerFunction() === 'enviarAvisos').forEach(t => ScriptApp.deleteTrigger(t));
  ScriptApp.newTrigger('enviarAvisos').timeBased().onWeekDay(ScriptApp.WeekDay.MONDAY).atHour(7).inTimezone('America/Bogota').create();
  hoja('Avisos', ['fecha', 'correo', 'seguimiento', 'clave', 'contrato']);
  hoja('Bajas', ['fecha', 'correo']);
  return 'Instalado: avisos los lunes a las 7:00 (hora de Bogotá). Correos restantes hoy: ' + MailApp.getRemainingDailyQuota();
}

// ---------- envío semanal ----------
function enviarAvisos(prueba) {
  const subs = suscripciones();
  const bajas = new Set(filas('Bajas').map(f => String(f[1]).toLowerCase()));
  const enviados = new Set(filas('Avisos').map(f => [String(f[1]).toLowerCase(), f[3], f[4]].join('|')));
  const porCorreo = {};
  for (const s of subs) if (!bajas.has(s.correo)) (porCorreo[s.correo] = porCorreo[s.correo] || []).push(s);
  const desde = Utilities.formatDate(new Date(Date.now() - DIAS * 864e5), 'America/Bogota', "yyyy-MM-dd'T'00:00:00");
  const cache = {};
  let correos = 0;
  const registro = [];
  for (const [correo, lista] of Object.entries(porCorreo)) {
    if (correos >= Math.min(MAX_CORREOS, MailApp.getRemainingDailyQuota())) break;
    const bloques = [];
    for (const s of lista) {
      const clave = s.tipo + ':' + s.valor;
      cache[clave] = cache[clave] || contratosNuevos(s, desde);
      const nuevos = cache[clave].filter(c => prueba || !enviados.has([correo, clave, c.id].join('|')));
      if (nuevos.length) bloques.push({s: nombrar(s, nuevos), nuevos, clave});
    }
    if (!bloques.length) continue;
    MailApp.sendEmail({to: correo, subject: asunto(bloques), htmlBody: cuerpo(correo, bloques), name: 'Data Colombia', replyTo: 'datacolombia.info@gmail.com'});
    correos++;
    if (!prueba) for (const b of bloques) for (const c of b.nuevos.slice(0, MAX_LISTA)) registro.push([new Date(), correo, b.s.nombre, b.clave, c.id]);
  }
  if (registro.length) hoja('Avisos').getRange(hoja('Avisos').getLastRow() + 1, 1, registro.length, 5).setValues(registro);
  return 'Correos enviados: ' + correos;
}

// Envía a una sola dirección el aviso de sus seguimientos, aunque los contratos ya se hayan avisado (para probar).
function probarCon(correo) {
  const subs = suscripciones().filter(s => s.correo === String(correo).toLowerCase());
  if (!subs.length) return 'Esa dirección no tiene seguimientos con boletín = sí.';
  const desde = Utilities.formatDate(new Date(Date.now() - 120 * 864e5), 'America/Bogota', "yyyy-MM-dd'T'00:00:00");
  const bloques = subs.map(s => { const n = contratosNuevos(s, desde); return {s: nombrar(s, n), nuevos: n, clave: s.tipo + ':' + s.valor}; }).filter(b => b.nuevos.length);
  if (!bloques.length) return 'Sin contratos en los últimos 120 días para sus seguimientos.';
  MailApp.sendEmail({to: correo, subject: '[Prueba] ' + asunto(bloques), htmlBody: cuerpo(correo, bloques), name: 'Data Colombia', replyTo: 'datacolombia.info@gmail.com'});
  return 'Prueba enviada a ' + correo;
}

// Prueba sin suscripción: envía a `correo` el aviso de un NIT con sus contratos de los últimos 120 días.
function probarNit(correo, nit) {
  correo = correo || Session.getEffectiveUser().getEmail(); nit = String(nit || '890903938');
  const desde = Utilities.formatDate(new Date(Date.now() - 120 * 864e5), 'America/Bogota', "yyyy-MM-dd'T'00:00:00");
  const s = {correo, tipo: 'nit', valor: nit, nombre: 'NIT ' + nit}, n = contratosNuevos(s, desde);
  if (!n.length) return 'Sin contratos recientes para ese NIT.';
  MailApp.sendEmail({to: correo, subject: '[Prueba] ' + asunto([{s: nombrar(s, n), nuevos: n}]), htmlBody: cuerpo(correo, [{s: nombrar(s, n), nuevos: n}]), name: 'Data Colombia', replyTo: 'datacolombia.info@gmail.com'});
  return 'Prueba enviada a ' + correo + ' con ' + n.length + ' contratos.';
}

// Suscripciones vigentes: la última descarga de cada persona para cada contratista o entidad, con boletín = sí.
function suscripciones() {
  const F = filas('Descargas'), cab = hoja('Descargas').getRange(1, 1, 1, hoja('Descargas').getLastColumn()).getValues()[0];
  const i = n => cab.indexOf(n);
  const out = {};
  for (const f of F) {
    const correo = String(f[i('correo')] || '').toLowerCase().trim();
    if (!correo || f[i('boletin')] !== 'sí') continue;
    const nit = String(f[i('contratista_nit')] || '').replace(/\D/g, '');
    const ent = String(f[i('entidad')] || '').trim();
    if (nit.length >= 6) out[correo + '|nit|' + nit] = {correo, tipo: 'nit', valor: nit, nombre: 'NIT ' + nit};
    if (ent) out[correo + '|ent|' + ent] = {correo, tipo: 'ent', valor: ent, nombre: ent};
  }
  return Object.values(out);
}

// ---------- SECOP ----------
function variantesNit(n) {
  const P = [3, 7, 13, 17, 19, 23, 29, 37, 41, 43, 47, 53, 59, 67, 71];
  let s = 0; n.split('').reverse().forEach((d, k) => { s += Number(d) * (P[k] || 0); });
  s %= 11; const dv = s > 1 ? 11 - s : s;
  const puntos = n.replace(/\B(?=(\d{3})+(?!\d))/g, '.');
  return [n, n + '-' + dv, n + dv, puntos, puntos + '-' + dv];
}
const lit = s => "'" + String(s).replace(/'/g, "''") + "'";
const NATURAL = "(upper(tipo_documento_proveedor) like '%DULA%' or upper(tipo_documento_proveedor) like '%PERSONA NATURAL%' or upper(tipo_documento_proveedor) like '%PROTECCI%')";

function contratosNuevos(s, desde) {
  const filtro = s.tipo === 'nit'
    ? 'documento_proveedor in (' + variantesNit(s.valor).map(lit).join(',') + ') and not ' + NATURAL
    : 'nombre_de_la_entidad = ' + lit(s.valor);
  const q = {
    $select: 'numero_del_contrato, nombre_de_la_entidad, nom_raz_social_contratista, tipo_documento_proveedor, objeto_a_contratar, valor_contrato, fecha_de_firma_del_contrato, url_contrato',
    $where: filtro + " and fecha_de_firma_del_contrato >= '" + desde + "'", $limit: 3000,
  };
  const url = API + '?' + Object.entries(q).map(([k, v]) => k + '=' + encodeURIComponent(v)).join('&');
  const r = UrlFetchApp.fetch(url, {muteHttpExceptions: true, headers: {Accept: 'application/json'}});
  if (r.getResponseCode() !== 200) return [];
  const vistos = {}, L = [];
  for (const c of JSON.parse(r.getContentText())) {
    const id = c.url_contrato || c.numero_del_contrato; if (!id || vistos[id]) continue; vistos[id] = 1;
    const natural = /c[ée]dula|persona natural|protecci/i.test(c.tipo_documento_proveedor || '');
    L.push({id, fecha: (c.fecha_de_firma_del_contrato || '').slice(0, 10), entidad: c.nombre_de_la_entidad || '', objeto: c.objeto_a_contratar || '',
      contratista: natural ? 'Persona natural' : (c.nom_raz_social_contratista || ''), valor: Number(c.valor_contrato) || 0, url: c.url_contrato || ''});
  }
  return L.sort((a, b) => b.fecha.localeCompare(a.fecha) || b.valor - a.valor);
}

// Para un NIT, el nombre visible es la razón social que trae SECOP.
function nombrar(s, nuevos) {
  return s.tipo === 'nit' && nuevos.length && nuevos[0].contratista ? Object.assign({}, s, {nombre: nuevos[0].contratista + ' (NIT ' + s.valor + ')'}) : s;
}

// ---------- correo ----------
function asunto(bloques) {
  const n = bloques.reduce((t, b) => t + b.nuevos.length, 0);
  return n + (n === 1 ? ' contrato nuevo' : ' contratos nuevos') + ' en SECOP · ' + (bloques.length === 1 ? bloques[0].s.nombre : bloques.length + ' seguimientos') + ' · Data Colombia';
}
function plata(v) {
  const f = (x, d) => x.toLocaleString('es-CO', {maximumFractionDigits: d});
  if (v >= 1e12) return '$' + f(v / 1e12, 1) + ' billones';
  if (v >= 1e9) return '$' + f(v / 1e9, 1) + ' mil millones';
  if (v >= 1e6) return '$' + f(v / 1e6, 1) + ' millones';
  return '$' + f(v, 0);
}
const esc = s => String(s).replace(/[&<>"]/g, c => ({'&': '&amp;', '<': '&lt;', '>': '&gt;', '"': '&quot;'}[c]));
function cuerpo(correo, bloques) {
  const baja = ScriptApp.getService().getUrl() + '?baja=' + encodeURIComponent(correo) + '&t=' + firma(correo);
  const secciones = bloques.map(b => {
    const enlace = SITIO + '/secop.html?' + (b.s.tipo === 'nit' ? 'nit=' + b.s.valor : 'ent=' + encodeURIComponent(b.s.valor) + '&anio=' + new Date().getFullYear());
    const filasHtml = b.nuevos.slice(0, MAX_LISTA).map(c =>
      '<tr><td style="padding:8px;border-bottom:1px solid #CBD5E1;white-space:nowrap;vertical-align:top">' + esc(c.fecha) + '</td>' +
      '<td style="padding:8px;border-bottom:1px solid #CBD5E1;vertical-align:top"><b>' + esc(b.s.tipo === 'nit' ? c.entidad : c.contratista) + '</b><br>' +
      '<span style="color:#55657a">' + esc(c.objeto.slice(0, 180)) + (c.objeto.length > 180 ? '…' : '') + '</span></td>' +
      '<td style="padding:8px;border-bottom:1px solid #CBD5E1;text-align:right;white-space:nowrap;vertical-align:top">' +
      (c.url ? '<a href="' + esc(c.url) + '" style="color:#1B52BA">' + plata(c.valor) + '</a>' : plata(c.valor)) +
      (c.valor >= 1e12 ? '<br><span style="color:#DC4A38;font-size:12px">Por verificar</span>' : '') + '</td></tr>').join('');
    const mas = b.nuevos.length > MAX_LISTA ? '<p style="color:#55657a;font-size:13px">Y ' + (b.nuevos.length - MAX_LISTA) + ' más. <a href="' + enlace + '" style="color:#1B52BA">Ver todos en el visualizador</a>.</p>' : '';
    return '<h2 style="font-size:17px;color:#0C1E3F;margin:24px 0 6px">' + esc(b.s.nombre) + '</h2>' +
      '<p style="margin:0 0 8px;color:#55657a;font-size:14px">' + b.nuevos.length + (b.nuevos.length === 1 ? ' contrato firmado' : ' contratos firmados') +
      ' recientemente (' + (b.s.tipo === 'nit' ? 'como contratista' : 'por esta entidad') + ').</p>' +
      '<table style="border-collapse:collapse;width:100%;font-size:14px">' + filasHtml + '</table>' + mas +
      '<p style="margin:8px 0 0"><a href="' + enlace + '" style="color:#1B52BA">Ver el historial completo en el visualizador</a></p>';
  }).join('');
  return '<div style="font-family:Inter,Arial,sans-serif;max-width:640px;margin:0 auto;color:#0C1E3F">' +
    '<p style="font-size:13px;letter-spacing:.08em;text-transform:uppercase;color:#DC4A38;font-weight:700;margin:0">Data Colombia · Seguimiento SECOP</p>' +
    '<h1 style="font-size:22px;margin:6px 0 4px">Contratos nuevos en lo que sigues</h1>' +
    '<p style="color:#2c3b57;font-size:15px;margin:0">Estos contratos aparecieron en SECOP desde nuestro último aviso. Los valores son los registrados en la base; los marcados «Por verificar» pueden ser errores de digitación.</p>' +
    secciones +
    '<hr style="border:0;border-top:1px solid #CBD5E1;margin:28px 0 12px">' +
    '<p style="font-size:12px;color:#55657a;line-height:1.5">Recibes este correo porque descargaste un informe en ' + SITIO + '/secop.html y autorizaste recibir avisos. ' +
    'Fuente: Agencia Nacional de Contratación Pública – Colombia Compra Eficiente, SECOP Integrado, datos abiertos en www.datos.gov.co. ' +
    '<a href="' + baja + '" style="color:#55657a">Darme de baja</a> · <a href="' + SITIO + '/privacidad.html" style="color:#55657a">Política de datos</a></p>' +
    '<p style="font-size:14px;font-weight:700;margin:8px 0 0">Datos que cuentan.</p></div>';
}

// ---------- bajas (aplicación web) ----------
function firma(correo) {
  const s = PropertiesService.getScriptProperties().getProperty('SECRETO');
  return Utilities.base64EncodeWebSafe(Utilities.computeHmacSha256Signature(String(correo).toLowerCase(), s)).slice(0, 24);
}
function doGet(e) {
  const correo = String((e.parameter || {}).baja || '').toLowerCase(), t = (e.parameter || {}).t || '';
  let msg = 'Enlace no válido.';
  if (correo && t === firma(correo)) {
    if (!filas('Bajas').some(f => String(f[1]).toLowerCase() === correo)) hoja('Bajas').appendRow([new Date(), correo]);
    msg = 'Listo: ' + correo + ' no recibirá más avisos de Data Colombia. Si fue un error, vuelve a descargar un informe y marca la casilla.';
  }
  return HtmlService.createHtmlOutput('<div style="font-family:Arial,sans-serif;max-width:520px;margin:60px auto;color:#0C1E3F"><h2>Data Colombia</h2><p>' + esc(msg) + '</p><p><a href="' + SITIO + '">' + SITIO + '</a></p></div>').setTitle('Data Colombia · avisos');
}

// ---------- hoja ----------
function hoja(nombre, columnas) {
  const libro = SpreadsheetApp.openById(HOJA_ID);
  let h = libro.getSheetByName(nombre);
  if (!h) { h = libro.insertSheet(nombre); if (columnas) { h.appendRow(columnas); h.setFrozenRows(1); } }
  return h;
}
function filas(nombre) {
  const h = hoja(nombre); const n = h.getLastRow();
  return n < 2 ? [] : h.getRange(2, 1, n - 1, h.getLastColumn()).getValues();
}
