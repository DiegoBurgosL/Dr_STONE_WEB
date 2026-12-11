/**
 * data-loader.js — utilidades comunes de las páginas del manga (es / en).
 *
 *  - cargarJSON(): pide un archivo de Data/ usando la ruta base de la página.
 *  - tr(): busca un texto traducido. Los textos NO están escritos en el JS:
 *    generar_sitio.py los copia desde i18n/<idioma>.json (sección manga.js) a
 *    un bloque <script type="application/json" id="i18n-manga"> de la página.
 *  - campo(): elige el campo del idioma actual (p. ej. sinopsis_en) y, si no
 *    existe, usa el español y lo indica para marcarlo con lang="es".
 *  - formatearFecha(): fecha larga según el idioma de la página.
 */

const I18N = (() => {
  try {
    return JSON.parse(document.getElementById("i18n-manga").textContent);
  } catch (e) {
    return { lang: document.documentElement.lang || "es", meses: [], formato_fecha: "{dia}/{mes}/{anio}", fecha_pendiente: "—", textos: {} };
  }
})();

/** tr("arcos.caps", {ini: 1, fin: 4, n: 4}) -> "Caps. 1–4 (4)" */
function tr(clave, variables = {}) {
  const valor = clave.split(".").reduce((obj, k) => (obj ? obj[k] : undefined), I18N.textos);
  if (typeof valor !== "string") return clave;
  return valor.replace(/\{(\w+)\}/g, (m, k) => (variables[k] !== undefined ? variables[k] : m));
}

/** Escapa texto que viene de los JSON antes de insertarlo como HTML. */
function esc(valor) {
  return String(valor ?? "").replace(/[&<>"']/g, (c) => ({ "&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;" }[c]));
}

/**
 * campo(arco, "sinopsis") -> { texto, lang, fallback }
 * En inglés busca arco.sinopsis_en; si no está, devuelve el español con
 * fallback = true (para mostrar lang="es" y el aviso «solo en español»).
 */
function campo(objeto, base) {
  const esEn = I18N.lang === "en";
  const traducido = esEn ? objeto[`${base}_en`] : null;
  const vacio = (v) => v == null || (Array.isArray(v) ? v.filter(Boolean).length === 0 : String(v).trim() === "");
  if (esEn && !vacio(traducido)) return { texto: traducido, lang: "en", fallback: false };
  const original = objeto[base];
  return { texto: original, lang: "es", fallback: esEn && !vacio(original) };
}

/** ' lang="es"' si el texto no está en el idioma de la página; si no, cadena vacía. */
function atributoLang(c) {
  return c.lang !== I18N.lang ? ` lang="${c.lang}"` : "";
}

async function cargarJSON(nombreArchivo) {
  const base = document.body.dataset.base ?? "";
  try {
    const respuesta = await fetch(`${base}Data/${nombreArchivo}`);
    if (!respuesta.ok) throw new Error(`HTTP ${respuesta.status}`);
    return await respuesta.json();
  } catch (error) {
    console.error(`No se pudo cargar Data/${nombreArchivo}:`, error);
    return null;
  }
}

/** "2019-07-05" -> "5 de julio de 2019" (es) · "July 5, 2019" (en) */
function formatearFecha(fechaISO) {
  if (!fechaISO) return I18N.fecha_pendiente;
  const [anio, mes, dia] = fechaISO.split("-").map(Number);
  if (!anio || !mes || !dia || !I18N.meses.length) return fechaISO;
  return I18N.formato_fecha.replace("{dia}", dia).replace("{mes}", I18N.meses[mes - 1]).replace("{anio}", anio);
}

function mostrarErrorCarga(idContenedor) {
  const el = document.getElementById(idContenedor);
  if (el) el.innerHTML = `<p class="estado-error">${esc(tr("error_carga"))}</p>`;
}
