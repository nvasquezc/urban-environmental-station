"""Genera la lista de materiales (BOM) de la mini UPS.

Agrupa los componentes por valor, footprint y número de parte, y separa los
que no se montan (DNP). Se genera desde la misma descripción del circuito que
el esquemático, de modo que ambos no pueden divergir.

Uso:
    python tools/generar_bom.py     # escribe salida/bom.csv y salida/bom.md
"""

from __future__ import annotations

import csv
from collections import OrderedDict
from pathlib import Path

from generar_esquematico import COMPONENTES

SALIDA = Path(__file__).resolve().parents[1] / "salida"


def _orden(ref: str) -> tuple[str, int]:
    letras = "".join(ch for ch in ref if ch.isalpha())
    numero = "".join(ch for ch in ref if ch.isdigit())
    return letras, int(numero or 0)


def agrupar() -> list[dict]:
    grupos: OrderedDict[tuple, dict] = OrderedDict()
    for c in sorted(COMPONENTES, key=lambda c: _orden(c.ref)):
        clave = (c.value, c.footprint, c.mpn, c.dnp)
        g = grupos.setdefault(clave, {
            "refs": [], "valor": c.value, "footprint": c.footprint.split(":")[-1],
            "fabricante": c.fabricante, "mpn": c.mpn, "dnp": c.dnp, "nota": c.nota,
        })
        g["refs"].append(c.ref)
        if not g["nota"] and c.nota:
            g["nota"] = c.nota
    return list(grupos.values())


def main() -> None:
    SALIDA.mkdir(exist_ok=True)
    filas = agrupar()

    with open(SALIDA / "bom.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f)
        w.writerow(["Referencias", "Cantidad", "Valor", "Footprint", "Fabricante", "MPN",
                    "Montar", "Nota"])
        for g in filas:
            w.writerow([" ".join(g["refs"]), len(g["refs"]), g["valor"], g["footprint"],
                        g["fabricante"], g["mpn"], "no" if g["dnp"] else "sí", g["nota"]])

    montar = [g for g in filas if not g["dnp"]]
    dnp = [g for g in filas if g["dnp"]]
    lineas = [
        "# Lista de materiales · Mini UPS",
        "",
        "Generada por `tools/generar_bom.py` desde la descripción del circuito.",
        "",
        f"**{sum(len(g['refs']) for g in montar)} componentes a montar** en "
        f"{len(montar)} líneas · {sum(len(g['refs']) for g in dnp)} sin montar (DNP).",
        "",
        "| Referencias | Cant. | Valor | Fabricante | MPN | Footprint |",
        "|---|---|---|---|---|---|",
    ]
    for g in montar:
        lineas.append(f"| {', '.join(g['refs'])} | {len(g['refs'])} | {g['valor']} | "
                      f"{g['fabricante']} | `{g['mpn']}` | {g['footprint']} |")
    lineas += ["", "## Sin montar (DNP)", "",
               "| Referencias | Valor | MPN | Motivo |", "|---|---|---|---|"]
    for g in dnp:
        lineas.append(f"| {', '.join(g['refs'])} | {g['valor']} | `{g['mpn']}` | {g['nota']} |")
    lineas += [
        "",
        "## Fuera de la placa",
        "",
        "| Elemento | Cant. | Especificación |",
        "|---|---|---|",
        "| Celda 18650 | 3 | Li-ion 3.6 V, ≥ 3000 mAh, **con protección integrada "
        "(PCM)**: el diseño no incluye protección contra sobredescarga propia |",
        "| Adaptador USB-C | 1 | 5 V, ≥ 2 A |",
        "| Cable JST-PH 5 hilos | 1 | Hacia el nodo: GND, ~PG, SDA, SCL, 3V3 |",
    ]
    (SALIDA / "bom.md").write_text("\n".join(lineas) + "\n", encoding="utf-8")
    print(f"BOM: {len(filas)} líneas · {len(COMPONENTES)} componentes")


if __name__ == "__main__":
    main()
