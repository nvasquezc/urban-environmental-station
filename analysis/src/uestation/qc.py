"""Control de calidad de registros de la estación ambiental urbana.

Implementa los criterios de rechazo definidos en
docs/02-protocolo-calibracion.md §5.4.

Principio rector: el control de calidad NO corrige valores. Marca y descarta.
Toda corrección pertenece a la etapa de calibración y opera sobre datos crudos
ya filtrados. Un registro descartado se contabiliza por causa, nunca se elimina
en silencio.
"""

from __future__ import annotations

from dataclasses import dataclass, field

import numpy as np
import pandas as pd

# --- Umbrales de aceptación -------------------------------------------------
# Muestras esperadas por intervalo: INTERVALO_S / (PERIODO_CLIMA_MS / 1000)
MUESTRAS_ESPERADAS_CLIMA = 150
FRACCION_MINIMA = 0.80
MUESTRAS_MINIMAS_CLIMA = int(MUESTRAS_ESPERADAS_CLIMA * FRACCION_MINIMA)  # 120

# Rangos de plausibilidad física. No son especificaciones del sensor:
# son límites fuera de los cuales el dato es evidencia de falla, no de clima.
RANGOS = {
    "temp_c.prom": (-20.0, 60.0),
    "hr_pct.prom": (0.0, 100.0),
    "p_hpa.prom": (500.0, 1100.0),
}

# Saturación del canal de sonido. `son.clip` cuenta bloques de 125 ms con al
# menos una muestra en el tope del conversor; `son.n` cuenta bloques totales.
# Un bloque saturado subestima la energía justo en los eventos más intensos,
# que dominan el Leq. El umbral es provisional: se revisa cuando el frontend
# tenga rango dinámico caracterizado (limitaciones conocidas, nivel sonoro §4).
FRACCION_MAXIMA_CLIP = 0.01

# El ESP8266 informa RSSI = +31 dBm cuando no hay asociación con el punto de
# acceso. Un RSSI positivo no es físico: es un valor centinela.
RSSI_MAXIMO_FISICO = 0.0

CAUSAS = [
    "esquema_desconocido",
    "sin_timestamp",
    "sensor_caido",
    "muestras_insuficientes",
    "fuera_de_rango",
    "intervalo_con_reinicio",
    "duplicado",
]


@dataclass
class ResumenQC:
    """Contabilidad del filtrado. Se reporta íntegra, nunca se resume a un total."""

    n_entrada: int = 0
    n_salida: int = 0
    descartes: dict[str, int] = field(default_factory=lambda: dict.fromkeys(CAUSAS, 0))
    # Marcas por variable: invalidan una variable sin descartar el registro.
    marcas: dict[str, int] = field(default_factory=dict)

    @property
    def n_descartado(self) -> int:
        return self.n_entrada - self.n_salida

    @property
    def fraccion_descartada(self) -> float:
        return self.n_descartado / self.n_entrada if self.n_entrada else 0.0

    def a_markdown(self) -> str:
        """Tabla para qc_resumen.md, entregable de §10 del protocolo."""
        lineas = [
            "# Resumen de control de calidad",
            "",
            f"- Registros de entrada: **{self.n_entrada}**",
            f"- Registros aceptados: **{self.n_salida}**",
            f"- Registros descartados: **{self.n_descartado}** "
            f"({self.fraccion_descartada:.1%})",
            "",
            "| Causa | Registros |",
            "|---|---|",
        ]
        for causa, n in self.descartes.items():
            lineas.append(f"| `{causa}` | {n} |")
        if self.marcas:
            lineas += [
                "",
                "Marcas por variable (el registro se conserva, la variable no se usa):",
                "",
                "| Marca | Registros |",
                "|---|---|",
            ]
            for marca, n in self.marcas.items():
                lineas.append(f"| `{marca}` | {n} |")
        lineas += [
            "",
            "> Un descarte superior al 10 % constituye un hallazgo y debe",
            "> reportarse explícitamente (protocolo §5.4).",
        ]
        return "\n".join(lineas)


def _marcar(
    mascara: pd.Series,
    resumen: ResumenQC,
    causa: str,
    ya_descartado: pd.Series,
) -> pd.Series:
    """Registra descartes nuevos, sin contar dos veces un registro ya rechazado.

    El orden de evaluación define la causa atribuida: se asigna la primera
    causa que aplica, de modo que la suma de causas iguala el total descartado.
    """
    nuevos = mascara & ~ya_descartado
    resumen.descartes[causa] += int(nuevos.sum())
    return ya_descartado | nuevos


def aplicar_qc(
    df: pd.DataFrame,
    esquema_soportado: int = 1,
    devolver_marcas: bool = False,
) -> tuple[pd.DataFrame, ResumenQC]:
    """Aplica los criterios de rechazo y devuelve los registros aceptados.

    Parameters
    ----------
    df
        Registros crudos, tal como los entrega `ingest.descargar`.
    esquema_soportado
        Versión de esquema admitida. Cualquier otra se rechaza sin interpretar.
    devolver_marcas
        Si es True, agrega la columna booleana `qc_ok` en lugar de filtrar.

    Returns
    -------
    (DataFrame, ResumenQC)
    """
    resumen = ResumenQC(n_entrada=len(df))
    if df.empty:
        return df.copy(), resumen

    d = df.copy().sort_values("t_fin", kind="stable").reset_index(drop=True)
    malo = pd.Series(False, index=d.index)

    # 1. Esquema. Se rechaza lo desconocido en vez de adivinar su semántica.
    if "esquema" in d.columns:
        malo = _marcar(
            d["esquema"] != esquema_soportado, resumen, "esquema_desconocido", malo
        )
    else:
        malo = _marcar(
            pd.Series(True, index=d.index), resumen, "esquema_desconocido", malo
        )

    # 2. Timestamp. Sin hora sincronizada el intervalo no es ubicable en el tiempo.
    malo = _marcar(d["t_fin"].isna(), resumen, "sin_timestamp", malo)

    # 3. Estado de sensores declarado por el propio firmware.
    caido = pd.Series(False, index=d.index)
    for col in ("diag.aht", "diag.bmp"):
        if col in d.columns:
            caido |= d[col] != True  # noqa: E712 — comparación explícita, hay NaN
    malo = _marcar(caido, resumen, "sensor_caido", malo)

    # 4. Completitud del muestreo.
    if "temp_c.n" in d.columns:
        malo = _marcar(
            d["temp_c.n"].fillna(0) < MUESTRAS_MINIMAS_CLIMA,
            resumen,
            "muestras_insuficientes",
            malo,
        )

    # 5. Plausibilidad física.
    fuera = pd.Series(False, index=d.index)
    for col, (lo, hi) in RANGOS.items():
        if col in d.columns:
            v = d[col]
            fuera |= v.isna() | (v < lo) | (v > hi)
    malo = _marcar(fuera, resumen, "fuera_de_rango", malo)

    # 6. Intervalos que contienen un reinicio. El primer intervalo tras un
    #    arranque es parcial por construcción: el acumulador partió a mitad.
    #    No se aplica al primer registro de la serie, porque no hay evidencia
    #    de que la serie empiece en un arranque; si además fuera parcial, el
    #    criterio de muestras insuficientes lo captura.
    if "boot" in d.columns and "seq" in d.columns:
        primer_tras_reinicio = (d["boot"] != d["boot"].shift(1)) & (d["seq"] == 1)
        primer_tras_reinicio.iloc[0] = False
        malo = _marcar(primer_tras_reinicio, resumen, "intervalo_con_reinicio", malo)

    # 7. Duplicados por timestamp. Se conserva el primero.
    malo = _marcar(d["t_fin"].duplicated(keep="first"), resumen, "duplicado", malo)

    # Marca por variable: sonido saturado. No descarta el registro, porque la
    # saturación del micrófono no compromete temperatura, humedad ni presión.
    if {"son.clip", "son.n"} <= set(d.columns):
        d["son.qc_ok"] = ~sonido_saturado(d)
        resumen.marcas["son_saturado"] = int((~d["son.qc_ok"] & ~malo).sum())

    if devolver_marcas:
        d["qc_ok"] = ~malo
        resumen.n_salida = int((~malo).sum())
        return d, resumen

    limpio = d.loc[~malo].reset_index(drop=True)
    resumen.n_salida = len(limpio)
    return limpio, resumen


# Causas de reinicio que no implican falla del firmware. Las del ESP8266 se
# informan como texto ("Power On", "External System"); las del ESP32, como
# código numérico (1 = encendido, 3 = reinicio por software, 5 = salida de
# sueño profundo). La comparación ignora mayúsculas: el firmware informa
# "Power On" y una comparación exacta con "Power on" lo contaba como espontáneo.
CAUSAS_INDUCIDAS = {"external system", "power on", "deep-sleep wake", "1", "3", "5"}

# Causas que, al cerrar una interrupción, indican pérdida de alimentación.
# En el ESP8266 "External System" corresponde a un arranque por el pin de
# reset/habilitación, que es también lo que produce el regreso de la energía
# en esta placa. La atribución es por tanto una inferencia: el nodo no mide su
# alimentación. Ver docs/04-respaldo-energetico.md.
CAUSAS_ENERGIA = {"external system", "power on", "1"}


def es_reinicio_inducido(causa: object) -> bool:
    return str(causa).strip().lower() in CAUSAS_INDUCIDAS


def clasificar_interrupciones(df: pd.DataFrame, intervalo_s: int = 300) -> pd.DataFrame:
    """Interrupciones del registro con su causa probable.

    Opera sobre los registros crudos, no sobre los aceptados por el control de
    calidad: un intervalo descartado existió y no es una interrupción.

    Categorías:

    - ``energia``: la serie se reanuda con un arranque nuevo cuya causa es de
      encendido. Inferencia (ver `CAUSAS_ENERGIA`).
    - ``firmware``: la serie se reanuda con un arranque nuevo por excepción o
      watchdog.
    - ``sin_reinicio``: el mismo arranque continúa tras el hueco; el nodo
      siguió energizado y los intervalos se perdieron por otra vía.

    Returns
    -------
    DataFrame con ``inicio``, ``fin`` (último registro antes y primero después),
    ``duracion_h``, ``intervalos_faltantes``, ``arranques`` (arranques nuevos
    entre ambos), ``causa_reinicio`` y ``categoria``.
    """
    columnas = ["inicio", "fin", "duracion_h", "intervalos_faltantes",
                "arranques", "causa_reinicio", "categoria"]
    if len(df) < 2 or "t_fin" not in df.columns:
        return pd.DataFrame(columns=columnas)

    d = df.dropna(subset=["t_fin"]).sort_values("t_fin").drop_duplicates("t_fin")
    d = d.reset_index(drop=True)
    delta = d["t_fin"].diff().dt.total_seconds()
    idx = delta[delta > intervalo_s * 1.5].index

    filas = []
    for i in idx:
        antes, despues = d.loc[i - 1], d.loc[i]
        arranques = 0
        if "boot" in d.columns and pd.notna(antes["boot"]) and pd.notna(despues["boot"]):
            arranques = int(despues["boot"]) - int(antes["boot"])
        causa = despues.get("diag.reset") if arranques else None
        if arranques <= 0:
            categoria = "sin_reinicio"
        elif str(causa).strip().lower() in CAUSAS_ENERGIA:
            categoria = "energia"
        else:
            categoria = "firmware"
        filas.append({
            "inicio": antes["t_fin"],
            "fin": despues["t_fin"],
            "duracion_h": float(delta[i]) / 3600.0,
            "intervalos_faltantes": int(round(delta[i] / intervalo_s)) - 1,
            "arranques": max(arranques, 0),
            "causa_reinicio": causa,
            "categoria": categoria,
        })
    return pd.DataFrame(filas, columns=columnas)


def sonido_saturado(
    df: pd.DataFrame, fraccion_maxima: float = FRACCION_MAXIMA_CLIP
) -> pd.Series:
    """Intervalos cuya fracción de bloques saturados excede `fraccion_maxima`.

    Un intervalo sin bloques (`son.n` = 0 o ausente) se considera saturado:
    no hay evidencia de que el nivel reportado sea válido.
    """
    n = pd.to_numeric(df["son.n"], errors="coerce")
    clip = pd.to_numeric(df["son.clip"], errors="coerce").fillna(0)
    fraccion = clip / n.where(n > 0)
    return fraccion.isna() | (fraccion > fraccion_maxima)


def detectar_huecos(df: pd.DataFrame, intervalo_s: int = 300) -> pd.DataFrame:
    """Identifica discontinuidades en la serie de intervalos.

    Un hueco no es un registro descartado: es un registro que nunca existió.
    Ambos afectan la completitud y deben reportarse por separado.
    """
    if len(df) < 2:
        return pd.DataFrame(
            columns=["inicio", "fin", "duracion_s", "intervalos_faltantes"]
        )

    t = df["t_fin"].sort_values().reset_index(drop=True)
    delta = t.diff().dt.total_seconds()
    idx = delta[delta > intervalo_s * 1.5].index

    return pd.DataFrame(
        {
            "inicio": t[idx - 1].to_numpy(),
            "fin": t[idx].to_numpy(),
            "duracion_s": delta[idx].to_numpy(),
            "intervalos_faltantes": (delta[idx] / intervalo_s - 1)
            .round()
            .astype(int)
            .to_numpy(),
        }
    )


def completitud(df: pd.DataFrame, intervalo_s: int = 300) -> dict[str, float]:
    """Fracción de intervalos efectivamente presentes sobre los esperados."""
    if df.empty:
        return {"esperados": 0, "presentes": 0, "completitud": 0.0}

    t0, t1 = df["t_fin"].min(), df["t_fin"].max()
    esperados = int((t1 - t0).total_seconds() / intervalo_s) + 1
    return {
        "esperados": esperados,
        "presentes": len(df),
        "completitud": len(df) / esperados if esperados else 0.0,
    }


def diagnostico_estabilidad(df: pd.DataFrame) -> dict[str, object]:
    """Métricas de salud del nodo para la prueba de estabilidad.

    No evalúa la calidad de la medición sino la del instrumento: si el sistema
    se degrada con el tiempo, cualquier caracterización posterior es inválida.
    """
    out: dict[str, object] = {}

    if "diag.heap" in df.columns and len(df) > 2:
        # Solo registros con timestamp y heap válidos: la regresión no admite NaN.
        v = df[["t_fin", "diag.heap"]].dropna()
        if len(v) > 2:
            h = v["diag.heap"].astype(float).to_numpy()
            out["heap_min"] = float(h.min())
            out["heap_max"] = float(h.max())
            # Pendiente por hora: una fuga produce deriva negativa sostenida.
            horas = (
                (v["t_fin"] - v["t_fin"].min()).dt.total_seconds() / 3600.0
            ).to_numpy()
            if horas[-1] > 0:
                out["heap_pendiente_bytes_hora"] = float(np.polyfit(horas, h, 1)[0])

    if "diag.frag" in df.columns:
        out["frag_max_pct"] = float(df["diag.frag"].max())

    if "boot" in df.columns:
        out["n_arranques"] = int(df["boot"].nunique())

    if "diag.reset" in df.columns:
        causas = df.groupby("boot")["diag.reset"].first().value_counts()
        out["causas_reset"] = causas.to_dict()
        # Cualquier causa distinta de un reinicio inducido es un incidente.
        out["reinicios_espontaneos"] = int(
            sum(n for c, n in causas.items() if not es_reinicio_inducido(c))
        )
        # Arranques que no llegaron a cerrar un intervalo: el contador `boot`
        # salta. Indican ciclos de encendido breves (red eléctrica inestable o
        # reinicios en bucle) que no dejan registro propio.
        boots = pd.to_numeric(df["boot"], errors="coerce").dropna().astype(int)
        if len(boots):
            vistos = boots.unique()
            out["arranques_sin_registro"] = int(vistos.max() - vistos.min() + 1 - len(vistos))

    if "diag.rssi" in df.columns:
        r = pd.to_numeric(df["diag.rssi"], errors="coerce")
        centinela = r > RSSI_MAXIMO_FISICO
        r = r.mask(centinela)
        out["rssi_mediana"] = float(r.median()) if r.notna().any() else None
        out["rssi_min"] = float(r.min()) if r.notna().any() else None
        out["rssi_centinela"] = int(centinela.sum())
        # Sin red: RSSI ausente o centinela de "no asociado".
        out["intervalos_sin_red"] = int(r.isna().sum())

    if {"son.clip", "son.n"} <= set(df.columns) and len(df):
        sat = sonido_saturado(df)
        out["sonido_saturado_pct"] = float(100.0 * sat.mean())

    if "temp_c.n" in df.columns:
        out["muestras_moda"] = int(df["temp_c.n"].mode().iloc[0])
        out["muestras_min"] = int(df["temp_c.n"].min())

    return out
