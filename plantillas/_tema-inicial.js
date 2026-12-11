(function () {
  var r = document.documentElement, modo = "system";
  try {
    var s = localStorage.getItem("dr-stone-theme");
    if (!s) {
      var viejo = localStorage.getItem("dr-stone-tema");
      s = viejo === "claro" ? "light" : viejo === "oscuro" ? "dark" : null;
    }
    if (s === "light" || s === "dark" || s === "system") modo = s;
  } catch (e) {}
  var oscuro = modo === "dark" || (modo === "system" && window.matchMedia("(prefers-color-scheme: dark)").matches);
  r.setAttribute("data-theme-mode", modo);
  r.setAttribute("data-theme", oscuro ? "dark" : "light");
  var m = document.querySelector('meta[name="theme-color"]');
  if (m) m.setAttribute("content", oscuro ? "#111613" : "#EFECE1");
})();
