/**
 * manga-capitulos.js — usado por Manga/capitulos.html (es y en).
 *
 * No hay un JSON con datos por capítulo, así que la página genera un ÍNDICE
 * de los capítulos a partir de los rangos de volúmenes y arcos.
 *
 * Controles (se recuerdan en localStorage):
 *   Agrupar por: Volumen · Arco · Sin agrupar
 *   Orden:       Ascendente · Descendente
 *
 * Para agregar otra forma de ordenar (p. ej. por fecha) basta con añadir una
 * función en GRUPOS, un botón en OPCIONES_AGRUPAR y sus textos en
 * i18n/<idioma>.json → manga.js.capitulos.
 */

let ARCOS_CAP = null;
let VOLUMENES_CAP = null;
let TOTAL_CAPITULOS = 0;

const CLAVE_ESTADO = "dr-stone-manga-capitulos";
const OPCIONES_AGRUPAR = [
  { valor: "volumen", texto: "capitulos.por_volumen" },
  { valor: "arco", texto: "capitulos.por_arco" },
  { valor: "ninguno", texto: "capitulos.sin_agrupar" },
];
const OPCIONES_ORDEN = [
  { valor: "asc", texto: "capitulos.asc" },
  { valor: "desc", texto: "capitulos.desc" },
];

let estado = { agrupar: "volumen", orden: "asc" };

function leerEstado() {
  try {
    const guardado = JSON.parse(localStorage.getItem(CLAVE_ESTADO));
    if (guardado && OPCIONES_AGRUPAR.some((o) => o.valor === guardado.agrupar) && OPCIONES_ORDEN.some((o) => o.valor === guardado.orden)) {
      estado = guardado;
    }
  } catch (e) { /* sin persistencia: se usan los valores por defecto */ }
}

function guardarEstado() {
  try { localStorage.setItem(CLAVE_ESTADO, JSON.stringify(estado)); } catch (e) { /* ignorar */ }
}

function rango(inicio, fin) {
  const lista = [];
  for (let n = inicio; n <= fin; n++) lista.push(n);
  return lista;
}

/* ---------- Cada forma de agrupar devuelve [{ num, titulo, extra, capitulos[] }] ---------- */
const GRUPOS = {
  volumen() {
    return [...VOLUMENES_CAP].sort((a, b) => a.numero - b.numero).map((vol) => ({
      num: tr("capitulos.grupo_vol", { n: vol.numero }),
      titulo: vol.titulo_ingles,
      extra: arcosQueCubreVolumen(vol, ARCOS_CAP).map((a) => a.nombre_ingles).join(", ") || "—",
      capitulos: rango(vol.capitulo_inicio, vol.capitulo_fin),
    }));
  },
  arco() {
    return [...ARCOS_CAP].sort((a, b) => a.orden - b.orden).map((arco) => {
      const vols = volumenesQueCubrenArco(arco, VOLUMENES_CAP).map((v) => v.numero).join(", ");
      return {
        num: tr("capitulos.grupo_arco", { n: arco.orden }),
        titulo: arco.nombre_ingles,
        extra: [tr("capitulos.arco_rango", { ini: arco.capitulo_inicio, fin: arco.capitulo_fin }), vols ? tr("capitulos.vols", { vols }) : ""].filter(Boolean).join(" · "),
        capitulos: rango(arco.capitulo_inicio, arco.capitulo_fin),
      };
    });
  },
  ninguno() {
    return [{ num: "", titulo: tr("capitulos.todos"), extra: `1–${TOTAL_CAPITULOS}`, capitulos: rango(1, TOTAL_CAPITULOS) }];
  },
};

function obtenerGrupos() {
  let grupos = GRUPOS[estado.agrupar]().map((g) => ({ ...g, capitulos: [...g.capitulos] }));
  if (estado.orden === "desc") {
    grupos.reverse();
    grupos.forEach((g) => g.capitulos.reverse());
  }
  return grupos;
}

/* ---------- Pintado ---------- */
function crearChipCapitulo(numero) {
  const boton = document.createElement("button");
  boton.className = "chip-capitulo";
  boton.type = "button";
  boton.textContent = numero;
  boton.setAttribute("aria-label", tr("capitulos.modal_titulo", { n: numero }));
  boton.addEventListener("click", () => abrirModalCapitulo(numero));
  return boton;
}

function abrirModalCapitulo(numero) {
  const arco = arcoDeCapitulo(numero, ARCOS_CAP);
  const volumen = volumenDeCapitulo(numero, VOLUMENES_CAP);

  document.getElementById("modal-etiqueta").textContent = tr("capitulos.modal_etiqueta");
  document.getElementById("modal-titulo").textContent = tr("capitulos.modal_titulo", { n: numero });
  document.getElementById("modal-titulos-alt").textContent = "";
  document.getElementById("modal-ficha-datos").innerHTML = `
    <div><dt>${esc(tr("capitulos.arco"))}</dt><dd>${arco ? esc(arco.nombre_ingles) : "—"}</dd></div>
    <div><dt>${esc(tr("capitulos.volumen"))}</dt><dd>${volumen ? esc(tr("capitulos.vol_texto", { n: volumen.numero, titulo: volumen.titulo_ingles })) : "—"}</dd></div>
  `;
  document.getElementById("modal-cuerpo").innerHTML = "";
  document.getElementById("modal-lista-extra").innerHTML = "";
  document.getElementById("modal-fondo").classList.add("activo");
}

function crearGrupo(grupo) {
  const contenedor = document.createElement("div");
  contenedor.className = "grupo-volumen";
  contenedor.innerHTML = `
    <div class="encabezado-grupo">
      ${grupo.num ? `<span class="num-vol">${esc(grupo.num)}</span>` : ""}
      <span class="titulo-vol">${esc(grupo.titulo)}</span>
      <span class="dato texto-tenue ml-auto">${esc(grupo.extra)}</span>
    </div>
    <div class="grilla-capitulos"></div>
  `;
  const grilla = contenedor.querySelector(".grilla-capitulos");
  grupo.capitulos.forEach((n) => grilla.appendChild(crearChipCapitulo(n)));
  return contenedor;
}

function pintarLista() {
  const contenedor = document.getElementById("lista-por-volumen");
  contenedor.innerHTML = "";
  const fragmento = document.createDocumentFragment();
  obtenerGrupos().forEach((g) => fragmento.appendChild(crearGrupo(g)));
  contenedor.appendChild(fragmento);

  document.getElementById("estado-capitulos").textContent = tr("capitulos.estado", {
    n: TOTAL_CAPITULOS,
    agrupar: tr(`capitulos.estado_${estado.agrupar}`),
    orden: tr(`capitulos.estado_${estado.orden}`),
  });
}

/* ---------- Controles ---------- */
function crearGrupoControl(etiquetaClave, opciones, propiedad) {
  const grupo = document.createElement("div");
  grupo.className = "grupo-control";
  const etiqueta = document.createElement("span");
  etiqueta.className = "etiqueta-control";
  etiqueta.textContent = tr(etiquetaClave);
  const segmentado = document.createElement("div");
  segmentado.className = "control-segmentado";
  segmentado.setAttribute("role", "group");
  segmentado.setAttribute("aria-label", tr(etiquetaClave));

  opciones.forEach((opcion) => {
    const boton = document.createElement("button");
    boton.type = "button";
    boton.textContent = tr(opcion.texto);
    boton.dataset.valor = opcion.valor;
    boton.setAttribute("aria-pressed", String(estado[propiedad] === opcion.valor));
    boton.addEventListener("click", () => {
      estado[propiedad] = opcion.valor;
      guardarEstado();
      segmentado.querySelectorAll("button").forEach((b) => b.setAttribute("aria-pressed", String(b.dataset.valor === opcion.valor)));
      pintarLista();
    });
    segmentado.appendChild(boton);
  });

  grupo.append(etiqueta, segmentado);
  return grupo;
}

function crearControles() {
  const cont = document.getElementById("controles-capitulos");
  cont.appendChild(crearGrupoControl("capitulos.agrupar", OPCIONES_AGRUPAR, "agrupar"));
  cont.appendChild(crearGrupoControl("capitulos.orden", OPCIONES_ORDEN, "orden"));
}

document.addEventListener("DOMContentLoaded", async () => {
  const data = await cargarJSON("story_arcs.json");
  if (!data) return mostrarErrorCarga("lista-por-volumen");

  ARCOS_CAP = data.arcos_argumentales;
  VOLUMENES_CAP = data.volumenes;
  TOTAL_CAPITULOS = data.info_general.capitulos_totales;

  leerEstado();
  crearControles();
  pintarLista();
  inicializarModalGenerico();
});
