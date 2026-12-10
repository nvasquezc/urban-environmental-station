# Respaldo energético: mini UPS

**Versión del documento:** 1.0 · **Hardware:** `hardware/mini-ups/` revisión A
**Estado:** esquemático y lista de materiales. Sin PCB, sin prototipo, sin mediciones.

---

## 1. Por qué

El nodo no tiene respaldo: si se corta la red eléctrica, deja de medir. La cola
persistente (`/cola.jsonl`) protege los registros ante la pérdida de **red de datos**,
no de **energía**: sin alimentación, los intervalos no existen.

Entre el 15 de septiembre y el 9 de diciembre de 2026 (85.1 días) el registro tuvo
**10 interrupciones que suman 66.7 h**. Las cifras provienen de
`uestation.qc.clasificar_interrupciones`, calculadas sobre los registros crudos:

| Inicio (hora local) | Duración | Arranques al reanudar |
|---|---|---|
| 2026-10-04 01:35 | 13.7 h | 2 |
| 2026-10-04 15:20 | 14.5 h | 2 |
| 2026-10-06 08:30 | 1.2 h | 2 |
| 2026-10-06 19:00 | 10 min | 2 |
| 2026-10-15 23:15 | **29.7 h** | 1 |
| 2026-10-22 06:40 | 15 min | 1 |
| 2026-11-27 14:45 | 10 min | 1 |
| 2026-12-02 22:00 | 2.9 h | 1 |
| 2026-12-03 20:30 | 3.8 h | 2 |
| 2026-12-05 03:55 | 20 min | 1 |

En las 10 interrupciones, la serie se reanuda con un arranque nuevo cuya causa es
`External System`. En esta placa, esa causa la produce el pin de habilitación al
volver la alimentación. **La atribución a cortes de energía es una inferencia:** el
nodo no mide su alimentación. Solo los cortes del 4 y 5 de octubre están confirmados
en la bitácora. Los reinicios del firmware (un watchdog el 25 de octubre y dos
excepciones el 8 y 9 de diciembre) costaron como mucho un intervalo cada uno: no son
la causa de la pérdida de datos.

![Interrupciones del registro](figuras/08-interrupciones.png)

Si todas las interrupciones se hubieran cubierto, la completitud habría pasado de
96.5 % a la que permite el control de calidad (99.8 % de registros válidos).

## 2. Requisitos

| # | Requisito | Origen |
|---|---|---|
| R1 | Autonomía de **36 h** | Mayor interrupción observada (29.7 h) con margen de 1.2 |
| R2 | Paso de red a batería **sin reinicio** del nodo | Un reinicio pierde el intervalo en curso y el reloj sincronizado |
| R3 | Salida de **5 V** para el pin 5V del D1 mini, sin modificar el nodo | Instalación en el prototipo en campo |
| R4 | Señal digital de **red presente / ausente** hacia el firmware | Convertir la inferencia de §1 en una medición |
| R5 | **Estado de carga** de la batería legible por el nodo | Registrar la autonomía real en cada intervalo |
| R6 | Carga desde **USB-C 5 V**, el mismo adaptador del nodo | Sin fuentes adicionales |
| R7 | Carga solo entre 0 y 50 °C; protección contra sobredescarga | Seguridad de Li-ion en exterior |
| R8 | **Modo transporte**: batería aislada sin retirar celdas | Montaje y traslado |

## 3. Presupuesto de energía (estimado, por medir)

Los consumos son valores típicos de hoja de datos, **no mediciones**. Lo primero que
hay que hacer con el prototipo es medirlos (§8).

| Carga | Corriente típica a 5 V | Modo batería |
|---|---|---|
| ESP8266 con Wi-Fi asociado, sin sueño | 80 mA (picos de 300–400 mA al transmitir) | activo |
| Módulo GPS NEO-6M | 45 mA | apagado por comando UBX |
| Pantalla SSD1306 | 15 mA | apagada por comando |
| Micrófono DFR0034 | 5 mA | activo |
| AHT20 + BMP280 | < 1 mA | activo |
| Regulador y conversor USB-serie del D1 mini | 10 mA | activo |
| **Total** | **155 mA ≈ 0.78 W** | **96 mA ≈ 0.48 W** |

Si el router también pierde energía, el Wi-Fi no está disponible. El firmware puede
dejar el radio en reposo y reintentar cada pocos minutos, con lo que el consumo baja
a unos 36 mA (0.18 W). Los registros se acumulan en la cola: 36 h son 432 registros,
unos 400 kB, dentro de la partición LittleFS de 2 MB.

GPS y pantalla se apagan por comando: `0xAE` para la SSD1306 y `UBX-RXM-PMREQ` para el
NEO-6M. No hace falta conmutarlos por hardware.

## 4. Dimensionamiento de la batería

Energía necesaria:

E = P · t / (η · f)

- η = 0.90: eficiencia del convertidor TPS63060 a 100–150 mA (curva de la hoja de
  datos; verificar en banco).
- f = 0.85 × 0.80 = 0.68: profundidad de descarga útil hasta 3.0 V, por
  envejecimiento y temperatura.
- Celda 18650 de 3350 mAh × 3.6 V = 12.1 Wh.

| Configuración | Energía | Todo encendido (0.78 W) | Sin GPS ni pantalla (0.48 W) | Sin Wi-Fi (0.18 W) |
|---|---|---|---|---|
| 2 celdas (1S2P) | 24.1 Wh | 19 h | 31 h | 82 h |
| **3 celdas (1S3P)** | **36.2 Wh** | 29 h | **46 h** | 123 h |

**Decisión: 1S3P**, con el firmware apagando GPS y pantalla en modo batería. Es la
única configuración de la tabla que cumple R1 con Wi-Fi activo, con 28 % de margen
sobre el consumo estimado. Con dos celdas se cubriría la mayor interrupción observada
(29.7 h), pero sin margen. Celdas en paralelo y no en serie: el sistema completo es de
una celda, sin balanceo.

## 5. Topología

```
 USB-C 5 V ──F1──┬── D1 (TVS) ──────────────────────┐
 (J4, CC 5.1k)   │                                  │
                 ▼                                  │
        ┌──────────────────┐ OUT (VSYS 3.0–5.5 V) ┌─────────────────┐  5.05 V   ┌────────┐
        │ BQ24075          │─────────────────────▶│ TPS63060        │──────────▶│ J1 → 5V│
        │ cargador +       │                      │ reductor-       │           │ D1 mini│
        │ ruta de potencia │◀──── BAT ──┐         │ elevador        │           └────────┘
        └──────────────────┘            │         └─────────────────┘
          │ ~PGOOD   │ TS               │
          │          └── NTC 10k        ├── BT1 ║ BT2 ║ BT3  (18650, 1S3P, con PCM)
          ▼                             │
   J3 ~PG → GPIO13 del nodo         BAT_N ── R8 10 mΩ ── GND
                                        └── BQ27441 (SRN/SRP) ── I2C → J3 SDA/SCL
```

**Ruta de potencia (BQ24075).** Con la red presente, el sistema se alimenta desde la
entrada y la batería se carga en paralelo. Si la red falta, un transistor interno
conecta la batería a la salida sin interrupción. Así se cumple R2 sin diodos ni
conmutadores externos. Se descartó un módulo de power bank tipo IP5306: muchos cortan
la salida unos milisegundos al conmutar y se apagan solos con cargas bajas. Un corte
de milisegundos basta para reiniciar el ESP8266.

**Reductor-elevador (TPS63060).** La salida del cargador varía de 3.0 V (batería
descargada) a unos 5 V (red presente). Un elevador simple no regula cuando la entrada
iguala o supera la salida. El TPS63060 entrega 5.05 V en todo ese rango.

**Monitor de batería (BQ27441-G1A).** Mide la corriente con R8 y estima el estado de
carga. Usa el bus I2C que ya existe en el nodo (dirección 0x55), sin conflicto con
AHT20 (0x38), BMP280 (0x76) ni SSD1306 (0x3C). El ESP8266 tiene un solo ADC y ya lo
ocupa el micrófono, así que medir la batería por I2C es la única opción sin perder un
canal.

**Señal de red (R4).** `~PGOOD` del BQ24075 es de drenador abierto y queda en bajo
cuando hay alimentación externa. Va por R7 (1 kΩ) al pin 2 de J3, hacia GPIO13 (D7)
del D1 mini con `INPUT_PULLUP`. Al ser drenador abierto es compatible con 3.3 V.

## 6. Cálculo de componentes

| Elemento | Valor | Cálculo |
|---|---|---|
| R5 (ISET) | 887 Ω | I_carga = K_ISET / R_ISET = 890 AΩ / 887 Ω ≈ 1.0 A (0.1 C para 3 celdas) |
| R4 (ILIM) | 1.05 kΩ | I_entrada = K_ILIM / R_ILIM ≈ 1550 AΩ / 1050 Ω ≈ 1.48 A (EN2 = 1, EN1 = 0) |
| R12 / R13 | 909 kΩ / 100 kΩ | V_OUT = 0.5 V × (1 + 909/100) = 5.05 V |
| L1 | 1.5 µH, I_sat ≥ 3 A | Rango recomendado por la hoja de datos del TPS63060 |
| R1, R2 | 5.1 kΩ | Resistencias Rd en CC1/CC2: la fuente USB-C entrega 5 V |
| R8 | 10 mΩ, 0805 | Valor de referencia del BQ27441. P = 1.5² × 0.01 = 23 mW |
| TH1 | 10 kΩ, β 3435 | Ventana TS del BQ24075: carga entre 0 y 50 °C |
| R3, R6 | 2.2 kΩ, 1.5 kΩ | LED de entrada ≈ 1.4 mA; LED de carga ≈ 1.5 mA |
| TMR | a GND | Desactiva el temporizador de seguridad. Con 10 Ah a 1 A la carga dura unas 10 h y el temporizador la interrumpiría. La terminación por corriente y el termistor siguen activos |
| SW1 | SYSOFF | Posición 1 (GND): operación. Posición 3 (VBAT): modo transporte |

## 7. Cambios de firmware asociados

Sin cambio incompatible de esquema: son campos nuevos, y `ESQUEMA_DATOS` sigue en 1
(ver `03-esquema-de-datos.md`).

1. `diag.alim`: `"red"` o `"bateria"`, leído de GPIO13 al cerrar cada intervalo.
2. `diag.soc` y `diag.vbat`: estado de carga (%) y tensión (mV) leídos del BQ27441.
3. Al pasar a batería: apagar pantalla y GPS. Al volver la red: encenderlos.
4. Si no hay Wi-Fi en modo batería: radio en reposo, reintento cada 5 min. La cola
   conserva los registros.

Con 1 y 2, `clasificar_interrupciones` deja de inferir la causa de cada interrupción y
pasa a leerla de los datos.

## 8. Plan de validación

| Prueba | Método | Criterio de aceptación |
|---|---|---|
| Consumo real del nodo | Medidor USB, o resistencia shunt de 1 Ω y osciloscopio para los picos de transmisión | Reemplaza la tabla de §3; recalcular §4 |
| Conmutación | Desconectar el adaptador 50 veces con el nodo transmitiendo | `boot` no cambia; `diag.alim` registra cada transición |
| Autonomía | Descarga completa con el nodo real | ≥ 36 h con GPS y pantalla apagados |
| Carga | Carga desde 3.0 V | Termina sola; celdas por debajo de 45 °C |
| Térmica | Gabinete al sol | El NTC suspende la carga por encima de 50 °C |
| ERC | KiCad 8/9, Inspeccionar > ERC | Sin errores |

## 9. Puntos a verificar contra las hojas de datos

El esquemático se generó con los símbolos oficiales de KiCad. Antes de fabricar
revisar estos puntos contra las hojas de datos vigentes:

- K_ISET y K_ILIM del BQ24075, y la tabla EN1/EN2.
- Polaridad de SYSOFF y efecto de TMR a GND en el BQ24075.
- Orientación de SRP/SRN del BQ27441 (SRN del lado de la celda en este diseño).
- Capacidad máxima configurable (Design Capacity) del BQ27441 para 10 050 mAh.
- Eficiencia del TPS63060 entre 3.0 y 5.0 V de entrada a 100–150 mA.
- Que la celda elegida tenga protección integrada (PCM): el diseño no incluye
  protección contra sobredescarga propia.

## 10. Archivos

| Archivo | Contenido |
|---|---|
| `hardware/mini-ups/mini_ups.kicad_sch` | Esquemático (formato KiCad 7; KiCad 8 y 9 lo actualizan) |
| `hardware/mini-ups/salida/mini_ups.pdf` | Esquemático para revisión |
| `hardware/mini-ups/salida/bom.md`, `bom.csv` | Lista de materiales con números de parte |
| `hardware/mini-ups/tools/generar_esquematico.py` | Descripción del circuito como datos; genera el esquemático |
| `hardware/mini-ups/tools/verificar_netlist.py` | Compara el netlist exportado por KiCad con el diseño |
| `hardware/mini-ups/tools/generar_bom.py` | Genera la lista de materiales |
