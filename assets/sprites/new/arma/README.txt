========================================================================
DISTORTIUM — PACK DE ASSETS ARTICULADOS: ARMA - DIAPASÓN DE HIERRO
========================================================================

1. partes/ (2 sprites PNG individuales con fondo transparente)
   - 01_diapason.png             : Cuerpo completo del diapasón (pomo esférico, asta helicoidal y puntas de acero) sin el brillo azulado.
   - 02_brillo_puntas.png        : Capa de brillo azulado aditivo extraída con GlowSplitter, alineada al mismo lienzo y pivote.

2. referencia/
   - diapason_ensamblado.png        : Vista previa ensamblada con fondo transparente.
   - diapason_esqueleto_preview.png : Vista previa con huesos y pivotes marcados.
   - hoja_catalogo_piezas.png        : Catálogo visual de piezas y pivotes.

3. rig_diapason.json
   - Jerarquía padre-hijo de 2 huesos y pivotes normalizados.
   - Poses de referencia: idle, ataque, parry.

NOTA PARA PYGAME:
- El diapasón apunta hacia la derecha (+X). El pivote de agarre (1482, 214 px; norm [0.38, 0.4965]) está centrado en el asta helicoidal (~38% desde la izquierda). 02_brillo_puntas.png comparte el mismo lienzo (3901x431) y pivote que 01_diapason.png para dibujarse como capa aditiva en estado afinado. Los puntos de referencia (pomo, agarre, puntas, punta_superior, punta_inferior) están en puntos_referencia para pasarse a Skeleton.punto().
