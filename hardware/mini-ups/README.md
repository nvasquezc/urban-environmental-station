# Mini UPS · revisión A

Respaldo energético para el nodo de la estación ambiental urbana. Se diseñó a partir
de las 10 interrupciones del registro entre septiembre y diciembre de 2026 (66.7 h en
total; la mayor, de 29.7 h). Requisitos, cálculos y plan de validación:
[`docs/04-respaldo-energetico.md`](../../docs/04-respaldo-energetico.md).

**Estado:** esquemático y lista de materiales. Sin PCB, sin prototipo, sin mediciones.

![Esquemático](salida/mini_ups.svg)

| Bloque | Componente principal | Función |
|---|---|---|
| Entrada | USB-C (J4), PTC 1.5 A, TVS SMAJ5.0A | 5 V del adaptador del nodo, protegido |
| Cargador | BQ24075 | Carga a 1 A y ruta de potencia: red → batería sin corte |
| Batería | 3 × 18650 en paralelo, NTC 10 k | 36 Wh; autonomía de diseño 36 h |
| Monitor | BQ27441-G1A | Estado de carga por I2C (0x55) |
| Salida | TPS63060 | 5.05 V con la entrada entre 3.0 y 5.5 V |
| Al nodo | J1 (5 V), J3 (GND, ~PG, SDA, SCL, 3V3) | Alimentación, aviso de red y bus I2C |

## Abrir en KiCad

Abrir `mini_ups.kicad_pro`. El esquemático está en formato KiCad 7; KiCad 8 y 9 lo
convierten al guardar. Correr el ERC (Inspeccionar > Comprobador de reglas eléctricas)
antes de pasar al PCB: la línea de comandos de KiCad 7 no lo ofrece, así que la
generación solo verificó la conectividad.

## Regenerar

El circuito está descrito como datos en `tools/generar_esquematico.py`: componentes,
valores, footprints, números de parte y la red de cada pin. Para cambiar un valor se
edita ahí y se regenera, de modo que esquemático, verificación y lista de materiales
salen de la misma fuente:

```bash
cd hardware/mini-ups/tools
python generar_esquematico.py                     # mini_ups.kicad_sch
kicad-cli sch export netlist -o ../salida/mini_ups.net ../mini_ups.kicad_sch
python verificar_netlist.py ../salida/mini_ups.net  # conectividad contra el diseño
python generar_bom.py                             # salida/bom.md y bom.csv
kicad-cli sch export pdf -o ../salida/mini_ups.pdf ../mini_ups.kicad_sch
```

Los símbolos se leen de la instalación de KiCad; si no están en la ruta habitual,
defina `KICAD_SYMBOL_DIR`. Si el esquemático se modifica a mano en KiCad, la
descripción en Python deja de ser la fuente y no debe regenerarse encima.

## Antes de fabricar

Revisar contra las hojas de datos los puntos de §9 del documento de diseño, medir el
consumo real del nodo y recalcular la batería. La protección contra sobredescarga
depende de que las celdas la traigan integrada (PCM).
