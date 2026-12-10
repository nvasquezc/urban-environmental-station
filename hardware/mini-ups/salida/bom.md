# Lista de materiales · Mini UPS

Generada por `tools/generar_bom.py` desde la descripción del circuito.

**40 componentes a montar** en 31 líneas · 3 sin montar (DNP).

| Referencias | Cant. | Valor | Fabricante | MPN | Footprint |
|---|---|---|---|---|---|
| BT1, BT2, BT3 | 3 | 18650 | Keystone | `1042` | BatteryHolder_Keystone_1042_1x18650 |
| C1 | 1 | 1u | Murata | `GRM188R61E105KA12D` | C_0603_1608Metric |
| C2, C8, C9 | 3 | 10u | Murata | `GRM21BR61E106KA73L` | C_0805_2012Metric |
| C3, C5 | 2 | 4.7u | Murata | `GRM188R61A475KE15D` | C_0603_1608Metric |
| C4 | 1 | 22u | Murata | `GRM21BR61A226ME44L` | C_0805_2012Metric |
| C6 | 1 | 0.47u | Murata | `GRM188R61C474KA93D` | C_0603_1608Metric |
| C7, C10, C13 | 3 | 0.1u | Murata | `GRM188R71H104KA93D` | C_0603_1608Metric |
| C11, C12 | 2 | 22u | Murata | `GRM31CR61A226KE19L` | C_1206_3216Metric |
| D1 | 1 | SMAJ5.0A | Littelfuse | `SMAJ5.0A` | D_SMA |
| D2 | 1 | Verde | Würth Elektronik | `150060VS75000` | LED_0603_1608Metric |
| D3 | 1 | Ámbar | Würth Elektronik | `150060AS75000` | LED_0603_1608Metric |
| F1 | 1 | 1.5A hold | Bourns | `MF-MSMF150-2` | Fuse_1812_4532Metric |
| J1 | 1 | 5V OUT | Phoenix Contact | `1935161` | TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal |
| J3 | 1 | NODO | JST | `B5B-PH-K-S` | JST_PH_B5B-PH-K_1x05_P2.00mm_Vertical |
| J4 | 1 | USB-C 5V | GCT | `USB4125-GF-A` | USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal |
| L1 | 1 | 1.5u | Coilcraft | `XFL4020-152MEC` | L_Coilcraft_XxL4020 |
| R1, R2 | 2 | 5.1k | Yageo | `RC0603FR-075K1L` | R_0603_1608Metric |
| R3 | 1 | 2.2k | Yageo | `RC0603FR-072K2L` | R_0603_1608Metric |
| R4 | 1 | 1.05k | Yageo | `RC0603FR-071K05L` | R_0603_1608Metric |
| R5 | 1 | 887 | Yageo | `RC0603FR-07887RL` | R_0603_1608Metric |
| R6 | 1 | 1.5k | Yageo | `RC0603FR-071K5L` | R_0603_1608Metric |
| R7 | 1 | 1k | Yageo | `RC0603FR-071KL` | R_0603_1608Metric |
| R8 | 1 | 10m | Vishay | `WSL0805R0100FEA` | R_0805_2012Metric |
| R9 | 1 | 10k | Yageo | `RC0603FR-0710KL` | R_0603_1608Metric |
| R12 | 1 | 909k | Yageo | `RC0603FR-07909KL` | R_0603_1608Metric |
| R13 | 1 | 100k | Yageo | `RC0603FR-07100KL` | R_0603_1608Metric |
| SW1 | 1 | SHIP | C&K | `JS102011SAQN` | SW_SPDT_CK_JS102011SAQN |
| TH1 | 1 | 10k B3435 | Murata | `NCP18XH103F03RB` | R_0603_1608Metric |
| U1 | 1 | BQ24075RGTR | Texas Instruments | `BQ24075RGTR` | VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm_ThermalVias |
| U2 | 1 | TPS63060DSCR | Texas Instruments | `TPS63060DSCR` | Texas_S-PWSON-N10_ThermalVias |
| U3 | 1 | BQ27441DRZR-G1A | Texas Instruments | `BQ27441DRZR-G1A` | Texas_S-PDSO-N12 |

## Sin montar (DNP)

| Referencias | Valor | MPN | Motivo |
|---|---|---|---|
| J2 | 5V IN | `1935161` | Entrada alternativa por bornera; no montar si se usa USB-C |
| R10, R11 | 10k | `RC0603FR-0710KL` | Solo si el bus del nodo no tiene pull-ups |

## Fuera de la placa

| Elemento | Cant. | Especificación |
|---|---|---|
| Celda 18650 | 3 | Li-ion 3.6 V, ≥ 3000 mAh, **con protección integrada (PCM)**: el diseño no incluye protección contra sobredescarga propia |
| Adaptador USB-C | 1 | 5 V, ≥ 2 A |
| Cable JST-PH 5 hilos | 1 | Hacia el nodo: GND, ~PG, SDA, SCL, 3V3 |
