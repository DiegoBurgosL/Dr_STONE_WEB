/**
 * manga-volumenes.js — usado por Manga/volumenes.html (es y en).
 *
 * Las portadas se configuran en Data/story_arcs.json, campo "portada" de cada
 * volumen (ruta relativa a la raíz del sitio o URL https). generar_sitio.py
 * comprueba cuáles existen y las entrega en el bloque #portadas-manga
 * ({ "1": "assets/img/manga/vol01.webp", … }); el resto muestra el número.
 */

let VOLUMENES_LISTA = null;
let ARCOS_LISTA = null;

function portadasDisponibles() {
  try {
    return JSON.parse(document.getElementById("portadas-manga").textContent);
  } catch (e) {
    return {};
  }
}

function crearSinImagen(numero) {
  const span = document.createElement("span");
  span.className = "sin-imagen";
  span.textContent = numero;
  return span;
}

function crearTarjetaVolumen(vol, portadas) {
  const base = document.body.dataset.base ?? "";
  const boton = document.createElement("button");
  boton.className = "tarjeta-volumen";
  boton.type = "button";

  const portada = document.createElement("div");
  portada.className = "portada";
  const ruta = portadas[String(vol.numero)];
  if (ruta) {
    const img = document.createElement("img");
    img.src = /^https?:\/\//.test(ruta) ? ruta : `${base}${ruta}`;
    img.alt = tr("volumenes.alt_portada", { n: vol.numero });
    img.loading = "lazy";
    img.decoding = "async";
    img.addEventListener("error", () => img.replaceWith(crearSinImagen(vol.numero)));
    portada.appendChild(img);
  } else {
    portada.appendChild(crearSinImagen(vol.numero));
  }
  boton.appendChild(portada);

  boton.insertAdjacentHTML("beforeend", `
    <span class="numero-vol">${esc(tr("volumenes.tarjeta", { n: vol.numero }))}</span>
    <p class="titulo-vol">${esc(vol.titulo_ingles)}</p>
    ${!volumenTieneRangoValido(vol) ? `<span class="badge-alerta">${esc(tr("volumenes.rango_inconsistente"))}</span>` : ""}
  `);
  boton.addEventListener("click", () => abrirModalVolumen(vol));
  return boton;
}

function abrirModalVolumen(vol) {
  document.getElementById("modal-etiqueta").textContent = tr("volumenes.modal_etiqueta", { n: vol.numero, total: VOLUMENES_LISTA.length });
  document.getElementById("modal-titulo").textContent = vol.titulo_ingles;

  const titulosAlt = [vol.titulo_japones, vol.titulo_romaji].filter(Boolean).join(" · ");
  document.getElementById("modal-titulos-alt").textContent = titulosAlt || "—";

  const arcos = arcosQueCubreVolumen(vol, ARCOS_LISTA);

  document.getElementById("modal-ficha-datos").innerHTML = `
    <div><dt>${esc(tr("volumenes.capitulos"))}</dt><dd>${vol.capitulo_inicio}–${vol.capitulo_fin} (${vol.numero_capitulos})</dd></div>
    <div><dt>${esc(tr("volumenes.publicacion"))}</dt><dd>${esc(formatearFecha(vol.fecha_publicacion_jp))}</dd></div>
    <div><dt>${esc(tr("volumenes.arcos"))}</dt><dd>${arcos.length ? esc(arcos.map((a) => a.nombre_ingles).join(", ")) : "—"}</dd></div>
  `;

  document.getElementById("modal-cuerpo").innerHTML = volumenTieneRangoValido(vol)
    ? ""
    : `<span class="badge-alerta">${esc(tr("volumenes.rango_aviso"))}</span>`;
  document.getElementById("modal-lista-extra").innerHTML = "";

  document.getElementById("modal-fondo").classList.add("activo");
}

document.addEventListener("DOMContentLoaded", async () => {
  const data = await cargarJSON("story_arcs.json");
  if (!data) return mostrarErrorCarga("grilla-volumenes");

  VOLUMENES_LISTA = data.volumenes;
  ARCOS_LISTA = data.arcos_argumentales;

  document.getElementById("subtitulo-volumenes").textContent = tr("volumenes.subtitulo", { n: VOLUMENES_LISTA.length });

  const grilla = document.getElementById("grilla-volumenes");
  grilla.innerHTML = "";
  const portadas = portadasDisponibles();
  [...VOLUMENES_LISTA].sort((a, b) => a.numero - b.numero).forEach((vol) => grilla.appendChild(crearTarjetaVolumen(vol, portadas)));

  inicializarModalGenerico();
});
