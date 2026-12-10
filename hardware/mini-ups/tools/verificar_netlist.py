"""Verifica que el netlist exportado por KiCad coincida con el diseño.

Compara cada red del netlist (`kicad-cli sch export netlist`) con las
conexiones declaradas en `generar_esquematico.COMPONENTES`. Detecta pines
sueltos, redes fusionadas por error y redes con un solo pin. Sustituye
parcialmente al ERC, que la línea de comandos de KiCad 7 no ofrece; el ERC
completo debe correrse igualmente en KiCad 8/9 (Inspeccionar > ERC).

Uso:
    kicad-cli sch export netlist -o salida/mini_ups.net mini_ups.kicad_sch
    python tools/verificar_netlist.py salida/mini_ups.net
"""

from __future__ import annotations

import re
import sys
from collections import defaultdict
from pathlib import Path

from generar_esquematico import COMPONENTES, NC

# Redes de un solo pin aceptadas: ninguna. Los pines sin uso llevan marca NC.
REDES_UN_PIN_ACEPTADAS: set[str] = set()


def redes_netlist(ruta: Path) -> dict[str, set[str]]:
    txt = ruta.read_text(encoding="utf-8")
    redes: dict[str, set[str]] = {}
    patron = r'\(net \(code "?\d+"?\) \(name "([^"]*)"\)(.*?)\)\s*(?=\(net |\)\s*\)\s*$)'
    for bloque in re.finditer(patron, txt, re.S):
        nombre = bloque.group(1).lstrip("/")
        nodos = {f"{r}.{p}" for r, p in re.findall(r'\(node \(ref "([^"]+)"\) \(pin "([^"]+)"\)',
                                                    bloque.group(2))}
        redes[nombre] = nodos
    return redes


def redes_esperadas() -> dict[str, set[str]]:
    esperadas: dict[str, set[str]] = defaultdict(set)
    for c in COMPONENTES:
        for pin, red in c.pins.items():
            if red is not NC:
                esperadas[red].add(f"{c.ref}.{pin}")
    return esperadas


def main() -> int:
    ruta = Path(sys.argv[1] if len(sys.argv) > 1 else "salida/mini_ups.net")
    reales = redes_netlist(ruta)
    esperadas = redes_esperadas()
    errores = 0

    # Cada red esperada debe existir como una sola red real con los mismos pines
    # (las redes reales pueden incluir símbolos de potencia y banderas, que no
    # aparecen como nodos en el netlist).
    indice = {nodo: nombre for nombre, nodos in reales.items() for nodo in nodos}
    for red, nodos in sorted(esperadas.items()):
        nombres_reales = {indice.get(n) for n in nodos}
        if None in nombres_reales:
            sueltos = sorted(n for n in nodos if n not in indice)
            print(f"[ERROR] {red}: pines ausentes del netlist {sueltos}")
            errores += 1
            continue
        if len(nombres_reales) > 1:
            print(f"[ERROR] {red}: repartida en varias redes {sorted(nombres_reales)}")
            errores += 1
            continue
        real = reales[nombres_reales.pop()]
        extra = real - nodos
        if extra:
            print(f"[ERROR] {red}: fusionada con pines ajenos {sorted(extra)}")
            errores += 1
        if len(nodos) < 2 and red not in REDES_UN_PIN_ACEPTADAS:
            print(f"[ERROR] {red}: un solo pin {sorted(nodos)}")
            errores += 1

    pines_esperados = sum(len(v) for v in esperadas.values())
    pines_reales = sum(len(v) for v in reales.values())
    print(f"Redes declaradas: {len(esperadas)} · en netlist: {len(reales)}")
    print(f"Pines conectados declarados: {pines_esperados} · en netlist: {pines_reales}")
    print("Verificación de conectividad: " + ("OK" if errores == 0 else f"{errores} errores"))
    return 1 if errores else 0


if __name__ == "__main__":
    sys.exit(main())
