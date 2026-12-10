========================================================================
DISTORTIUM — PACK DE ASSETS ARTICULADOS: JEFE 1 (EL TIGRE DE NIEBLA)
Proverbio: 三人成虎 (sān rén chéng hǔ) — "Tres personas hacen un tigre"
========================================================================

CONTENIDO DEL ARCHIVO ZIP:

1. partes/ (15 sprites PNG individuales con fondo transparente, mirando a +X)
   - 01_cabeza.png               : Cráneo superior, orejas, ojo rojo y pelaje de humo.
   - 02_mandibula.png            : Mandíbula inferior articulada (rugido / mordida).
   - 03_cuello.png               : Segmento puente entre pecho y cabeza (bajar cabeza al rendirse).
   - 04_torso_pecho.png          : Caja torácica y hombros (permite arquear el lomo).
   - 05_torso_cadera.png         : Pelvis y cuarto trasero (raíz del esqueleto).
   - 06_torso_completo.png       : Versión alternativa en una sola pieza con alfa transparente.
   - 07_pata_delantera_sup.png   : Hombro / brazo delantero superior.
   - 08_pata_delantera_inf.png   : Antebrazo delantero.
   - 09_zarpa_delantera.png      : Zarpa delantera articulada en muñeca con garras desplegadas.
   - 10_pata_trasera_sup.png     : Muslo trasero superior.
   - 11_pata_trasera_inf.png     : Pantorrilla / corvejón trasero.
   - 12_zarpa_trasera.png        : Zarpa trasera articulada en el tobillo.
   - 13_cola_base.png            : Base gruesa de la cola (para alzarla en embestida baja).
   - 14_cola_punta.png           : Punta fina de la cola disolviéndose en niebla.
   - 15_cola_completa.png        : Versión alternativa de la cola completa con alfa transparente.

2. referencia/
   - tigre_ensamblado.png        : Tigre completo ensamblado con fondo transparente.
   - tigre_esqueleto_preview.png : Vista previa del ensamblaje con huesos y pivotes marcados.
   - hoja_catalogo_piezas.png    : Catálogo visual de las 15 piezas y sus puntos de pivote.

3. rig_tigre.json
   - Coordenadas exactas de pivote (normalizadas [0..1] y en píxeles) para cada pieza.
   - Jerarquía padre-hijo de 19 huesos (incluyendo patas lejanas con tinte de profundidad).
   - Orden de dibujado (z_order) y ángulos de referencia para:
     idle, zarpazo_anticipa, zarpazo_golpe, embestida_baja, salto_impulso,
     rugido_transicion y tendido_fase2.

NOTA PARA PYGAME:
- Todas las piezas miran hacia la derecha (+X). Para voltear hacia la izquierda (-X),
  usa pygame.transform.flip(surface, True, False) sobre el render compuesto o invierte
  el eje X de los pivotes (1.0 - pivot_x) y niega los ángulos de rotación.
