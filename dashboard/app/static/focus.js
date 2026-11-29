// Focus Timer (Pomodoro). Todo corre en el navegador; no hay estado en el servidor.
// El fin de cada bloque se guarda como hora absoluta, así que no se desfasa si la pestaña queda en segundo plano.
(function () {
  "use strict";
  var raiz = document.getElementById("focus");
  if (!raiz) return;

  var $ = function (id) { return document.getElementById(id); };
  var elTiempo = $("focus-tiempo"), elFase = $("focus-fase"), elSug = $("focus-sugerencia");
  var btnIniciar = $("focus-iniciar"), btnSaltar = $("focus-saltar"), btnReiniciar = $("focus-reiniciar");
  var puntos = $("focus-ciclos").children;
  var campos = { foco: $("focus-min-foco"), corta: $("focus-min-corta"), larga: $("focus-min-larga") };
  var TITULO = document.title;
  var CLAVE = "focus.minutos";
  var NOMBRES = { foco: "Foco", corta: "Pausa corta", larga: "Pausa larga" };
  var SUGERENCIAS = [
    "Levántate y estira la espalda y los hombros.",
    "Bebe un vaso de agua.",
    "Mira algo lejano durante 20 segundos.",
    "Respira hondo: inhala 4 s, exhala 6 s.",
    "Camina un poco, lejos de la pantalla.",
    "Cierra los ojos y relaja la mandíbula."
  ];

  var estado = { fase: "foco", hechos: 0, corriendo: false, fin: 0, resta: 0, timer: null, sug: 0 };
  var audio = null;

  function leerMinutos() {
    try {
      var g = JSON.parse(localStorage.getItem(CLAVE) || "{}");
      Object.keys(campos).forEach(function (k) {
        var n = parseInt(g[k], 10);
        if (n > 0) campos[k].value = n;
      });
    } catch (e) { /* valores por defecto */ }
  }

  function minutos(fase) {
    var c = campos[fase], n = parseInt(c.value, 10), max = parseInt(c.max, 10);
    if (!(n > 0)) n = parseInt(c.defaultValue, 10);
    return Math.min(n, max);
  }

  function guardarMinutos() {
    var g = {};
    Object.keys(campos).forEach(function (k) { g[k] = minutos(k); });
    try { localStorage.setItem(CLAVE, JSON.stringify(g)); } catch (e) { /* sin almacenamiento */ }
    if (!estado.corriendo) { estado.resta = minutos(estado.fase) * 60000; pintar(); }
  }

  function formato(ms) {
    var s = Math.max(0, Math.ceil(ms / 1000));
    var m = Math.floor(s / 60), r = s % 60;
    return (m < 10 ? "0" : "") + m + ":" + (r < 10 ? "0" : "") + r;
  }

  function restante() { return estado.corriendo ? estado.fin - Date.now() : estado.resta; }

  function pintar() {
    var t = formato(restante());
    elTiempo.textContent = t;
    elFase.textContent = NOMBRES[estado.fase];
    raiz.setAttribute("data-fase", estado.fase);
    document.title = (estado.corriendo ? t + " · " + NOMBRES[estado.fase] + " · " : "") + TITULO;
    var llenos = estado.fase === "larga" ? 4 : estado.hechos % 4;
    for (var i = 0; i < puntos.length; i++) puntos[i].className = i < llenos ? "hecho" : "";
    var span = btnIniciar.querySelector("span"), ico = btnIniciar.querySelector("i");
    span.textContent = estado.corriendo ? "Pausar" : (estado.resta < minutos(estado.fase) * 60000 ? "Continuar" : "Iniciar");
    ico.className = "bi " + (estado.corriendo ? "bi-pause-fill" : "bi-play-fill");
  }

  function tono() {
    if (!audio) return;
    [660, 880].forEach(function (f, i) {
      var o = audio.createOscillator(), g = audio.createGain(), t0 = audio.currentTime + i * 0.28;
      o.type = "sine"; o.frequency.value = f;
      g.gain.setValueAtTime(0.0001, t0);
      g.gain.exponentialRampToValueAtTime(0.15, t0 + 0.04);
      g.gain.exponentialRampToValueAtTime(0.0001, t0 + 0.5);
      o.connect(g); g.connect(audio.destination);
      o.start(t0); o.stop(t0 + 0.55);
    });
  }

  function anunciar(texto) { if (window.anunciar) window.anunciar(texto); }

  function cambiarFase(siguiente, iniciar) {
    estado.fase = siguiente;
    estado.resta = minutos(siguiente) * 60000;
    if (siguiente === "foco") {
      elSug.textContent = "Concéntrate en una sola cosa.";
    } else {
      elSug.textContent = SUGERENCIAS[estado.sug++ % SUGERENCIAS.length];
    }
    if (iniciar) { empezar(); } else { detener(); pintar(); }
  }

  function siguienteFase(completo) {
    if (estado.fase === "foco") {
      if (completo) estado.hechos++;
      return estado.hechos > 0 && estado.hechos % 4 === 0 ? "larga" : "corta";
    }
    return "foco";
  }

  function terminar() {
    tono();
    var sig = siguienteFase(true);
    anunciar("Terminó " + NOMBRES[estado.fase].toLowerCase() + ". Sigue: " + NOMBRES[sig].toLowerCase() + ".");
    cambiarFase(sig, true);
  }

  function tic() {
    if (estado.fin - Date.now() <= 0) { terminar(); } else { pintar(); }
  }

  function empezar() {
    estado.corriendo = true;
    estado.fin = Date.now() + estado.resta;
    clearInterval(estado.timer);
    estado.timer = setInterval(tic, 250);
    pintar();
  }

  function detener() {
    if (estado.corriendo) estado.resta = Math.max(0, estado.fin - Date.now());
    estado.corriendo = false;
    clearInterval(estado.timer);
  }

  btnIniciar.addEventListener("click", function () {
    if (!audio) {   // el audio exige un gesto del usuario
      var AC = window.AudioContext || window.webkitAudioContext;
      if (AC) audio = new AC();
    }
    if (audio && audio.state === "suspended") audio.resume();
    if (estado.corriendo) { detener(); pintar(); } else { empezar(); }
  });

  btnSaltar.addEventListener("click", function () {
    var sig = siguienteFase(false);
    var seguir = estado.corriendo;
    detener();
    cambiarFase(sig, seguir);
  });

  btnReiniciar.addEventListener("click", function () {
    detener();
    estado.hechos = 0;
    elSug.textContent = "Elige una tarea y concéntrate solo en ella.";
    cambiarFase("foco", false);
  });

  Object.keys(campos).forEach(function (k) { campos[k].addEventListener("change", guardarMinutos); });

  leerMinutos();
  estado.resta = minutos("foco") * 60000;
  pintar();
})();
