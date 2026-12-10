"""Genera el esquemático KiCad de la mini UPS de la estación ambiental urbana.

El circuito se describe como datos (componentes, valores, footprints y la red
de cada pin) y el script produce `mini_ups.kicad_sch` en formato KiCad 7, que
KiCad 8 y 9 abren y actualizan al guardar. Los símbolos se copian de las
librerías oficiales instaladas, de modo que el archivo es autónomo.

La conectividad se expresa con etiquetas de red al extremo de un tramo corto
de cable en cada pin: dos pines con la misma etiqueta están conectados. Es la
convención habitual en esquemáticos de potencia densos y permite verificar la
conectividad exportando el netlist (ver `verificar_netlist.py`).

Uso:
    python tools/generar_esquematico.py            # escribe mini_ups.kicad_sch
"""

from __future__ import annotations

import math
import re
import uuid
from dataclasses import dataclass, field
from pathlib import Path

from symlib import extract

RAIZ = Path(__file__).resolve().parents[1]
SALIDA = RAIZ / "mini_ups.kicad_sch"
PROYECTO = "mini_ups"
UUID_RAIZ = "6f1c2a8e-3d4b-4c5a-9e7f-0a1b2c3d4e5f"

STUB = 2.54  # largo del tramo de cable entre pin y etiqueta (mm)
GND = "GND"
NC = None  # pin sin conexión: recibe marca de no conexión


_NS = uuid.UUID(UUID_RAIZ)
_contador = 0


def uid() -> str:
    """UUID determinista: regenerar sin cambios produce un archivo idéntico."""
    global _contador
    _contador += 1
    return str(uuid.uuid5(_NS, str(_contador)))


# ---------------------------------------------------------------------------
#  Componentes
# ---------------------------------------------------------------------------
@dataclass
class Comp:
    ref: str
    lib_id: str
    value: str
    footprint: str
    at: tuple[float, float]
    pins: dict[str, str | None]
    mpn: str = ""
    fabricante: str = ""
    nota: str = ""
    dnp: bool = False
    datasheet: str = ""
    extra: dict[str, str] = field(default_factory=dict)


FP_R0603 = "Resistor_SMD:R_0603_1608Metric"
FP_R0805 = "Resistor_SMD:R_0805_2012Metric"
FP_C0603 = "Capacitor_SMD:C_0603_1608Metric"
FP_C0805 = "Capacitor_SMD:C_0805_2012Metric"
FP_C1206 = "Capacitor_SMD:C_1206_3216Metric"
FP_LED = "LED_SMD:LED_0603_1608Metric"


def R(ref, val, at, n1, n2, mpn="", fab="Yageo", fp=FP_R0603, dnp=False, nota=""):
    return Comp(ref, "Device:R_Small", val, fp, at, {"1": n1, "2": n2},
                mpn=mpn, fabricante=fab, dnp=dnp, nota=nota)


def C(ref, val, at, n1, n2, mpn="", fab="Murata", fp=FP_C0603, nota=""):
    return Comp(ref, "Device:C_Small", val, fp, at, {"1": n1, "2": n2},
                mpn=mpn, fabricante=fab, nota=nota)


COMPONENTES: list[Comp] = [
    # --- Entrada ---------------------------------------------------------
    Comp("J4", "Connector:USB_C_Receptacle_PowerOnly_6P", "USB-C 5V",
         "Connector_USB:USB_C_Receptacle_GCT_USB4125-xx-x_6P_TopMnt_Horizontal",
         (40.64, 81.28),
         {"A9": "VBUS_RAW", "B9": "VBUS_RAW", "A12": GND, "B12": GND, "S1": GND,
          "A5": "CC1", "B5": "CC2"},
         mpn="USB4125-GF-A", fabricante="GCT",
         nota="Entrada principal, adaptador 5 V ≥ 2 A"),
    R("R1", "5.1k", (73.66, 106.68), "CC1", GND, mpn="RC0603FR-075K1L",
      nota="CC1 a GND: la fuente USB-C entrega 5 V"),
    R("R2", "5.1k", (83.82, 106.68), "CC2", GND, mpn="RC0603FR-075K1L"),
    Comp("J2", "Connector:Screw_Terminal_01x02", "5V IN",
         "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
         (55.88, 132.08), {"1": "VBUS_RAW", "2": GND},
         mpn="1935161", fabricante="Phoenix Contact", dnp=True,
         nota="Entrada alternativa por bornera; no montar si se usa USB-C"),
    Comp("F1", "Device:Polyfuse_Small", "1.5A hold", "Fuse:Fuse_1812_4532Metric",
         (101.6, 63.5), {"1": "VBUS_RAW", "2": "VBUS"},
         mpn="MF-MSMF150-2", fabricante="Bourns", nota="PTC 1.5 A hold / 3 A trip, 6 V"),
    Comp("D1", "Diode:SMAJ5.0A", "SMAJ5.0A", "Diode_SMD:D_SMA",
         (114.3, 81.28), {"1": "VBUS", "2": GND},
         mpn="SMAJ5.0A", fabricante="Littelfuse", nota="TVS unidireccional 5 V en VBUS"),
    R("R3", "2.2k", (101.6, 106.68), "VBUS", "LED_IN", mpn="RC0603FR-072K2L"),
    Comp("D2", "Device:LED_Small", "Verde", FP_LED, (114.3, 116.84),
         {"2": "LED_IN", "1": GND}, mpn="150060VS75000", fabricante="Würth Elektronik",
         nota="Indica alimentación externa presente"),

    # --- Cargador con gestión de ruta de potencia ----------------------------
    Comp("U1", "Battery_Management:BQ24075RGT", "BQ24075RGTR",
         "Package_DFN_QFN:VQFN-16-1EP_3x3mm_P0.5mm_EP1.6x1.6mm_ThermalVias",
         (177.8, 83.82),
         {"13": "VBUS", "10": "VSYS", "11": "VSYS", "2": "VBAT", "3": "VBAT",
          "8": GND, "17": GND, "1": "TS", "12": "ILIM", "16": "ISET", "14": GND,
          "15": "SYSOFF", "4": GND, "5": "VSYS", "6": GND, "7": "PG_N", "9": "CHG_N"},
         mpn="BQ24075RGTR", fabricante="Texas Instruments",
         datasheet="https://www.ti.com/lit/ds/symlink/bq24075.pdf",
         nota="Cargador Li-ion 1 celda con power-path: sin microcorte al perder la red"),
    C("C1", "1u", (147.32, 48.26), "VBUS", GND, mpn="GRM188R61E105KA12D",
      nota="25 V, X5R, junto al pin IN"),
    C("C2", "10u", (157.48, 48.26), "VBUS", GND, mpn="GRM21BR61E106KA73L", fp=FP_C0805,
      nota="25 V, X5R"),
    R("R4", "1.05k", (147.32, 116.84), "ILIM", GND, mpn="RC0603FR-071K05L",
      nota="Límite de entrada ≈ 1.5 A (K_ILIM / R_ILIM); verificar K_ILIM en la hoja de datos"),
    R("R5", "887", (157.48, 116.84), "ISET", GND, mpn="RC0603FR-07887RL",
      nota="Corriente de carga ≈ 1.0 A (K_ISET / R_ISET)"),
    C("C3", "4.7u", (205.74, 48.26), "VSYS", GND, mpn="GRM188R61A475KE15D",
      nota="10 V, X5R, junto a OUT"),
    C("C4", "22u", (215.9, 48.26), "VSYS", GND, mpn="GRM21BR61A226ME44L", fp=FP_C0805,
      nota="Reserva para transitorios de transmisión Wi-Fi"),
    C("C5", "4.7u", (226.06, 48.26), "VBAT", GND, mpn="GRM188R61A475KE15D"),
    Comp("SW1", "Switch:SW_SPDT", "SHIP", "Button_Switch_SMD:SW_SPDT_CK_JS102011SAQN",
         (162.56, 147.32), {"2": "SYSOFF", "1": GND, "3": "VBAT"},
         mpn="JS102011SAQN", fabricante="C&K",
         nota="Posición 1 (GND): operación. Posición 3 (VBAT): modo transporte, batería aislada"),
    R("R6", "1.5k", (210.82, 116.84), "VSYS", "LED_CHG", mpn="RC0603FR-071K5L"),
    Comp("D3", "Device:LED_Small", "Ámbar", FP_LED, (220.98, 139.7),
         {"2": "LED_CHG", "1": "CHG_N"}, mpn="150060AS75000", fabricante="Würth Elektronik",
         nota="Encendido mientras carga"),
    R("R7", "1k", (226.06, 101.6), "PG_N", "PG_NODO", mpn="RC0603FR-071KL",
      nota="Serie hacia el GPIO del nodo; ~PGOOD es drenador abierto"),

    # --- Batería ----------------------------------------------------------
    Comp("BT1", "Device:Battery_Cell", "18650", "Battery:BatteryHolder_Keystone_1042_1x18650",
         (261.62, 76.2), {"1": "VBAT", "2": "BAT_N"},
         mpn="1042", fabricante="Keystone",
         nota="Portapilas. Celda 18650 CON protección integrada (PCM), ≥ 3000 mAh"),
    Comp("BT2", "Device:Battery_Cell", "18650", "Battery:BatteryHolder_Keystone_1042_1x18650",
         (281.94, 76.2), {"1": "VBAT", "2": "BAT_N"},
         mpn="1042", fabricante="Keystone", nota="Segunda celda en paralelo"),
    Comp("BT3", "Device:Battery_Cell", "18650", "Battery:BatteryHolder_Keystone_1042_1x18650",
         (302.26, 76.2), {"1": "VBAT", "2": "BAT_N"},
         mpn="1042", fabricante="Keystone",
         nota="Tercera celda: necesaria para 36 h (con 2 celdas ≈ 31 h estimadas)"),
    Comp("TH1", "Device:Thermistor_NTC", "10k B3435", FP_R0603, (322.58, 76.2),
         {"1": "TS", "2": GND}, mpn="NCP18XH103F03RB", fabricante="Murata",
         nota="Ubicar entre las celdas: suspende la carga fuera de 0–50 °C"),
    R("R8", "10m", (281.94, 101.6), "BAT_N", GND, mpn="WSL0805R0100FEA", fab="Vishay",
      fp=FP_R0805, nota="Resistencia de medición del monitor; conexión Kelvin a SRN/SRP"),

    # --- Monitor de batería -----------------------------------------------
    Comp("U3", "Battery_Management:BQ27441-G1", "BQ27441DRZR-G1A",
         "Package_SON:Texas_S-PDSO-N12", (292.1, 157.48),
         {"6": "VBAT", "5": "GAUGE_VDD", "3": GND, "13": GND, "7": "BAT_N", "8": GND,
          "1": "SDA", "2": "SCL", "10": "BIN", "12": NC, "4": NC, "9": NC, "11": NC},
         mpn="BQ27441DRZR-G1A", fabricante="Texas Instruments",
         datasheet="https://www.ti.com/lit/ds/symlink/bq27441-g1.pdf",
         nota=("Estado de carga por I2C (0x55). Sin conflicto con AHT20 0x38, "
               "BMP280 0x76, SSD1306 0x3C")),
    C("C6", "0.47u", (322.58, 147.32), "GAUGE_VDD", GND, mpn="GRM188R61C474KA93D",
      nota="Salida del regulador interno de 1.8 V"),
    C("C7", "0.1u", (256.54, 142.24), "VBAT", GND, mpn="GRM188R71H104KA93D"),
    R("R9", "10k", (256.54, 172.72), "BIN", GND, mpn="RC0603FR-0710KL",
      nota="Batería fija: BIN a GND"),
    R("R10", "10k", (335.28, 157.48), "SDA", "V3V3_NODO", mpn="RC0603FR-0710KL", dnp=True,
      nota="Solo si el bus del nodo no tiene pull-ups"),
    R("R11", "10k", (345.44, 157.48), "SCL", "V3V3_NODO", mpn="RC0603FR-0710KL", dnp=True),

    # --- Convertidor reductor-elevador a 5 V --------------------------------
    Comp("U2", "Regulator_Switching:TPS63060", "TPS63060DSCR",
         "Package_SON:Texas_S-PWSON-N10_ThermalVias", (177.8, 210.82),
         {"2": "VSYS", "3": "VSYS", "4": GND, "1": "SW_L1", "10": "SW_L2",
          "9": "+5V_OUT", "8": "FB", "6": "VAUX", "5": NC, "7": GND, "11": GND},
         mpn="TPS63060DSCR", fabricante="Texas Instruments",
         datasheet="https://www.ti.com/lit/ds/symlink/tps63060.pdf",
         nota="Reductor-elevador: 5 V estables con VSYS de 3.0 a 5.5 V"),
    Comp("L1", "Device:L_Small", "1.5u", "Inductor_SMD:L_Coilcraft_XxL4020",
         (147.32, 236.22), {"1": "SW_L1", "2": "SW_L2"},
         mpn="XFL4020-152MEC", fabricante="Coilcraft", nota="Isat ≥ 3 A"),
    C("C8", "10u", (139.7, 195.58), "VSYS", GND, mpn="GRM21BR61E106KA73L", fp=FP_C0805),
    C("C9", "10u", (149.86, 195.58), "VSYS", GND, mpn="GRM21BR61E106KA73L", fp=FP_C0805),
    C("C10", "0.1u", (215.9, 236.22), "VAUX", GND, mpn="GRM188R71H104KA93D"),
    R("R12", "909k", (205.74, 200.66), "+5V_OUT", "FB", mpn="RC0603FR-07909KL",
      nota="V_OUT = 0.5 V × (1 + R12/R13) = 5.05 V"),
    R("R13", "100k", (205.74, 218.44), "FB", GND, mpn="RC0603FR-07100KL"),
    C("C11", "22u", (215.9, 200.66), "+5V_OUT", GND, mpn="GRM31CR61A226KE19L", fp=FP_C1206),
    C("C12", "22u", (226.06, 200.66), "+5V_OUT", GND, mpn="GRM31CR61A226KE19L", fp=FP_C1206),
    C("C13", "0.1u", (236.22, 200.66), "+5V_OUT", GND, mpn="GRM188R71H104KA93D"),

    # --- Salidas hacia el nodo ----------------------------------------------
    Comp("J1", "Connector:Screw_Terminal_01x02", "5V OUT",
         "TerminalBlock_Phoenix:TerminalBlock_Phoenix_MKDS-1,5-2-5.08_1x02_P5.08mm_Horizontal",
         (309.88, 200.66), {"1": "+5V_OUT", "2": GND},
         mpn="1935161", fabricante="Phoenix Contact",
         nota="Al pin 5V y GND del D1 mini"),
    Comp("J3", "Connector_Generic:Conn_01x05", "NODO",
         "Connector_JST:JST_PH_B5B-PH-K_1x05_P2.00mm_Vertical", (309.88, 220.98),
         {"1": GND, "2": "PG_NODO", "3": "SDA", "4": "SCL", "5": "V3V3_NODO"},
         mpn="B5B-PH-K-S", fabricante="JST",
         nota="1 GND · 2 ~PG (bajo = red presente) · 3 SDA · 4 SCL · 5 3V3 del nodo"),
]

# Banderas de alimentación: nets alimentados solo por pines pasivos.
BANDERAS = {"VBUS": (127.0, 63.5), GND: (55.88, 160.02), "V3V3_NODO": (355.6, 139.7)}

BLOQUES = [
    ("1 · Entrada USB-C y protección", (22.86, 33.02), (132.08, 167.64)),
    ("2 · Cargador con power-path (BQ24075)", (137.16, 33.02), (241.3, 167.64)),
    ("3 · Batería 1S3P (Li-ion 18650)", (246.38, 33.02), (340.36, 114.3)),
    ("4 · Monitor de batería I2C (BQ27441)", (246.38, 124.46), (360.68, 182.88)),
    ("5 · Convertidor a 5 V (TPS63060)", (127.0, 177.8), (241.3, 254.0)),
    ("6 · Salidas al nodo", (279.4, 187.96), (360.68, 254.0)),
]

NOTAS = [
    ("Mini UPS para la estación ambiental urbana · diseño derivado de 10 interrupciones "
     "registradas (66.7 h, máx. 29.7 h)"),
    ("Autonomía de diseño 36 h: 3 celdas con OLED y GPS apagados en modo batería "
     "(≈ 46 h estimadas; 2 celdas ≈ 31 h). Consumo a medir (docs/04)."),
    "~PGOOD en bajo = alimentación externa presente: el firmware registra el paso a batería.",
    "DNP: J2, R10, R11. Celdas 18650 con protección integrada (PCM) obligatoria.",
]


# ---------------------------------------------------------------------------
#  Símbolos
# ---------------------------------------------------------------------------
def simbolo_embebido(lib_id: str) -> str:
    """Símbolo de librería listo para `lib_symbols`, con herencia resuelta."""
    lib, nombre = lib_id.split(":")
    txt = extract(lib, nombre)
    m = re.search(r'\(extends "([^"]+)"\)', txt)
    if m:
        base = extract(lib, m.group(1))
        props = dict(re.findall(r'\(property "([^"]+)" "([^"]*)"', txt))
        cuerpo = base.replace(f'"{m.group(1)}_', f'"{nombre}_')
        cuerpo = cuerpo.replace(f'(symbol "{m.group(1)}"', f'(symbol "{nombre}"', 1)
        for k, v in props.items():
            cuerpo = re.sub(rf'\(property "{re.escape(k)}" "[^"]*"',
                            f'(property "{k}" "{v}"', cuerpo, count=1)
        txt = cuerpo
    return txt.replace(f'(symbol "{nombre}"', f'(symbol "{lib_id}"', 1)


def pines(lib_id: str) -> dict[str, tuple[float, float, int, float]]:
    """Número de pin -> (x, y, ángulo, largo) en coordenadas del símbolo."""
    txt = simbolo_embebido(lib_id)
    out = {}
    for p in re.finditer(r'\(pin \w+ \w+\s+\(at ([-\d.]+) ([-\d.]+) (\d+)\)\s+'
                         r'\(length ([\d.]+)\).*?\(number "([^"]*)"', txt, re.S):
        out[p.group(5)] = (float(p.group(1)), float(p.group(2)), int(p.group(3)),
                           float(p.group(4)))
    return out


def caja_cuerpo(pmap, lib_id: str | None = None) -> tuple[float, float, float, float]:
    """Caja del cuerpo (x0, y0, x1, y1) en coordenadas de pantalla relativas.

    Usa el rectángulo del símbolo si lo tiene; si no, los extremos internos de
    los pines.
    """
    if lib_id:
        m = re.search(r'\(rectangle \(start ([-\d.]+) ([-\d.]+)\) \(end ([-\d.]+) ([-\d.]+)\)',
                      simbolo_embebido(lib_id))
        if m:
            ax, ay, bx, by = (float(v) for v in m.groups())
            return min(ax, bx), -max(ay, by), max(ax, bx), -min(ay, by)
    xs, ys = [], []
    for px, py, ang, largo in pmap.values():
        r = math.radians(ang)
        bx, by = px + largo * math.cos(r), py + largo * math.sin(r)
        xs.append(bx)
        ys.append(-by)
    return min(xs), min(ys), max(xs), max(ys)


# ---------------------------------------------------------------------------
#  Escritura
# ---------------------------------------------------------------------------
def fmt(v: float) -> str:
    return f"{round(v, 4):g}"


def efectos(size=1.27, ocultar=False, justify=None, bold=False):
    f = f"(font (size {size} {size}){' bold' if bold else ''})"
    j = f" (justify {justify})" if justify else ""
    h = " hide" if ocultar else ""
    return f"(effects {f}{j}{h})"


def propiedad(nombre, valor, x, y, ocultar=False, justify=None, ang=0):
    valor = valor.replace('"', "'")
    return (f'    (property "{nombre}" "{valor}" (at {fmt(x)} {fmt(y)} {ang})\n'
            f'      {efectos(ocultar=ocultar, justify=justify)}\n    )')


def instancia(lib_id, ref, x, y, rot, props, pin_nums, in_bom=True, dnp=False):
    cuerpo = "\n".join(props)
    pins_txt = "\n".join(f'    (pin "{n}" (uuid {uid()}))' for n in pin_nums)
    return (f'  (symbol (lib_id "{lib_id}") (at {fmt(x)} {fmt(y)} {rot}) (unit 1)\n'
            f'    (in_bom {"yes" if in_bom else "no"}) (on_board {"yes" if in_bom else "no"})'
            f' (dnp {"yes" if dnp else "no"}) (fields_autoplaced)\n'
            f'    (uuid {uid()})\n{cuerpo}\n{pins_txt}\n'
            f'    (instances\n      (project "{PROYECTO}"\n'
            f'        (path "/{UUID_RAIZ}" (reference "{ref}") (unit 1))\n      )\n    )\n  )')


def direccion(angulo: int) -> tuple[float, float]:
    """Vector en pantalla (y hacia abajo) para un ángulo en coordenadas del símbolo."""
    r = math.radians(angulo)
    return round(math.cos(r)), -round(math.sin(r))


def generar() -> str:
    usados = sorted({c.lib_id for c in COMPONENTES} | {"power:GND", "power:PWR_FLAG"})
    lib_symbols = "\n".join(simbolo_embebido(u) for u in usados)

    elementos: list[str] = []
    n_pwr = 0

    gnd_rotulados: list[tuple[float, float]] = []

    def simbolo_gnd(x, y, theta):
        nonlocal n_pwr
        n_pwr += 1
        # Un solo rótulo por grupo de símbolos contiguos (pines de tierra
        # adyacentes de un mismo integrado).
        vecino = any(abs(x - gx) < 3.0 and abs(y - gy) < 0.5 for gx, gy in gnd_rotulados)
        if theta == 270 and not vecino:
            gnd_rotulados.append((x, y))
        rotular = theta == 270 and not vecino
        rot = (theta - 270) % 360
        ref = f"#PWR{n_pwr:02d}"
        dx, dy = direccion(theta)
        # Solo los símbolos verticales rotulan "GND": en los horizontales el
        # texto se superpone con el de los pines vecinos.
        props = [propiedad("Reference", ref, x, y, ocultar=True),
                 propiedad("Value", "GND", x + 3.2 * dx, y + 3.2 * dy, ocultar=not rotular),
                 propiedad("Footprint", "", x, y, ocultar=True),
                 propiedad("Datasheet", "", x, y, ocultar=True)]
        elementos.append(instancia("power:GND", ref, x, y, rot, props, ["1"], in_bom=False))

    def etiqueta(nombre, x, y, theta):
        just = {0: "left", 90: "left", 180: "right", 270: "right"}[theta]
        elementos.append(
            f'  (label "{nombre}" (at {fmt(x)} {fmt(y)} {theta}) (fields_autoplaced)\n'
            f'    {efectos(justify=just)}\n    (uuid {uid()})\n  )')

    for c in COMPONENTES:
        pmap = pines(c.lib_id)
        faltan = set(pmap) - set(c.pins)
        sobran = set(c.pins) - set(pmap)
        if faltan or sobran:
            raise ValueError(f"{c.ref}: pines sin asignar {faltan}, inexistentes {sobran}")

        X, Y = c.at
        x0, y0, x1, y1 = caja_cuerpo(pmap, c.lib_id if len(pmap) > 4 else None)
        horizontal = all(ang in (0, 180) for *_, ang, _ in pmap.values())
        if len(pmap) > 4:
            # Circuitos integrados y conectores: referencia sobre la esquina
            # superior izquierda; valor bajo el cuerpo, debajo de los símbolos
            # de tierra que cuelgan de los pines inferiores.
            ref_xy = (X + x0, Y + y0 - 1.27)
            val_xy = (X + x0, Y + y1 + 11.43)
            just = "left"
        elif horizontal:
            ref_xy = (X, Y + min(y0, -1.27) - 2.54)
            val_xy = (X, Y + max(y1, 1.27) + 2.54)
            just = None
        else:
            ref_xy = (X + x1 + 1.27, Y - 1.27)
            val_xy = (X + x1 + 1.27, Y + 1.27)
            just = "left"
        props = [
            propiedad("Reference", c.ref, *ref_xy, justify=just),
            propiedad("Value", c.value, *val_xy, justify=just),
            propiedad("Footprint", c.footprint, X, Y, ocultar=True),
            propiedad("Datasheet", c.datasheet or "~", X, Y, ocultar=True),
            propiedad("MPN", c.mpn, X, Y, ocultar=True),
            propiedad("Fabricante", c.fabricante, X, Y, ocultar=True),
        ]
        if c.nota:
            props.append(propiedad("Nota", c.nota, X, Y, ocultar=True))
        elementos.append(instancia(c.lib_id, c.ref, X, Y, 0, props, list(pmap), dnp=c.dnp))

        # Un tramo y una etiqueta por posición de pin (pines apilados comparten).
        hechos: set[tuple[float, float]] = set()
        for num, (px, py, ang, _largo) in pmap.items():
            ex, ey = X + px, Y - py
            if (round(ex, 3), round(ey, 3)) in hechos:
                continue
            hechos.add((round(ex, 3), round(ey, 3)))
            red = c.pins[num]
            if red is NC:
                elementos.append(f'  (no_connect (at {fmt(ex)} {fmt(ey)}) (uuid {uid()}))')
                continue
            theta = (ang + 180) % 360
            dx, dy = direccion(theta)
            sx, sy = ex + STUB * dx, ey + STUB * dy
            elementos.append(
                f'  (wire (pts (xy {fmt(ex)} {fmt(ey)}) (xy {fmt(sx)} {fmt(sy)}))\n'
                f'    (stroke (width 0) (type default))\n    (uuid {uid()})\n  )')
            if red == GND:
                simbolo_gnd(sx, sy, theta)
            else:
                etiqueta(red, sx, sy, theta)

    # Banderas de alimentación
    for n_flag, (red, (x, y)) in enumerate(BANDERAS.items(), start=1):
        ref = f"#FLG{n_flag:02d}"
        props = [propiedad("Reference", ref, x, y, ocultar=True),
                 propiedad("Value", "PWR_FLAG", x, y - 3.81),
                 propiedad("Footprint", "", x, y, ocultar=True),
                 propiedad("Datasheet", "~", x, y, ocultar=True)]
        elementos.append(instancia("power:PWR_FLAG", ref, x, y, 0, props, ["1"], in_bom=False))
        sy = y + STUB
        elementos.append(
            f'  (wire (pts (xy {fmt(x)} {fmt(y)}) (xy {fmt(x)} {fmt(sy)}))\n'
            f'    (stroke (width 0) (type default))\n    (uuid {uid()})\n  )')
        if red == GND:
            simbolo_gnd(x, sy, 270)
        else:
            etiqueta(red, x, sy, 270)

    # Bloques funcionales
    for titulo, (x0, y0), (x1, y1) in BLOQUES:
        elementos.append(
            f'  (rectangle (start {fmt(x0)} {fmt(y0)}) (end {fmt(x1)} {fmt(y1)})\n'
            f'    (stroke (width 0.254) (type dash) (color 72 72 72 1))\n'
            f'    (fill (type none))\n    (uuid {uid()})\n  )')
        elementos.append(
            f'  (text "{titulo}" (at {fmt(x0 + 1.27)} {fmt(y0 + 2.54)} 0)\n'
            f'    {efectos(size=1.778, justify="left", bold=True)}\n    (uuid {uid()})\n  )')

    for i, linea in enumerate(NOTAS):
        elementos.append(
            f'  (text "{linea}" (at 22.86 {fmt(262.89 + 3.81 * i)} 0)\n'
            f'    {efectos(size=1.524, justify="left")}\n    (uuid {uid()})\n  )')

    cabecera = f'''(kicad_sch (version 20230121) (generator eeschema)

  (uuid {UUID_RAIZ})

  (paper "A3")

  (title_block
    (title "Mini UPS · Urban Environmental Station")
    (date "2026-12-09")
    (rev "A")
    (company "Jitter Ingeniería SAS")
    (comment 1 "Respaldo energético 1S3P Li-ion con power-path, salida 5 V y monitor de batería")
    (comment 2 "Autor: N. O. Vásquez Castro · generado por tools/generar_esquematico.py")
    (comment 3 "github.com/nvasquezc/urban-environmental-station · hardware/mini-ups")
  )

  (lib_symbols
{lib_symbols}
  )
'''
    pie = '''
  (sheet_instances
    (path "/" (page "1"))
  )
)
'''
    return cabecera + "\n".join(elementos) + pie


def main() -> None:
    SALIDA.write_text(generar(), encoding="utf-8")
    print(f"{SALIDA.name}: {len(COMPONENTES)} componentes")


if __name__ == "__main__":
    main()
