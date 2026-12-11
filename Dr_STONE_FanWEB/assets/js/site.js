/**
 * site.js — comportamiento común de todas las páginas (se carga con `defer`).
 *
 *  1. Selector de tema: Sistema / Claro / Oscuro (guardado en localStorage).
 *  2. Menú móvil accesible (aria-expanded, Escape, cierre al elegir enlace).
 *  3. Rotación de posters en las tarjetas de temporada (sin JS se ve el primero).
 *
 * El tema INICIAL no se aplica aquí: lo fija un script pequeño incrustado en
 * el <head> de cada página (ver plantillas/_base.html.jinja), antes del primer
 * pintado, para que nunca haya parpadeo (FOUC).
 */
(function () {
  "use strict";

  const CLAVE_TEMA = "dr-stone-theme";
  const COLOR_BARRA = { light: "#EFECE1", dark: "#111613" }; // = --background de cada modo
  const raiz = document.documentElement;
  const consultaOscuro = window.matchMedia("(prefers-color-scheme: dark)");

  /* ---------------- 1. Tema ---------------- */
  function leerModo() {
    try {
      const guardado = localStorage.getItem(CLAVE_TEMA);
      if (guardado === "light" || guardado === "dark" || guardado === "system") return guardado;
    } catch (e) { /* almacenamiento bloqueado: se usa "system" */ }
    return "system";
  }

  function guardarModo(modo) {
    try {
      if (modo === "system") localStorage.removeItem(CLAVE_TEMA);
      else localStorage.setItem(CLAVE_TEMA, modo);
    } catch (e) { /* sin persistencia, pero la sesión sigue funcionando */ }
  }

  function aplicarModo(modo) {
    const efectivo = modo === "system" ? (consultaOscuro.matches ? "dark" : "light") : modo;
    raiz.setAttribute("data-theme-mode", modo);
    raiz.setAttribute("data-theme", efectivo);
    const meta = document.querySelector('meta[name="theme-color"]');
    if (meta) meta.setAttribute("content", COLOR_BARRA[efectivo]);
    document.querySelectorAll("[data-theme-option]").forEach((boton) => {
      boton.setAttribute("aria-pressed", String(boton.dataset.themeOption === modo));
    });
  }

  function iniciarTema() {
    aplicarModo(leerModo());

    document.querySelectorAll("[data-theme-option]").forEach((boton) => {
      boton.addEventListener("click", () => {
        const modo = boton.dataset.themeOption;
        guardarModo(modo);
        aplicarModo(modo);
      });
    });

    // Si el usuario eligió "Sistema", seguimos los cambios del sistema en vivo.
    const alCambiarSistema = () => { if (leerModo() === "system") aplicarModo("system"); };
    if (consultaOscuro.addEventListener) consultaOscuro.addEventListener("change", alCambiarSistema);
    else if (consultaOscuro.addListener) consultaOscuro.addListener(alCambiarSistema);
  }

  /* ---------------- 2. Menú móvil ---------------- */
  function iniciarMenu() {
    const boton = document.getElementById("nav-toggle-movil");
    const lista = document.getElementById("nav-principal");
    if (!boton || !lista) return;

    const cerrar = () => {
      lista.classList.remove("abierto");
      boton.setAttribute("aria-expanded", "false");
      boton.setAttribute("aria-label", boton.dataset.etiquetaAbrir);
    };

    boton.addEventListener("click", () => {
      const abierto = lista.classList.toggle("abierto");
      boton.setAttribute("aria-expanded", String(abierto));
      boton.setAttribute("aria-label", abierto ? boton.dataset.etiquetaCerrar : boton.dataset.etiquetaAbrir);
    });
    lista.addEventListener("click", (e) => { if (e.target.closest("a")) cerrar(); });
    document.addEventListener("keydown", (e) => {
      if (e.key === "Escape" && lista.classList.contains("abierto")) { cerrar(); boton.focus(); }
    });
  }

  /* ---------------- 3. Carrusel de posters ---------------- */
  const INTERVALO_MS = 4000;

  function iniciarCarruseles() {
    const reducir = window.matchMedia("(prefers-reduced-motion: reduce)").matches;
    if (reducir) return; // se queda el primer poster, sin movimiento

    document.querySelectorAll(".carrusel-posters").forEach((carrusel, indice) => {
      const imagenes = carrusel.querySelectorAll("img");
      if (imagenes.length < 2) return;

      carrusel.classList.add("con-js");
      imagenes[0].classList.add("activa");
      let actual = 0;
      let temporizador = null;

      const avanzar = () => {
        imagenes[actual].classList.remove("activa");
        actual = (actual + 1) % imagenes.length;
        imagenes[actual].classList.add("activa");
      };
      const iniciar = () => { clearInterval(temporizador); temporizador = setInterval(avanzar, INTERVALO_MS); };
      const detener = () => clearInterval(temporizador);

      setTimeout(iniciar, indice * 700); // arranque escalonado
      const tarjeta = carrusel.closest("a") || carrusel;
      tarjeta.addEventListener("mouseenter", detener);
      tarjeta.addEventListener("mouseleave", iniciar);
      tarjeta.addEventListener("focusin", detener);
      tarjeta.addEventListener("focusout", iniciar);
      document.addEventListener("visibilitychange", () => (document.hidden ? detener() : iniciar()));
    });
  }

  iniciarTema();
  iniciarMenu();
  iniciarCarruseles();
})();
