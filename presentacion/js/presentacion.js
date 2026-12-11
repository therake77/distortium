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
  // Cruza las viñetas de una diapositiva y les da un acercamiento lento (Ken Burns)
  function cruzarVinetas(diapo, i) {
    diapo.querySelectorAll(".vineta").forEach((v) => {
      const esta = Number(v.dataset.paso) === i;
      gsap.killTweensOf(v);
      if (esta) {
        const x = Number(v.dataset.x || 0);
        gsap.fromTo(v, { scale: 1.0, xPercent: x }, { scale: 1.08, xPercent: x, duration: 18, ease: "none" });
        gsap.to(v, { opacity: 1, duration: 1.2, ease: "power2.inOut" });
      } else {
        gsap.to(v, { opacity: 0, duration: 1.0, ease: "power2.inOut" });
      }
    });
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

  // ---------- Definición de cada diapositiva ----------
  const DEF = [
    {
      nombre: "Portada",
      notas:
        "Presentarse en una línea. Distortium: un plataformas 2D de acción hecho para la pc5-GameJAM. El fondo es el pasillo del piso 1 armado en three.js con las capas reales del juego.",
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
      notas:
        "Contar la sinopsis completa, final incluido (tres pasos con →). 1) La noche: la rutina y la frustración. 2) La niebla, el diapasón y los tres pisos. 3) La luna, el cielo, la mañana y el diapasón sobre el escritorio.",
      entrar() {
        mostrarLienzo(false);
      },
      paso(d, i) {
        cruzarVinetas(d, i);
        d.querySelectorAll(".sinopsis").forEach((p) => {
          const esta = Number(p.dataset.paso) === i;
          if (esta) {
            gsap.fromTo(p, { opacity: 0, filter: "blur(10px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.9, ease: "expo.out", delay: 0.2 });
          } else {
            gsap.to(p, { opacity: 0, filter: "blur(6px)", duration: 0.35, ease: "power3.in" });
          }
        });
      },
    },
    {
      nombre: "La estética",
      notas:
        "Paso 1: los tres pilares del arte. Paso 2 (→): la cámara gira y el pasillo se desarma en sus capas; cada una es una máscara blanca teñida por el juego. Mencionar el parallax: en el juego cada capa se mueve a su velocidad; aquí sale de la perspectiva.",
      entrar() {
        mostrarLienzo(true);
      },
      paso(d, i) {
        const leyenda = d.querySelector("#leyenda-capas");
        if (i === 0) {
          Escena3D.frente();
          gsap.to(leyenda, { opacity: 0, x: 40, duration: 0.4, ease: "power3.in" });
          entrarBorroso(d.querySelectorAll("#pilares li"), d, { delay: 0.5, stagger: 0.18 });
        } else {
          Escena3D.desarmar();
          gsap.to(d.querySelectorAll("#pilares li"), { opacity: 0.35, duration: 0.6 });
          gsap.fromTo(leyenda, { opacity: 0, x: 40 }, { opacity: 1, x: 0, duration: 0.8, ease: "expo.out", delay: 1.2 });
          gsap.fromTo(d.querySelectorAll(".capa"), { opacity: 0, x: 20 }, { opacity: 1, x: 0, duration: 0.5, ease: "expo.out", stagger: 0.09, delay: 1.5 });
        }
      },
    },
    {
      nombre: "Tres pisos, tres proverbios",
      notas:
        "Unos 30 s por jefe (→ entre jefes). La idea clave: la mecánica de cada jefe es la enseñanza de su proverbio; el jugador la entiende jugando, sin texto. Tigre: el rumor. Cofre: lo brillante es señuelo. Rana: salir del pozo.",
      entrar() {
        mostrarLienzo(false);
      },
      paso(d, i) {
        cruzarVinetas(d, i);
        d.querySelectorAll(".jefe").forEach((a) => {
          const esta = Number(a.dataset.paso) === i;
          if (esta) {
            document.documentElement.style.setProperty("--acento", a.dataset.acento);
            gsap.fromTo(a, { opacity: 0 }, { opacity: 1, duration: 0.3, delay: 0.25 });
            gsap.fromTo(a.querySelectorAll(".letra"), { opacity: 0.0, filter: "blur(8px)", y: 0 }, { opacity: 1, filter: "blur(0px)", duration: 0.7, ease: "expo.out", stagger: 0.12, delay: 0.3 });
            gsap.fromTo(a.querySelectorAll("p, .separador"), { opacity: 0, filter: "blur(6px)" }, { opacity: 1, filter: "blur(0px)", duration: 0.5, ease: "expo.out", stagger: 0.12, delay: 0.8 });
          } else {
            gsap.to(a, { opacity: 0, duration: 0.3, ease: "power3.in" });
          }
        });
      },
      salir() {
        document.documentElement.style.setProperty("--acento", "#C8372D");
      },
    },
    {
      nombre: "El combate",
      notas:
        "El diapasón golpea, rebate y lanza una onda. Los avisos vienen de Zenless Zone Zero: destello dorado se rebate, rojo se esquiva. La resonancia: cuatro golpes encadenados suben La, Si, Do#, Mi y terminan en un acorde. Los golpes no sangran: dejan anillos del color del piso.",
      entrar(d) {
        mostrarLienzo(false);
        gsap.fromTo("#combate-diapason", { x: -500, opacity: 0, filter: "blur(10px)" }, { x: 0, opacity: 1, filter: "blur(0px)", duration: 1.1, ease: "expo.out", delay: 0.3 });
        entrarBorroso(d.querySelectorAll(".bloque"), d, { delay: 0.9, stagger: 0.15 });

        // La onda: arcos que nacen en las púas y se abren, como el trazo de onda del juego
        animes.push(
          anime({
            targets: "#ondas .arco",
            translateX: [0, 330],
            scaleY: [0.35, 1.15],
            opacity: [0.95, 0],
            strokeWidth: [6, 2],
            easing: "easeOutQuad",
            duration: 2000,
            delay: anime.stagger(450, { start: 1300 }),
            loop: true,
          })
        );
        // Los ojos: destello dorado y rojo alternados
        animes.push(
          anime
            .timeline({ loop: true, easing: "easeOutExpo" })
            .add({ targets: "#ojo-dorado", scale: [0.6, 1.5, 1], opacity: [0.3, 1, 0.55], duration: 900 })
            .add({ targets: "#ojo-rojo", scale: [0.6, 1.5, 1], opacity: [0.3, 1, 0.55], duration: 900 }, "+=500")
            .add({ duration: 600 })
        );
        // La resonancia: cada nota se enciende y el cuarto golpe suena el acorde
        const notas = d.querySelectorAll(".nota");
        const tl = anime.timeline({ loop: true, easing: "easeOutExpo" });
        tl.add({ targets: notas, color: ["#807A7B", "#FFF6D8"], translateY: [0, -14], duration: 500, delay: anime.stagger(480) })
          .add({ targets: "#icono-acorde", scale: [0.6, 1.6], opacity: [0.2, 1], duration: 700 }, "-=200")
          .add({ targets: notas, translateY: 0, color: "#E0B552", duration: 600 }, "-=500")
          .add({ targets: [notas, "#icono-acorde"], color: "#807A7B", opacity: [1, 0.45], scale: 1, duration: 900, delay: 700 });
        animes.push(tl);
      },
      salir() {
        pararAnimes();
      },
    },
    {
      nombre: "Cómo está hecho",
      notas:
        "Tres pasos (→). 1) Paso fijo: física a 120 Hz, dibujo a 60 fps; por cada cuadro corren dos pasos de física. 2) GameFlow como Mediator entre escenas, con Registry + Factory para los niveles. 3) RendererFactory con pygame u OpenGL 3.3 Core; todo es PNG en assets/ y la animación es cutout por huesos.",
      entrar(d) {
        mostrarLienzo(false);
        construirFilas(d);
        construirMediador(d);
      },
      paso(d, i) {
        pararAnimes();
        d.querySelectorAll(".tecnica").forEach((t) => {
          const esta = Number(t.dataset.paso) === i;
          gsap.to(t, { opacity: esta ? 1 : 0, duration: esta ? 0.5 : 0.25, delay: esta ? 0.25 : 0, ease: esta ? "expo.out" : "power3.in" });
        });
        const t = d.querySelector(`.tecnica[data-paso="${i}"]`);
        entrarBorroso(t.querySelectorAll("h3, p"), t, { delay: 0.3, stagger: 0.12 });
        if (i === 0) {
          // Un "cuadro" cada 2 pasos de física: lo mismo que hace Game con FIXED_DT = 1/120
          const tl = anime.timeline({ loop: true, easing: "linear" });
          tl.add({
            targets: "#fila-fisica .tic",
            backgroundColor: ["#2A2430", "#E0B552"],
            scaleY: [1, 1.5],
            duration: 120,
            delay: anime.stagger(110),
          }, 0).add({
            targets: "#fila-dibujo .tic",
            backgroundColor: ["#2A2430", "#E8E2D6"],
            scaleY: [1, 1.5],
            duration: 120,
            delay: anime.stagger(220, { start: 110 }),
          }, 0).add({
            targets: ["#fila-fisica .tic", "#fila-dibujo .tic"],
            backgroundColor: "#2A2430",
            scaleY: 1,
            duration: 500,
          });
          animes.push(tl);
        } else if (i === 1) {
          gsap.fromTo(d.querySelector(".nodo-centro"), { opacity: 0, scale: 0.85 }, { opacity: 1, scale: 1, duration: 0.6, ease: "expo.out", delay: 0.5 });
          gsap.fromTo(d.querySelectorAll(".nodo-escena"), { opacity: 0, scale: 0.85 }, { opacity: 1, scale: 1, duration: 0.5, ease: "expo.out", stagger: 0.08, delay: 0.8 });
          d.querySelectorAll("#lineas-mediador line").forEach((l, k) => {
            const largo = l.getTotalLength ? l.getTotalLength() : 400;
            gsap.fromTo(l, { strokeDasharray: largo, strokeDashoffset: largo }, { strokeDashoffset: 0, duration: 0.6, ease: "power2.out", delay: 0.8 + k * 0.08 });
          });
        } else {
          gsap.fromTo(d.querySelectorAll("#cadena .eslabon, #cadena .flecha"), { opacity: 0, x: -20 }, { opacity: 1, x: 0, duration: 0.5, ease: "expo.out", stagger: 0.12, delay: 0.6 });
        }
      },
      salir() {
        pararAnimes();
      },
    },
    {
      nombre: "Demo",
      notas: "Dejar que corra el video (45 s, con sonido): las tres peleas y la luz de la luna. Comentar poco: el combate habla solo.",
      entrar(d) {
        mostrarLienzo(false, 0.4);
        const v = d.querySelector("#demo");
        const aviso = d.querySelector("#demo-aviso");
        aviso.classList.add("hidden");
        v.currentTime = 0;
        v.muted = false;
        // Sin un gesto previo en la página (recargar o entrar por #7) el navegador bloquea el video con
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
      notas: "Paso 1: volver a la última viñeta del juego. Paso 2 (→): el cielo de estrellas, gracias y preguntas.",
      entrar() {
        mostrarLienzo(false);
      },
      paso(d, i) {
        if (i === 0) {
          mostrarLienzo(false, 0.8);
          cruzarVinetas(d, 0);
          gsap.to(d.querySelectorAll(".cierre-texto-0"), { opacity: 1, duration: 0.8, delay: 0.5 });
          gsap.set(d.querySelector(".cierre-final"), { opacity: 0 });
        } else {
          Escena3D.estrellas();
          mostrarLienzo(true, 2.0);
          gsap.to(d.querySelector(".vineta"), { opacity: 0, duration: 1.6, ease: "power2.inOut" });
          gsap.to(d.querySelectorAll(".cierre-texto-0"), { opacity: 0, duration: 0.6 });
          gsap.fromTo(d.querySelector(".cierre-final"), { opacity: 0, filter: "blur(10px)" }, { opacity: 1, filter: "blur(0px)", duration: 1.2, ease: "expo.out", delay: 1.2 });
        }
      },
    },
  ];

  // Ticks del bucle de paso fijo (24 pasos de física, 12 cuadros)
  function construirFilas(d) {
    const fisica = d.querySelector("#fila-fisica");
    const dibujo = d.querySelector("#fila-dibujo");
    if (fisica.childElementCount) return;
    const ancho = 1280;
    for (let k = 0; k < 24; k++) {
      const t = document.createElement("i");
      t.className = "tic absolute top-0 h-full";
      t.style.cssText = `left:${(k * ancho) / 24}px;width:22px;background:#2A2430;transform-origin:center bottom`;
      fisica.appendChild(t);
    }
    for (let k = 0; k < 12; k++) {
      const t = document.createElement("i");
      t.className = "tic absolute top-0 h-full";
      t.style.cssText = `left:${((k * 2 + 1) * ancho) / 24}px;width:22px;background:#2A2430;transform-origin:center bottom`;
      dibujo.appendChild(t);
    }
  }

  // Escenas alrededor de GameFlow. Las líneas van de borde a borde de cada caja (no al centro)
  function construirMediador(d) {
    const caja = d.querySelector("#mediador");
    if (caja.querySelector(".nodo-escena")) return;
    const svg = d.querySelector("#lineas-mediador");
    const centro = { x: 800, y: 200, w: 320, h: 100 };
    const nodo = { w: 240, h: 68 };
    const escenas = [
      ["Menú", 170, 40], ["Viñetas", 170, 200], ["Juego", 170, 360],
      ["Pausa", 1430, 40], ["Derrota", 1430, 200], ["Final", 1430, 360],
      ["Desafíos", 800, 360],
    ];
    // punto donde el segmento entre dos centros sale de un rectángulo centrado en (cx, cy)
    function borde(cx, cy, w, h, hacia) {
      const dx = hacia.x - cx;
      const dy = hacia.y - cy;
      const t = Math.min(dx ? w / 2 / Math.abs(dx) : Infinity, dy ? h / 2 / Math.abs(dy) : Infinity);
      return { x: cx + dx * t, y: cy + dy * t };
    }
    escenas.forEach(([nombre, x, y]) => {
      const a = borde(centro.x, centro.y, centro.w, centro.h, { x, y });
      const b = borde(x, y, nodo.w, nodo.h, centro);
      const linea = document.createElementNS("http://www.w3.org/2000/svg", "line");
      linea.setAttribute("x1", a.x);
      linea.setAttribute("y1", a.y);
      linea.setAttribute("x2", b.x);
      linea.setAttribute("y2", b.y);
      linea.setAttribute("stroke", "rgba(232,226,214,0.4)");
      linea.setAttribute("stroke-width", "2");
      svg.appendChild(linea);
      const n = document.createElement("div");
      n.className = "nodo-escena absolute grid place-items-center text-[30px]";
      n.style.cssText = `left:${x - nodo.w / 2}px;top:${y - nodo.h / 2}px;width:${nodo.w}px;height:${nodo.h}px;background:#0c0b0f;border:1px solid rgba(232,226,214,0.3)`;
      n.textContent = nombre;
      caja.appendChild(n);
    });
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
      gsap.set(d.querySelectorAll(".vineta, .sinopsis, .jefe, .tecnica, .cierre-final, .cierre-texto-0, #leyenda-capas"), { opacity: 0 });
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
    rt.classList.toggle("pasado", total > 6.5 * 60);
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
