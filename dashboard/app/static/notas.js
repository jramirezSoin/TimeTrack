// Notas: arrastre libre de post-its con pointer events (ratón y táctil).
// Delegación sobre document porque htmx reemplaza el tablero entero tras crear, borrar o cambiar color.
// La posición se guarda solo al soltar, como fracciones 0-1 del espacio disponible (ver --x/--y en app.css).
(function () {
  "use strict";
  var arr = null;   // {nota, tablero, dx, dy, mov}

  function limitar(n) { return Math.min(1, Math.max(0, n)); }

  document.addEventListener("pointerdown", function (e) {
    if (e.button !== 0 || e.target.closest("button, a, input, select")) return;
    var nota = e.target.closest(".nota");
    if (!nota) return;
    var tablero = nota.closest(".nota-tablero"), r = nota.getBoundingClientRect();
    arr = { nota: nota, tablero: tablero, dx: e.clientX - r.left, dy: e.clientY - r.top, mov: false };
    nota.setPointerCapture(e.pointerId);
    nota.classList.add("arrastrando");
    e.preventDefault();
  });

  document.addEventListener("pointermove", function (e) {
    if (!arr) return;
    var t = arr.tablero.getBoundingClientRect(), n = arr.nota.getBoundingClientRect();
    var libreX = t.width - n.width, libreY = t.height - n.height;
    var x = libreX > 0 ? limitar((e.clientX - arr.dx - t.left) / libreX) : 0;
    var y = libreY > 0 ? limitar((e.clientY - arr.dy - t.top) / libreY) : 0;
    arr.nota.style.setProperty("--x", x);
    arr.nota.style.setProperty("--y", y);
    arr.x = x; arr.y = y; arr.mov = true;
  });

  function soltar(e, cancelado) {
    if (!arr) return;
    var a = arr; arr = null;
    a.nota.classList.remove("arrastrando");
    if (!a.mov || cancelado) return;
    htmx.ajax("POST", "/notas/" + encodeURIComponent(a.nota.dataset.id) + "/mover",
      { source: a.nota, swap: "none", values: { x: a.x.toFixed(4), y: a.y.toFixed(4) } });
  }
  document.addEventListener("pointerup", function (e) { soltar(e, false); });
  document.addEventListener("pointercancel", function (e) { soltar(e, true); });

  document.addEventListener("htmx:afterSwap", function (e) {
    if (e.detail.target && e.detail.target.id === "notas-tablero" && window.anunciar) window.anunciar("Notas actualizadas.");
  });
})();
