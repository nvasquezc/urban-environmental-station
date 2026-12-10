"""Descarga registros desde Firebase RTDB a la capa bronze.

Este módulo es el único punto de acceso a la base de datos: la consola
(`dashboard/datos.py`) y la línea de comandos usan las mismas funciones, de
modo que el límite de lectura y la validación de esquema no pueden divergir
entre ambos caminos.

Almacén local
-------------
Los registros se acumulan en un único archivo por nodo,
`data/bronze/<nodo>/registros.parquet`. `actualizar` solo pide a la base los
registros posteriores al último almacenado, menos una ventana de solape.

El solape es necesario: la clave de cada registro es el instante de cierre
del intervalo, no el de llegada. Un nodo que pierde la red conserva sus
registros en la cola persistente y los envía al reconectar, con claves
anteriores al último registro ya descargado. Sin solape, esos registros no se
pedirían nunca. La ventana debe exceder la interrupción de red más larga con
el nodo energizado; los duplicados se eliminan por `t_fin`.
"""

from __future__ import annotations

import argparse
import os
import warnings
from dataclasses import dataclass
from pathlib import Path

import pandas as pd
import requests

ESQUEMA_SOPORTADO = {1}
RAIZ = Path(__file__).resolve().parents[3]

# Equivale a unos 200 días de operación continua a 288 registros diarios.
# Un límite insuficiente recorta en silencio el inicio de la serie: con el
# valor anterior (5000) se perdía todo lo previo a los últimos ~17 días.
LIMITE_DEFECTO = 60_000


# Ventana de solape de la descarga incremental. Tres días cubren las
# interrupciones de red observadas; `--completo` rehace el almacén entero.
SOLAPE_DEFECTO_S = 3 * 86_400

NOMBRE_ALMACEN = "registros.parquet"


class SerieRecortadaWarning(UserWarning):
    """La descarga alcanzó el límite: la serie puede estar incompleta."""


def normalizar(payload: dict, esquemas: set[int] | None = None) -> pd.DataFrame:
    """Convierte la respuesta de RTDB en un DataFrame ordenado por `t_fin`.

    Rechaza versiones de esquema desconocidas en lugar de interpretar su
    semántica.
    """
    esquemas = ESQUEMA_SOPORTADO if esquemas is None else esquemas
    df = pd.json_normalize(list((payload or {}).values()))
    if df.empty:
        return df

    if "esquema" in df.columns:
        vistos = {int(v) for v in df["esquema"].dropna().unique()}
        desconocidos = vistos - esquemas
        if desconocidos:
            raise ValueError(f"Versiones de esquema no soportadas: {sorted(desconocidos)}")

    df["t_fin"] = pd.to_datetime(df["t_fin"], unit="s", utc=True)
    return df.sort_values("t_fin").reset_index(drop=True)


def descargar(
    db_url: str,
    device_id: str,
    secreto: str,
    limite: int = LIMITE_DEFECTO,
    timeout: int = 60,
) -> pd.DataFrame:
    """Descarga los registros de un nodo.

    Emite `SerieRecortadaWarning` si el número recibido alcanza el límite.
    """
    _validar_credenciales(db_url, secreto)
    r = requests.get(
        f"{db_url}/estaciones/{device_id}/datos.json",
        params={"auth": secreto, "orderBy": '"$key"', "limitToLast": limite},
        timeout=timeout,
    )
    r.raise_for_status()
    df = normalizar(r.json() or {})

    if len(df) >= limite:
        warnings.warn(
            f"Se recibieron {len(df)} registros, igual al límite solicitado. "
            "La serie puede estar recortada; aumente el límite.",
            SerieRecortadaWarning,
            stacklevel=2,
        )
    return df


def _validar_credenciales(db_url: str, secreto: str) -> None:
    if not db_url or not secreto:
        raise RuntimeError(
            "Faltan FIREBASE_DB_URL o FIREBASE_SECRET. Defínalas en analysis/.env o en el entorno."
        )


def descargar_desde(
    db_url: str,
    device_id: str,
    secreto: str,
    clave_inicio: int,
    timeout: int = 60,
) -> pd.DataFrame:
    """Descarga los registros con clave (epoch UTC) mayor o igual a `clave_inicio`.

    Las claves de RTDB son cadenas; el filtro compara en orden lexicográfico,
    equivalente al numérico mientras todos los epoch tengan diez dígitos
    (hasta el año 2286).
    """
    _validar_credenciales(db_url, secreto)
    r = requests.get(
        f"{db_url}/estaciones/{device_id}/datos.json",
        params={"auth": secreto, "orderBy": '"$key"', "startAt": f'"{int(clave_inicio)}"'},
        timeout=timeout,
    )
    r.raise_for_status()
    return normalizar(r.json() or {})


def fusionar(previo: pd.DataFrame, nuevo: pd.DataFrame) -> pd.DataFrame:
    """Une dos lotes de registros sin duplicar intervalos.

    Ante un mismo `t_fin` prevalece la versión más reciente descargada: la base
    es la fuente de verdad.
    """
    lotes = [d for d in (previo, nuevo) if not d.empty]
    if not lotes:
        return pd.DataFrame()
    df = pd.concat(lotes, ignore_index=True)
    df["t_fin"] = pd.to_datetime(df["t_fin"], utc=True)
    df = df.drop_duplicates(subset="t_fin", keep="last")
    return df.sort_values("t_fin").reset_index(drop=True)


def ruta_almacen(device_id: str, raiz: Path = RAIZ) -> Path:
    return raiz / "data" / "bronze" / device_id / NOMBRE_ALMACEN


def leer_almacen(ruta: Path) -> pd.DataFrame:
    if not ruta.exists():
        return pd.DataFrame()
    return pd.read_parquet(ruta)


def guardar_almacen(df: pd.DataFrame, ruta: Path) -> None:
    """Escritura atómica: un corte a mitad de escritura no corrompe el almacén."""
    ruta.parent.mkdir(parents=True, exist_ok=True)
    tmp = ruta.with_suffix(".tmp")
    df.to_parquet(tmp, index=False)
    os.replace(tmp, ruta)


@dataclass
class Actualizacion:
    """Resultado de `actualizar`, con la contabilidad de la descarga."""

    df: pd.DataFrame
    n_previos: int
    n_descargados: int
    n_nuevos: int
    completa: bool

    def resumen(self) -> str:
        if self.df.empty:
            return "Sin registros."
        modo = "completa" if self.completa else "incremental"
        return (
            f"Descarga {modo}: {self.n_descargados} recibidos, {self.n_nuevos} nuevos · "
            f"{len(self.df)} en total ({self.df['t_fin'].min():%Y-%m-%d} a "
            f"{self.df['t_fin'].max():%Y-%m-%d %H:%M} UTC)"
        )


def actualizar(
    db_url: str,
    device_id: str,
    secreto: str,
    almacen: Path,
    solape_s: int = SOLAPE_DEFECTO_S,
    semilla: Path | None = None,
    completo: bool = False,
    limite: int = LIMITE_DEFECTO,
    timeout: int = 60,
) -> Actualizacion:
    """Actualiza el almacén local con los registros que falten.

    Parameters
    ----------
    almacen
        Archivo Parquet acumulado del nodo.
    solape_s
        Segundos que se retrocede desde el último registro almacenado.
    semilla
        Copia previa (por ejemplo, la caché de la consola) con la que iniciar el
        almacén si aún no existe, para no descargar la campaña completa.
    completo
        Ignora el almacén y descarga todo de nuevo.
    """
    previo = pd.DataFrame() if completo else leer_almacen(almacen)
    if previo.empty and not completo and semilla is not None:
        previo = leer_almacen(semilla)

    if previo.empty:
        nuevo = descargar(db_url, device_id, secreto, limite, timeout)
        es_completa = True
    else:
        ultimo = pd.to_datetime(previo["t_fin"], utc=True).max()
        desde = int(ultimo.timestamp()) - int(solape_s)
        nuevo = descargar_desde(db_url, device_id, secreto, desde, timeout)
        es_completa = False

    df = fusionar(previo, nuevo)
    if not df.empty:
        guardar_almacen(df, almacen)
    return Actualizacion(
        df=df,
        n_previos=len(previo),
        n_descargados=len(nuevo),
        n_nuevos=len(df) - len(previo),
        completa=es_completa,
    )


def main() -> None:
    from dotenv import load_dotenv

    load_dotenv(RAIZ / "analysis" / ".env")

    ap = argparse.ArgumentParser(
        description="Actualiza data/bronze/<nodo>/registros.parquet desde Firebase."
    )
    ap.add_argument("--device", default=os.environ.get("UES_DEVICE_ID"))
    ap.add_argument("--completo", action="store_true",
                    help="descarga toda la serie y reescribe el almacén")
    ap.add_argument("--solape-dias", type=float, default=SOLAPE_DEFECTO_S / 86_400,
                    help="días que se vuelven a pedir antes del último registro (3)")
    ap.add_argument("--limite", type=int, default=LIMITE_DEFECTO,
                    help="registros máximos en una descarga completa")
    args = ap.parse_args()
    if not args.device:
        ap.error("Indique --device o defina UES_DEVICE_ID en analysis/.env")

    almacen = ruta_almacen(args.device)
    semilla = Path(__file__).resolve().parents[2] / "dashboard" / "cache" / "ultimo.parquet"
    r = actualizar(
        os.environ.get("FIREBASE_DB_URL", ""),
        args.device,
        os.environ.get("FIREBASE_SECRET", ""),
        almacen,
        solape_s=int(args.solape_dias * 86_400),
        semilla=semilla,
        completo=args.completo,
        limite=args.limite,
    )
    print(r.resumen())
    if not r.df.empty:
        print(f"Almacén: {almacen}")


if __name__ == "__main__":
    main()
