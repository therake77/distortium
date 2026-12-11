========================================================================
DISTORTIUM — PACK DE ASSETS ARTICULADOS: JEFE 2 - EL COFRE (买椟还珠)
Proverbio: 买椟还珠 (mǎi dú huán zhū) — "Comprar el estuche y devolver la perla"
========================================================================

1. partes/ (17 sprites PNG individuales con fondo transparente)
   - 01_tapa_cofre.png           : Tapa superior abovedada de oro y jade con bisagra trasera.
   - 02_caja_cofre.png           : Caja inferior de oro y jade reconstruida (sin patas ni dientes superpuestos).
   - 03_corona_ornamentos_f2.png : Corona barroca de adornos para la Fase 2.
   - 04_dentadura_superior.png   : Dentadura superior articulada con colmillos dorados.
   - 05_dentadura_inferior.png   : Dentadura inferior articulada con colmillos dorados.
   - 06_perla_opaca.png          : Perla mate (#CFC8B8) placeholder procedural pendiente de arte a mano; único punto débil real.
   - 07_cojin_perla.png          : Cojín de terciopelo sobre moldura dorada donde descansa la perla.
   - 08_pata_del_muslo.png       : Muslo delantero de león con jade y rótulas esféricas.
   - 09_pata_del_espinilla.png   : Espinilla delantera articulada con adorno de jade.
   - 10_garra_delantera.png      : Zarpa delantera de 3 garras articulada en tobillo.
   - 11_pata_tras_muslo.png      : Muslo trasero de león con rótulas esféricas.
   - 12_pata_tras_espinilla.png  : Espinilla trasera dorada articulada.
   - 13_garra_trasera.png        : Zarpa trasera de 4 garras articulada en tobillo.
   - 14_gema_rubi.png            : Gema señuelo rubí engastada en oro (proyectil/distractor).
   - 15_gema_esmeralda.png       : Gema señuelo esmeralda engastada en oro (proyectil/distractor).
   - 16_gema_zafiro.png          : Gema señuelo zafiro engastada en oro (proyectil/distractor).
   - 17_destello_senuelo.png     : Destello estelar dorado para señuelos.

2. referencia/
   - cofre_ensamblado.png        : Vista previa ensamblada con fondo transparente.
   - cofre_esqueleto_preview.png : Vista previa con huesos y pivotes marcados.
   - hoja_catalogo_piezas.png        : Catálogo visual de piezas y pivotes.

3. rig_cofre.json
   - Jerarquía padre-hijo de 19 huesos y pivotes normalizados.
   - Poses de referencia: idle, boca_abierta, mordida_anticipa, mordida_golpe, lluvia_gemas, fase2_corona.

NOTA PARA PYGAME:
- La perla opaca (06_perla_opaca.png) es un placeholder procedural (#CFC8B8 mate, pendiente de arte a mano) y representa el unico punto debil real. Las gemas (14..16) y el destello (17) son senuelos distractores.
