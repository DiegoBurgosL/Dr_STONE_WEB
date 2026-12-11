/**
 * manga-common.js
 * Funciones compartidas por Manga/arcos.html, Manga/capitulos.html y
 * Manga/volumenes.html. Se cargan UNA vez acá para no repetir la misma
 * lógica de cruce (arco <-> volumen <-> capítulo) en 3 archivos distintos.
 */

function volumenTieneRangoValido(vol) {
  const rangoCalculado = vol.capitulo_fin - vol.capitulo_inicio + 1;
  return rangoCalculado === vol.numero_capitulos;
}

function volumenesQueCubrenArco(arco, volumenes) {
  return volumenes.filter((vol) => {
    if (!volumenTieneRangoValido(vol)) return false;
    return vol.capitulo_inicio <= arco.capitulo_fin && vol.capitulo_fin >= arco.capitulo_inicio;
  });
}

function arcosQueCubreVolumen(vol, arcos) {
  if (!volumenTieneRangoValido(vol)) return [];
  return arcos.filter(
    (arco) => vol.capitulo_inicio <= arco.capitulo_fin && vol.capitulo_fin >= arco.capitulo_inicio
  );
}

function arcoDeCapitulo(numeroCapitulo, arcos) {
  return arcos.find((a) => numeroCapitulo >= a.capitulo_inicio && numeroCapitulo <= a.capitulo_fin);
}

function volumenDeCapitulo(numeroCapitulo, volumenes) {
  return volumenes.find((v) => numeroCapitulo >= v.capitulo_inicio && numeroCapitulo <= v.capitulo_fin);
}

function cerrarModalGenerico() {
  const modal = document.getElementById("modal-fondo");
  if (modal) modal.classList.remove("activo");
}

/**
 * Modal accesible: al abrirse mueve el foco al botón de cerrar, mantiene el
 * foco dentro (Tab / Shift+Tab) y al cerrarse devuelve el foco a quien lo abrió.
 * No hace falta tocar el código que abre el modal: se observa la clase "activo".
 */
function inicializarModalGenerico() {
  const fondo = document.getElementById("modal-fondo");
  const cerrar = document.getElementById("modal-cerrar");
  if (!fondo || !cerrar || fondo.dataset.listo) return;
  fondo.dataset.listo = "1";

  let origen = null;

  cerrar.addEventListener("click", cerrarModalGenerico);
  fondo.addEventListener("click", (e) => { if (e.target === fondo) cerrarModalGenerico(); });

  document.addEventListener("keydown", (e) => {
    if (!fondo.classList.contains("activo")) return;
    if (e.key === "Escape") { cerrarModalGenerico(); return; }
    if (e.key !== "Tab") return;

    const enfocables = fondo.querySelectorAll("button, [href], input, select, textarea, [tabindex]:not([tabindex='-1'])");
    if (!enfocables.length) return;
    const primero = enfocables[0];
    const ultimo = enfocables[enfocables.length - 1];
    if (e.shiftKey && document.activeElement === primero) { e.preventDefault(); ultimo.focus(); }
    else if (!e.shiftKey && document.activeElement === ultimo) { e.preventDefault(); primero.focus(); }
  });

  new MutationObserver(() => {
    if (fondo.classList.contains("activo")) {
      origen = document.activeElement;
      cerrar.focus();
    } else if (origen && typeof origen.focus === "function") {
      origen.focus();
      origen = null;
    }
  }).observe(fondo, { attributes: true, attributeFilter: ["class"] });
}
