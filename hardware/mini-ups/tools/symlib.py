"""Lectura de símbolos de las librerías oficiales de KiCad.

La carpeta de símbolos se toma de `KICAD_SYMBOL_DIR` (o de las variables que
define KiCad, como `KICAD9_SYMBOL_DIR`) y, si no está definida, de las rutas de
instalación habituales en Linux, Windows y macOS.
"""

from __future__ import annotations

import os
from functools import cache
from pathlib import Path

CANDIDATAS = [
    "/usr/share/kicad/symbols",
    r"C:\Program Files\KiCad\9.0\share\kicad\symbols",
    r"C:\Program Files\KiCad\8.0\share\kicad\symbols",
    "/Applications/KiCad/KiCad.app/Contents/SharedSupport/symbols",
]


@cache
def carpeta_simbolos() -> Path:
    for var in ("KICAD_SYMBOL_DIR", "KICAD9_SYMBOL_DIR", "KICAD8_SYMBOL_DIR",
                "KICAD7_SYMBOL_DIR"):
        if os.environ.get(var):
            return Path(os.environ[var])
    for c in CANDIDATAS:
        if Path(c).is_dir():
            return Path(c)
    raise FileNotFoundError(
        "No se encontraron las librerías de símbolos de KiCad. "
        "Defina KICAD_SYMBOL_DIR con la carpeta 'symbols' de su instalación.")


@cache
def _libreria(lib: str) -> str:
    return (carpeta_simbolos() / f"{lib}.kicad_sym").read_text(encoding="utf-8")


def extract(lib: str, name: str) -> str:
    """Devuelve la expresión completa `(symbol "name" ...)` de una librería."""
    s = _libreria(lib)
    i = s.index(f'(symbol "{name}"')
    profundidad = 0
    for j in range(i, len(s)):
        if s[j] == "(":
            profundidad += 1
        elif s[j] == ")":
            profundidad -= 1
            if profundidad == 0:
                return s[i:j + 1]
    raise ValueError(f"Símbolo {lib}:{name} mal formado")
