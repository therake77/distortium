========================================================================
DISTORTIUM — PACK DE ASSETS ARTICULADOS: JEFE 3 - LA RANA DEL POZO (井底之蛙)
Proverbio: 井底之蛙 (jǐng dǐ zhī wā) — "La rana en el fondo del pozo"
========================================================================

1. partes/ (10 sprites PNG individuales con fondo transparente)
   - 01_cabeza.png               : Cráneo superior verrugoso con ojo pálido y placa articular trasera.
   - 02_mandibula.png            : Mandíbula inferior articulada con bisagra circular trasera.
   - 03_saco_vocal.png           : Saco vocal violáceo inflable para croar.
   - 04_lengua.png               : Lengua larga prensil para ataques de látigo.
   - 05_cuerpo.png               : Torso robusto (raíz del esqueleto) con rótula de cuello y cuencas de hombro/cadera.
   - 06_brazo_sup.png            : Brazo superior musculoso con rótula de codo.
   - 07_antebrazo_mano.png       : Antebrazo y mano palmeada con garras.
   - 08_muslo.png                : Muslo trasero grueso con rótula de rodilla.
   - 09_espinilla.png            : Espinilla flexionada con rótula de tobillo.
   - 10_pie.png                  : Pie palmeado largo con garras y rótula de tobillo.

2. referencia/
   - rana_ensamblado.png        : Vista previa ensamblada con fondo transparente.
   - rana_esqueleto_preview.png : Vista previa con huesos y pivotes marcados.
   - hoja_catalogo_piezas.png        : Catálogo visual de piezas y pivotes.

3. rig_rana.json
   - Jerarquía padre-hijo de 15 huesos y pivotes normalizados.
   - Poses de referencia: idle, salto_carga, salto_aire, lengua_anticipa, lengua_golpe, croar, tapar_cielo, de_espaldas.

NOTA PARA PYGAME:
- Todas las piezas miran a la derecha (+X). Para mirar a la izquierda (-X), invertir horizontalmente (flip_x) el sprite ensamblado o negar los angulos y coordenadas X locales.
