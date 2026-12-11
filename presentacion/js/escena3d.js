// Escena three.js de la presentación: el pasillo del piso 1 armado con sus capas reales
// (máscaras blancas teñidas con la paleta del piso, como hace el juego) y un cielo de estrellas
// para el cierre. Expone window.Escena3D con los movimientos de cámara que usan las diapositivas.
(function () {
  "use strict";

  const ANCHO = 1280; // resolución lógica del juego
  const ALTO = 720;
  const D = 1000; // distancia de la cámara al plano z = 0
  const FOV = (2 * Math.atan(ALTO / 2 / D) * 180) / Math.PI;

  // Paleta del piso 1 (src/distortium/levels/floor_one.py)
  const PALETA = {
    l2: 0x544e55,
    l3: 0x807a7b,
    l4: 0xafa9a4,
    negro: 0x000000,
  };

  // Cada capa: imagen, banda vertical en pantalla (y de arriba, alto), tinte, profundidad y si se repite.
  // z más negativo = más lejos. Con la cámara de frente, el conjunto se ve igual que el juego en 1280x720;
  // al girar la cámara, las capas se separan.
  const CAPAS = [
    { id: "cielo", src: "assets/capas/cielo.png", y: 0, alto: 720, z: -620, gradiente: true },
    { id: "l4", src: "assets/capas/n1_l4_horizonte.png", y: 190, alto: 260, z: -480, tinte: PALETA.l4 },
    { id: "niebla", src: "assets/capas/niebla_horizonte.png", y: 380, alto: 140, z: -420, gradiente: true },
    { id: "l3", src: "assets/capas/n1_l3_edificio.png", y: 200, alto: 320, z: -300, tinte: PALETA.l3 },
    { id: "oscuridad", src: "assets/capas/oscuridad_suelo.png", y: 316, alto: 260, z: -210, gradiente: true },
    { id: "l2", src: "assets/capas/n1_l2_pared.png", y: 348, alto: 240, z: -130, tinte: PALETA.l2 },
    { id: "suelo", src: "assets/capas/n1_suelo.png", y: 576, alto: 150, z: -40, tinte: PALETA.negro },
    { id: "l0", src: "assets/capas/n1_l0_primer_plano.png", y: 0, alto: 170, z: 60, tinte: PALETA.negro },
  ];

  const ANCHO_MUNDO = 5200; // ancho de cada tira, en px de pantalla, para que la cámara pueda pasear

  let renderer, camara, escenaPasillo, escenaEstrellas, actual;
  const grupos = {};
  const estado = { tiempo: 0, deriva: 0, estrellas: null };

  function crearPlano(capa, textura) {
    const escala = (D - capa.z) / D; // compensa la perspectiva
    const anchoPlano = ANCHO_MUNDO * escala;
    const altoPlano = capa.alto * escala;

    if (!capa.gradiente) {
      const img = textura.image;
      const anchoTile = (img.width / img.height) * capa.alto; // ancho en pantalla de una repetición
      textura.wrapS = THREE.RepeatWrapping;
      textura.repeat.set(ANCHO_MUNDO / anchoTile, 1);
    }
    textura.colorSpace = THREE.SRGBColorSpace;
    textura.anisotropy = 4;

    const material = new THREE.MeshBasicMaterial({
      map: textura,
      transparent: true,
      depthWrite: false,
      color: capa.tinte !== undefined ? capa.tinte : 0xffffff,
    });
    const malla = new THREE.Mesh(new THREE.PlaneGeometry(anchoPlano, altoPlano), material);
    const centroY = ALTO / 2 - (capa.y + capa.alto / 2);
    malla.position.set(0, centroY * escala, capa.z);
    malla.renderOrder = capa.z;
    malla.userData.capa = capa.id;
    return malla;
  }

  function crearEstrellas() {
    const escena = new THREE.Scene();
    escena.background = new THREE.Color(0x07060f);

    const cantidad = 1400;
    const pos = new Float32Array(cantidad * 3);
    const tam = new Float32Array(cantidad);
    let semilla = 7;
    const azar = () => {
      semilla = (semilla * 16807) % 2147483647;
      return (semilla - 1) / 2147483646;
    };
    for (let i = 0; i < cantidad; i++) {
      pos[i * 3] = (azar() - 0.5) * 3200;
      pos[i * 3 + 1] = (azar() - 0.5) * 1900;
      pos[i * 3 + 2] = -azar() * 1400;
      tam[i] = 1.5 + azar() * azar() * 7;
    }
    const geo = new THREE.BufferGeometry();
    geo.setAttribute("position", new THREE.BufferAttribute(pos, 3));
    geo.setAttribute("tam", new THREE.BufferAttribute(tam, 1));
    const mat = new THREE.ShaderMaterial({
      transparent: true,
      depthWrite: false,
      uniforms: { uTiempo: { value: 0 }, uColor: { value: new THREE.Color(0xfff6d8) } },
      vertexShader: `
        attribute float tam;
        uniform float uTiempo;
        varying float vBrillo;
        void main() {
          vec4 mv = modelViewMatrix * vec4(position, 1.0);
          vBrillo = 0.55 + 0.45 * sin(uTiempo * 1.7 + position.x * 0.013 + position.y * 0.021);
          gl_PointSize = tam * (900.0 / -mv.z);
          gl_Position = projectionMatrix * mv;
        }`,
      fragmentShader: `
        uniform vec3 uColor;
        varying float vBrillo;
        void main() {
          float d = length(gl_PointCoord - 0.5);
          float a = smoothstep(0.5, 0.0, d);
          gl_FragColor = vec4(uColor, a * vBrillo);
        }`,
    });
    const puntos = new THREE.Points(geo, mat);
    escena.add(puntos);
    estado.estrellas = { puntos, mat };
    return escena;
  }

  // El escenario mide siempre 1920x1080 (se escala entero con CSS), así que el lienzo también.
  function redimensionar() {
    renderer.setSize(1920, 1080, false);
    camara.aspect = 1920 / 1080;
    camara.updateProjectionMatrix();
  }

  function bucle(t) {
    estado.tiempo = t / 1000;
    if (actual === escenaEstrellas && estado.estrellas) {
      estado.estrellas.mat.uniforms.uTiempo.value = estado.tiempo;
      estado.estrellas.puntos.rotation.z = estado.tiempo * 0.008;
    }
    if (actual) renderer.render(actual, camara);
    requestAnimationFrame(bucle);
  }

  function iniciar(canvas) {
    renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: false });
    renderer.setPixelRatio(Math.min(window.devicePixelRatio, 2));
    renderer.outputColorSpace = THREE.SRGBColorSpace;
    camara = new THREE.PerspectiveCamera(FOV, ANCHO / ALTO, 1, 6000);
    camara.position.set(0, 0, D);
    camara.lookAt(0, 0, 0);

    escenaPasillo = new THREE.Scene();
    escenaPasillo.background = new THREE.Color(0x000000);
    const cargador = new THREE.TextureLoader();
    CAPAS.forEach((capa) => {
      cargador.load(capa.src, (tex) => {
        const malla = crearPlano(capa, tex);
        grupos[capa.id] = malla;
        escenaPasillo.add(malla);
      });
    });

    escenaEstrellas = crearEstrellas();
    actual = escenaPasillo;

    redimensionar();
    requestAnimationFrame(bucle);
  }

  // --- Movimientos de cámara (GSAP) ---
  const objetivo = new THREE.Vector3(0, 0, 0);
  function mirar() {
    camara.lookAt(objetivo);
  }

  function matarTweens() {
    gsap.killTweensOf(camara.position);
    gsap.killTweensOf(objetivo);
  }

  // Vista de frente con un paseo lento hacia la derecha: el parallax sale solo de la perspectiva.
  function frente(opciones = {}) {
    actual = escenaPasillo;
    matarTweens();
    const dur = opciones.inmediato ? 0 : 1.6;
    gsap.to(objetivo, { x: 0, y: 0, z: 0, duration: dur, ease: "power2.inOut", onUpdate: mirar });
    gsap.to(camara.position, {
      x: 0, y: 0, z: D, duration: dur, ease: "power2.inOut", onUpdate: mirar,
      onComplete: () => {
        gsap.to(camara.position, { x: 520, duration: 40, ease: "sine.inOut", yoyo: true, repeat: -1, onUpdate: mirar });
        gsap.to(objetivo, { x: 520, duration: 40, ease: "sine.inOut", yoyo: true, repeat: -1 });
      },
    });
  }

  // Vista "desarmada": la cámara gira y las capas se separan en profundidad.
  function desarmar() {
    actual = escenaPasillo;
    matarTweens();
    gsap.to(objetivo, { x: 60, y: -40, z: -260, duration: 2.2, ease: "power3.inOut", onUpdate: mirar });
    gsap.to(camara.position, {
      x: 1250, y: 260, z: 520, duration: 2.2, ease: "power3.inOut", onUpdate: mirar,
      onComplete: () => {
        gsap.to(camara.position, { x: 1050, y: 200, duration: 9, ease: "sine.inOut", yoyo: true, repeat: -1, onUpdate: mirar });
      },
    });
  }

  function estrellas() {
    actual = escenaEstrellas;
    matarTweens();
    camara.position.set(0, 0, D);
    objetivo.set(0, 0, 0);
    mirar();
    gsap.to(camara.position, { z: D - 260, duration: 30, ease: "none", onUpdate: mirar });
  }

  window.Escena3D = { iniciar, frente, desarmar, estrellas };
})();
