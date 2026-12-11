/**
 * manga-arcos.js — usado por Manga/arcos.html (es y en).
 * Los textos salen de tr() (i18n); los datos bilingües, de campo().
 */

let ARCOS_DATA = null;
let VOLUMENES_DATA = null;

function crearTarjetaArco(arco) {
  const div = document.createElement("div");
  div.className = "tarjeta-arco";

  const sinopsis = campo(arco, "sinopsis");
  const tiene = Boolean(sinopsis.texto && sinopsis.texto.trim());
  const capitulos = arco.capitulo_fin - arco.capitulo_inicio + 1;

  div.innerHTML = `
    <span class="numero-badge">${arco.orden}</span>
    <div class="contenido-arco">
      <div class="encabezado-arco">
        <h2>${esc(arco.nombre_ingles)}</h2>
        <span class="rango-capitulos">${esc(tr("arcos.caps", { ini: arco.capitulo_inicio, fin: arco.capitulo_fin, n: capitulos }))}</span>
      </div>
      <p class="sinopsis-corta"${tiene ? atributoLang(sinopsis) : ""}>${esc(tiene ? sinopsis.texto : tr("arcos.sin_sinopsis"))}</p>
      ${!tiene ? `<span class="badge-pendiente">${esc(tr("arcos.info_incompleta"))}</span>` : ""}
    </div>
  `;
  div.addEventListener("click", () => abrirModalArco(arco));
  return div;
}

function abrirModalArco(arco) {
  document.getElementById("modal-etiqueta").textContent = tr("arcos.modal_etiqueta", { orden: arco.orden, total: ARCOS_DATA.length });
  document.getElementById("modal-titulo").textContent = arco.nombre_ingles;

  const titulosAlt = [arco.nombre_japones, arco.nombre_romaji].filter(Boolean).join(" · ");
  document.getElementById("modal-titulos-alt").textContent = titulosAlt || tr("arcos.alt_pendiente");

  const capitulos = arco.capitulo_fin - arco.capitulo_inicio + 1;
  const volumenes = volumenesQueCubrenArco(arco, VOLUMENES_DATA);

  document.getElementById("modal-ficha-datos").innerHTML = `
    <div><dt>${esc(tr("arcos.capitulos"))}</dt><dd>${arco.capitulo_inicio}–${arco.capitulo_fin} (${capitulos})</dd></div>
    <div><dt>${esc(tr("arcos.volumenes"))}</dt><dd>${volumenes.length ? volumenes.map((v) => v.numero).join(", ") : "—"}</dd></div>
  `;

  const sinopsis = campo(arco, "sinopsis");
  const cuerpo = document.getElementById("modal-cuerpo");
  cuerpo.textContent = (sinopsis.texto && sinopsis.texto.trim()) || tr("arcos.sin_sinopsis");
  if (sinopsis.texto && sinopsis.lang !== I18N.lang) cuerpo.setAttribute("lang", sinopsis.lang);
  else cuerpo.removeAttribute("lang");

  const eventos = campo(arco, "eventos_clave");
  const lista = (eventos.texto || []).filter((e) => e && e.trim());
  document.getElementById("modal-lista-extra").innerHTML = lista.length
    ? `<p class="etiqueta-lista">${esc(tr("arcos.eventos"))}</p>
       <ul${atributoLang(eventos)}>${lista.map((e) => `<li>${esc(e)}</li>`).join("")}</ul>
       ${eventos.fallback || sinopsis.fallback ? `<span class="badge-pendiente">${esc(tr("solo_es"))}</span>` : ""}`
    : "";

  document.getElementById("modal-fondo").classList.add("activo");
}

document.addEventListener("DOMContentLoaded", async () => {
  const data = await cargarJSON("story_arcs.json");
  if (!data) return mostrarErrorCarga("lista-arcos");

  ARCOS_DATA = data.arcos_argumentales;
  VOLUMENES_DATA = data.volumenes;

  document.getElementById("subtitulo-arcos").textContent =
    tr("arcos.subtitulo", { arcos: ARCOS_DATA.length, capitulos: data.info_general.capitulos_totales });

  const lista = document.getElementById("lista-arcos");
  lista.innerHTML = "";
  [...ARCOS_DATA].sort((a, b) => a.orden - b.orden).forEach((arco) => lista.appendChild(crearTarjetaArco(arco)));

  inicializarModalGenerico();
});
