========================================================================
DISTORTIUM — PACK DE ASSETS ARTICULADOS: EL PROFESOR
========================================================================

1. partes/ (15 sprites PNG individuales con fondo transparente)
   - 01_cabeza.png               : Cabeza con gafas redondas y rótula inferior de cuello.
   - 02_torso_bata.png           : Bata de profesor con solapas, corbata y cuenco de hombro (raíz).
   - 03_faldon.png               : Faldón trasero de la bata articulado en la cintura.
   - 04_brazo_sup_cercano.png    : Brazo superior cercano (negro, hombro a codo).
   - 05_antebrazo_cercano.png    : Antebrazo cercano (negro, codo a puño).
   - 06_mano_cercana.png         : Mano cercana articulada en la muñeca.
   - 07_muslo_cercano.png        : Muslo cercano (negro, cadera a rodilla).
   - 08_pierna_cercana.png       : Pantorrilla cercana (negro, rodilla a tobillo).
   - 09_zapato_cercano.png       : Zapato cercano articulado en el tobillo.
   - 10_brazo_sup_lejano.png     : Brazo superior lejano (marrón sombreado, hombro a codo).
   - 11_antebrazo_lejano.png     : Antebrazo lejano (marrón sombreado, codo a puño).
   - 12_mano_lejana.png          : Mano lejana sombreada articulada en la muñeca.
   - 13_muslo_lejano.png         : Muslo lejano (marrón sombreado, cadera a rodilla).
   - 14_pierna_lejano.png        : Pantorrilla lejana (marrón sombreado, rodilla a tobillo).
   - 15_zapato_lejano.png        : Zapato lejano sombreado articulado en el tobillo.

2. referencia/
   - personaje_ensamblado.png        : Vista previa ensamblada con fondo transparente.
   - personaje_esqueleto_preview.png : Vista previa con huesos y pivotes marcados.
   - hoja_catalogo_piezas.png        : Catálogo visual de piezas y pivotes.

3. rig_personaje.json
   - Jerarquía padre-hijo de 15 huesos y pivotes normalizados.
   - Poses de referencia: idle, correr_a, correr_b, salto, caida, combo_1, combo_2, combo_3, combo_4, parry, carga_onda.

NOTA PARA PYGAME:
- Todas las piezas miran hacia la derecha (+X). Los huesos weapon_back y weapon_hand se añaden mediante RigOverlay.extra_bones desde el pack arma/.
