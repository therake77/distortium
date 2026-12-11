// Navegación, animaciones por diapositiva (GSAP + anime.js) y panel del presentador.
(function () {
  "use strict";

  const escenario = document.getElementById("escenario");
  const lienzo = document.getElementById("lienzo3d");
  const niebla = document.getElementById("niebla-transicion");
  const progreso = document.getElementById("progreso");
  const relleno = document.getElementById("progreso-relleno");
  const diapos = Array.from(document.querySelectorAll(".diapo"));

  // ---------- Escala del escenario de 1920x1080 a la ventana ----------
  function escalar() {
    const s = Math.min(window.innerWidth / 1920, window.innerHeight / 1080);
    escenario.style.transform = `scale(${s}) translate(-50%, -50%)`;
  }
  window.addEventListener("resize", escalar);
  escalar();

  Escena3D.iniciar(lienzo);

  // ---------- Utilidades ----------
  function partirPalabras(el) {
    if (el.dataset.partido) return;
    el.dataset.partido = "1";
    el.innerHTML = el.textContent
      .trim()
      .split(/\s+/)
      .map((p) => `<span class="palabra">${p}</span>`)
      .join(" ");
  }
  function mostrarLienzo(visible, dur = 1.0) {
    gsap.to(lienzo, { opacity: visible ? 1 : 0, duration: dur, ease: "power2.inOut" });
  }
  function pasosUI(diapo, i) {
    diapo.querySelectorAll(".pasos i").forEach((p, k) => p.classList.toggle("on", k === i));
  }
  function entrarBorroso(sel, contexto, extra = {}) {
    const els = typeof sel === "string" ? contexto.querySelectorAll(sel) : sel;
    return gsap.fromTo(
      els,
      { opacity: 0, filter: "blur(8px)" },
      { opacity: 1, filter: "blur(0px)", duration: 0.5, ease: "expo.out", stagger: 0.07, ...extra }
    );
  }

  // Animaciones de anime.js activas en la diapositiva actual (se pausan al salir)
  let animes = [];
  function pararAnimes() {
    animes.forEach((a) => a.pause());
    animes = [];
  }
  // Tweens y llamadas diferidas de GSAP que dependen de la diapositiva (se matan al salir)
  let lineas = [];
  function pararLineas() {
    lineas.forEach((t) => t.kill());
    lineas = [];
  }

  // ---------- Definición de cada diapositiva ----------
  const DEF = [
    {
      nombre: "Portada",
      notas: "Una línea: Distortium, un plataformas de acción en 2D para la GameJAM. De fondo, el primer pasillo del juego.",
      entrar(d) {
        Escena3D.frente();
        mostrarLienzo(true, 1.4);
        const sub = d.querySelector("#portada-sub");
        partirPalabras(sub);
        gsap.fromTo("#portada-logo", { opacity: 0, filter: "blur(14px)" }, { opacity: 1, filter: "blur(0px)", duration: 1.4, ease: "expo.out", delay: 0.3 });
        entrarBorroso(sub.querySelectorAll(".palabra"), d, { delay: 1.0, stagger: 0.06 });
        gsap.fromTo("#portada-pie", { opacity: 0 }, { opacity: 1, duration: 1, delay: 1.8 });
      },
    },
    {
      nombre: "La historia",
      notas: "La sinopsis completa, final incluido, de corrido. Las viñetas cambian solas: la noche, el diapasón, el escritorio.",
      entrar(d) {
        mostrarLienzo(false);
        gsap.fromTo("#sinopsis", { opacity: 0, filter: "blur(10px)" }, { opacity: 1, filter: "blur(0px)", duration: 1.0, ease: "expo.out", delay: 0.3 });
        // Las tres viñetas se suceden mientras se cuenta la historia (unos 11 s cada una)
        const vinetas = Array.from(d.querySelectorAll(".vineta"));
        const tl = gsap.timeline();
        vinetas.forEach((v, k) => {
          tl.fromTo(v, { opacity: 0, scale: 1.0 }, { opacity: 1, duration: 1.4, ease: "power2.inOut" }, k * 11);
          tl.to(v, { scale: 1.07, duration: 12.4, ease: "none" }, k * 11);
          if (k < vinetas.length - 1) tl.to(v, { opacity: 0, duration: 1.4, ease: "power2.inOut" }, (k + 1) * 11);
        });
        lineas.push(tl);
      },
      salir() {
        pararLineas();
      },
    },
    {
      nombre: "La estética",
      notas: "Familiar, pero mal. A los 2 s la cámara gira sola y el pasillo se separa en sus capas: cada una es una máscara blanca teñida con la paleta del piso.",
      entrar(d) {
        mostrarLienzo(true);
        Escena3D.frente();
        entrarBorroso(d.querySelectorAll("h2, #estetica-texto, #estetica-texto2"), d, { delay: 0.4, stagger: 0.2 });
        const leyenda = d.querySelector("#leyenda-capas");
        lineas.push(gsap.delayedCall(2.2, () => Escena3D.desarmar()));
        lineas.push(gsap.fromTo(leyenda, { opacity: 0, x: 40 }, { opacity: 1, x: 0, duration: 0.8, ease: "expo.out", delay: 3.4 }));
        lineas.push(gsap.fromTo(d.querySelectorAll(".capa"), { opacity: 0, x: 20 }, { opacity: 1, x: 0, duration: 0.5, ease: "expo.out", stagger: 0.09, delay: 3.7 }));
      },
      salir() {
        pararLineas();
      },
    },
    {
      nombre: "Tres pisos, tres proverbios",
      notas: "Unos 15 s por jefe. Tigre: la desinformación; hay que callar las voces. Cofre: las métricas; lo brillante es señuelo. Rana: la cerrazón; el pozo se abre al cielo. Cerrar con los destellos dorado y rojo.",
      entrar(d) {
        mostrarLienzo(false);
        const jefes = d.querySelectorAll(".jefe");
        jefes.forEach((a, k) => {
          const base = 0.3 + k * 0.35;
          gsap.fromTo(a.querySelector("div"), { opacity: 0, y: 20 }, { opacity: 1, y: 0, duration: 0.7, ease: "expo.out", delay: base });
          gsap.fromTo(a.querySelectorAll(".letra"), { opacity: 0, filter: "blur(8px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.6, ease: "expo.out", stagger: 0.1, delay: base + 0.3 });
          gsap.fromTo(a.querySelectorAll("p"), { opacity: 0, filter: "blur(6px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.5, ease: "expo.out", stagger: 0.12, delay: base + 0.7 });
        });
        gsap.fromTo("#jefes-avisos", { opacity: 0 }, { opacity: 1, duration: 0.8, delay: 2.2 });
      },
    },
    {
      nombre: "Cómo está hecho",
      notas: "Tres ideas, diez segundos cada una: paso fijo (física a 120 Hz, dibujo a 60 fps), GameFlow como mediador entre escenas, y dos backends (pygame u OpenGL) donde todo es un PNG y la animación rota huesos.",
      entrar(d) {
        mostrarLienzo(false);
        construirFilas(d);
        entrarBorroso(d.querySelectorAll(".tecnica"), d, { delay: 0.3, stagger: 0.25 });
        gsap.fromTo(d.querySelectorAll("#escenas span"), { opacity: 0 }, { opacity: 1, duration: 0.4, stagger: 0.06, delay: 1.0 });
        // Un cuadro cada 2 pasos de física: lo mismo que hace Game con FIXED_DT = 1/120
        const tl = anime.timeline({ loop: true, easing: "linear" });
        tl.add({ targets: "#fila-fisica .tic", backgroundColor: ["#2A2430", "#E0B552"], scaleY: [1, 1.5], duration: 120, delay: anime.stagger(140) }, 0)
          .add({ targets: "#fila-dibujo .tic", backgroundColor: ["#2A2430", "#E8E2D6"], scaleY: [1, 1.5], duration: 120, delay: anime.stagger(280, { start: 140 }) }, 0)
          .add({ targets: ["#fila-fisica .tic", "#fila-dibujo .tic"], backgroundColor: "#2A2430", scaleY: 1, duration: 500 });
        animes.push(tl);
      },
      salir() {
        pararAnimes();
      },
    },
    {
      nombre: "Demo",
      notas: "\"Les dejamos las tres peleas.\" Dejar correr el video (45 s) sin hablar.",
      entrar(d) {
        mostrarLienzo(false, 0.4);
        const v = d.querySelector("#demo");
        const aviso = d.querySelector("#demo-aviso");
        aviso.classList.add("hidden");
        v.currentTime = 0;
        v.muted = false;
        // Sin un gesto previo en la página (recargar o entrar por el enlace) el navegador bloquea el video con
        // sonido: se reproduce en silencio y se ofrece activar el sonido con un clic.
        v.play().catch(() => {
          v.muted = true;
          aviso.classList.remove("hidden");
          v.play().catch(() => {});
        });
      },
      salir(d) {
        d.querySelector("#demo").pause();
      },
    },
    {
      nombre: "Cierre",
      notas: "Gracias y preguntas.",
      entrar(d) {
        Escena3D.estrellas();
        mostrarLienzo(true, 2.0);
        gsap.fromTo(d.querySelector(".cierre-final"), { opacity: 0, filter: "blur(10px)" }, { opacity: 1, filter: "blur(0px)", duration: 1.2, ease: "expo.out", delay: 0.8 });
      },
    },
  ];

  // Ticks del paso fijo (16 pasos de física, 8 cuadros)
  function construirFilas(d) {
    const fisica = d.querySelector("#fila-fisica");
    const dibujo = d.querySelector("#fila-dibujo");
    if (fisica.childElementCount) return;
    const paso = 22;
    for (let k = 0; k < 16; k++) {
      const t = document.createElement("i");
      t.className = "tic absolute top-0 h-full";
      t.style.cssText = `left:${k * paso}px;width:12px;background:#2A2430;transform-origin:center bottom`;
      fisica.appendChild(t);
    }
    for (let k = 0; k < 8; k++) {
      const t = document.createElement("i");
      t.className = "tic absolute top-0 h-full";
      t.style.cssText = `left:${(k * 2 + 1) * paso}px;width:12px;background:#2A2430;transform-origin:center bottom`;
      dibujo.appendChild(t);
    }
  }

  // Si el video no carga (archivo ausente, códec no soportado, abierto desde un lugar sin acceso a media/),
  // se dice en pantalla en vez de dejar la diapositiva en negro.
  (function avisarErrorVideo() {
    const v = document.getElementById("demo");
    const aviso = document.getElementById("demo-aviso");
    const mostrar = (motivo) => {
      aviso.textContent = `No se pudo reproducir el video (${motivo}). Revisa que exista presentacion/media/.`;
      aviso.classList.remove("hidden");
    };
    const ultima = v.querySelector("source:last-of-type");
    if (ultima) ultima.addEventListener("error", () => mostrar("no se encontró o el navegador no lo soporta"));
    v.addEventListener("error", () => mostrar(`código ${v.error ? v.error.code : "?"}`));
  })();

  // ---------- Navegación ----------
  let actual = -1;
  let paso = 0;
  let ocupado = false;

  function pasosDe(i) {
    return Number(diapos[i].dataset.pasos || 1);
  }

  function actualizarProgreso() {
    const d = diapos[actual];
    progreso.classList.toggle("oculto", d.hasAttribute("data-sin-progreso"));
    gsap.to(relleno, { scaleX: (actual + 1) / diapos.length, duration: 0.6, ease: "power2.out" });
  }

  function aplicarPaso() {
    const def = DEF[actual];
    pasosUI(diapos[actual], paso);
    if (def.paso) def.paso(diapos[actual], paso);
    actualizarPanel();
  }

  function irA(i, pasoInicial = 0, conNiebla = true) {
    if (i < 0 || i >= diapos.length || ocupado) return;
    const anterior = actual;
    const cambiar = () => {
      if (anterior >= 0) {
        const dPrev = diapos[anterior];
        if (DEF[anterior].salir) DEF[anterior].salir(dPrev);
        gsap.set(dPrev, { opacity: 0 });
        dPrev.classList.remove("activa");
      }
      actual = i;
      paso = pasoInicial;
      const d = diapos[i];
      d.classList.add("activa");
      gsap.set(d, { opacity: 1 });
      // estado inicial: todo lo que tiene paso arranca oculto
      gsap.set(d.querySelectorAll(".vineta, .cierre-final, #leyenda-capas"), { opacity: 0 });
      inicioDiapo = performance.now();
      if (DEF[i].entrar) DEF[i].entrar(d);
      aplicarPaso();
      actualizarProgreso();
      history.replaceState(null, "", `#${i + 1}`);
    };
    if (!conNiebla || anterior < 0) {
      cambiar();
      return;
    }
    // La niebla cruza y el cambio ocurre detrás de ella
    ocupado = true;
    gsap.fromTo(niebla, { xPercent: -70, opacity: 1 }, {
      xPercent: 70, duration: 1.1, ease: "power2.inOut",
      onComplete: () => { gsap.set(niebla, { opacity: 0 }); ocupado = false; },
    });
    gsap.delayedCall(0.5, cambiar);
  }

  function siguiente() {
    iniciarReloj();
    if (paso < pasosDe(actual) - 1) {
      paso++;
      aplicarPaso();
    } else {
      irA(actual + 1);
    }
  }
  function anterior() {
    if (paso > 0) {
      paso--;
      aplicarPaso();
    } else if (actual > 0) {
      irA(actual - 1, pasosDe(actual - 1) - 1);
    }
  }

  document.addEventListener("keydown", (e) => {
    const k = e.key;
    if (["ArrowRight", "PageDown", " ", "Enter"].includes(k)) { e.preventDefault(); siguiente(); }
    else if (["ArrowLeft", "PageUp", "Backspace"].includes(k)) { e.preventDefault(); anterior(); }
    else if (k === "Home") irA(0);
    else if (k === "End") irA(diapos.length - 1);
    else if (k === "p" || k === "P") document.getElementById("presentador").classList.toggle("visible");
    else if (k === "r" || k === "R") { inicioTotal = null; iniciarReloj(); }
    else if (k === "f" || k === "F") {
      if (document.fullscreenElement) document.exitFullscreen();
      else document.documentElement.requestFullscreen().catch(() => {});
    }
  });
  escenario.addEventListener("click", (e) => {
    if (e.target.closest("#demo, #demo-aviso")) {
      const v = document.getElementById("demo");
      v.muted = false;
      v.play().catch(() => {});
      document.getElementById("demo-aviso").classList.add("hidden");
      return;
    }
    siguiente();
  });

  // ---------- Panel del presentador ----------
  let inicioTotal = null;
  let inicioDiapo = performance.now();
  function iniciarReloj() {
    if (inicioTotal === null) inicioTotal = performance.now();
  }
  const fmt = (s) => `${Math.floor(s / 60)}:${String(Math.floor(s % 60)).padStart(2, "0")}`;
  function actualizarPanel() {
    document.getElementById("nombre-diapo").textContent = `${actual + 1}/${diapos.length} · ${DEF[actual].nombre}`;
    document.getElementById("notas-diapo").textContent = DEF[actual].notas;
  }
  function tic() {
    const total = inicioTotal === null ? 0 : (performance.now() - inicioTotal) / 1000;
    const enDiapo = (performance.now() - inicioDiapo) / 1000;
    const limite = Number(diapos[Math.max(actual, 0)].dataset.tiempo || 60);
    const rt = document.getElementById("reloj-total");
    rt.textContent = fmt(total);
    rt.classList.toggle("pasado", total > 3.5 * 60);
    const rd = document.getElementById("reloj-diapo");
    rd.textContent = `${fmt(enDiapo)} / ${fmt(limite)}`;
    rd.classList.toggle("pasado", enDiapo > limite);
    requestAnimationFrame(tic);
  }
  requestAnimationFrame(tic);

  // ---------- Arranque ----------
  const desdeHash = parseInt(location.hash.slice(1), 10);
  irA(Number.isFinite(desdeHash) ? Math.min(Math.max(desdeHash - 1, 0), diapos.length - 1) : 0, 0, false);
})();
