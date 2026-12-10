========================================================================
DISTORTIUM — PACK DE ASSETS ARTICULADOS: JEFE 1B (EL SUSURRANTE)
Proverbio: 三人成虎 (sān rén chéng hǔ) — "Tres personas hacen un tigre"
========================================================================

CONTENIDO DEL ARCHIVO ZIP:

1. partes/ (15 sprites PNG individuales con fondo transparente, mirando a +X)
   - 01_cabeza_cerrada.png   : Cabeza sin rostro con boca roja cerrada (estado idle).
   - 02_cabeza_abierta.png   : Cabeza sin rostro con boca roja abierta (emitiendo susurro).
   - 03_mandibula.png        : Mandíbula inferior independiente para animar el habla/grito.
   - 04_cuello.png           : Segmento puente con topes redondeados para inclinar la cabeza.
   - 05_torso_superior.png   : Caja torácica encorvada con relieve vertebral y rótulas.
   - 06_torso_inferior.png   : Pelvis articulada (raíz del esqueleto agachado).
   - 07_brazo_sup.png        : Brazo superior (hombro a codo).
   - 08_antebrazo.png        : Antebrazo huesudo (codo a muñeca).
   - 09_mano.png             : Mano alargada articulada en muñeca.
   - 10_muslo.png            : Muslo articulado (cadera a rodilla).
   - 11_pierna_inf.png       : Pantorrilla articulada (rodilla a tobillo).
   - 12_pie.png              : Pie articulado en el tobillo para apoyarse en el asiento.
   - 13_silla_pilar.png      : Silla individual de facultad en perfil lateral (+X) para apilar.
   - 14_pilar_sillas.png     : Columna preapilada de 5 sillas como referencia/terreno.
   - 15_onda_susurro.png     : Proyectil de onda acústica rojiza, difusa y temblorosa.

2. referencia/
   - susurrante_ensamblado.png       : El Susurrante armado sobre el pilar en fondo transparente.
   - susurrante_esqueleto_preview.png: Vista previa con huesos, pivotes y onda de susurro.
   - hoja_catalogo_piezas.png        : Catálogo visual de las 15 piezas y sus puntos de pivote.

3. rig_susurrante.json
   - Coordenadas exactas de pivote (normalizadas [0..1] y en píxeles) para cada pieza.
   - Jerarquía padre-hijo de 17 huesos (incluyendo extremidades lejanas con tinte oscuro).
   - Orden de dibujado (z_order) y ángulos de referencia para:
     agachado_idle, susurro_anticipa, susurro_emision, retroceso_golpe y desvanecer_niebla.

NOTA PARA PYGAME:
- En la fase 2 del Jefe 1 aparecen 3 Susurrantes en la cima de los pilares inclinados hacia
  el tigre. Usa pygame.transform.flip(surface, True, False) o invierte el eje X de los
  pivotes (1.0 - pivot_x) y niega los ángulos para los que miren a la izquierda (-X).
