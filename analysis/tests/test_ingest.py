"""Pruebas del acceso a Firebase sin red: se sustituye `requests.get`."""

from __future__ import annotations

import pandas as pd
import pytest

from uestation import ingest


class _Respuesta:
    def __init__(self, payload):
        self._payload = payload

    def raise_for_status(self) -> None:
        pass

    def json(self):
        return self._payload


def _payload(n: int, esquema: int = 1) -> dict:
    t0 = 1_789_500_000
    return {
        str(t0 + 300 * i): {"t_fin": t0 + 300 * i, "esquema": esquema, "temp_c": {"prom": 15.0}}
        for i in range(n)
    }


@pytest.fixture
def falso_get(monkeypatch):
    llamadas: list[dict] = []

    def instalar(payload):
        def get(url, params=None, timeout=None):
            llamadas.append({"url": url, "params": params})
            return _Respuesta(payload)

        monkeypatch.setattr(ingest.requests, "get", get)
        return llamadas

    return instalar


def test_limite_por_defecto_cubre_campanias_largas():
    # 288 intervalos diarios: el límite debe cubrir varios meses de operación.
    assert ingest.LIMITE_DEFECTO >= 288 * 180


def test_descargar_usa_limite_por_defecto(falso_get):
    llamadas = falso_get(_payload(3))
    ingest.descargar("https://x", "nodo", "s")
    assert llamadas[0]["params"]["limitToLast"] == ingest.LIMITE_DEFECTO


def test_descargar_ordena_y_convierte_tiempo(falso_get):
    p = _payload(5)
    falso_get(dict(reversed(list(p.items()))))
    df = ingest.descargar("https://x", "nodo", "s")
    assert len(df) == 5
    assert isinstance(df["t_fin"].dtype, pd.DatetimeTZDtype)
    assert df["t_fin"].is_monotonic_increasing


def test_advierte_si_alcanza_el_limite(falso_get):
    falso_get(_payload(10))
    with pytest.warns(ingest.SerieRecortadaWarning):
        ingest.descargar("https://x", "nodo", "s", limite=10)


def test_rechaza_esquema_desconocido(falso_get):
    falso_get(_payload(3, esquema=2))
    with pytest.raises(ValueError, match="esquema"):
        ingest.descargar("https://x", "nodo", "s")


def test_sin_credenciales_falla_explicitamente():
    with pytest.raises(RuntimeError, match="FIREBASE"):
        ingest.descargar("", "nodo", "")


def test_respuesta_vacia(falso_get):
    falso_get(None)
    assert ingest.descargar("https://x", "nodo", "s").empty


# --- Descarga incremental -----------------------------------------------------

T0 = 1_789_500_000


def _registros(epochs, valor: float = 15.0) -> dict:
    return {str(e): {"t_fin": e, "esquema": 1, "temp_c": {"prom": valor}} for e in epochs}


@pytest.fixture
def base_simulada(monkeypatch):
    """Sustituye la base por un diccionario y aplica startAt / limitToLast."""
    base: dict = {}
    llamadas: list[dict] = []

    def get(url, params=None, timeout=None):
        llamadas.append(dict(params))
        claves = sorted(base)
        if "startAt" in params:
            desde = params["startAt"].strip('"')
            claves = [k for k in claves if k >= desde]
        if "limitToLast" in params:
            claves = claves[-params["limitToLast"]:]
        return _Respuesta({k: base[k] for k in claves})

    monkeypatch.setattr(ingest.requests, "get", get)
    return base, llamadas


def test_primera_vez_descarga_completa(base_simulada, tmp_path):
    base, llamadas = base_simulada
    base.update(_registros(range(T0, T0 + 300 * 10, 300)))
    r = ingest.actualizar("https://x", "nodo", "s", tmp_path / "r.parquet")
    assert r.completa and r.n_nuevos == 10
    assert "limitToLast" in llamadas[0]
    assert (tmp_path / "r.parquet").exists()


def test_segunda_vez_solo_pide_lo_reciente(base_simulada, tmp_path):
    base, llamadas = base_simulada
    almacen = tmp_path / "r.parquet"
    base.update(_registros(range(T0, T0 + 300 * 2000, 300)))
    ingest.actualizar("https://x", "nodo", "s", almacen)

    base.update(_registros(range(T0 + 300 * 2000, T0 + 300 * 2010, 300)))
    r = ingest.actualizar("https://x", "nodo", "s", almacen, solape_s=3600)
    assert not r.completa
    assert r.n_nuevos == 10
    assert r.n_descargados == 10 + 13  # nuevos + 1 h de solape (12 intervalos + el último)
    assert len(r.df) == 2010
    assert r.df["t_fin"].is_unique and r.df["t_fin"].is_monotonic_increasing


def test_recupera_registros_tardios_de_la_cola(base_simulada, tmp_path):
    """Un registro que llega tarde con clave anterior al último se recupera si cae en el solape."""
    base, _ = base_simulada
    almacen = tmp_path / "r.parquet"
    epochs = list(range(T0, T0 + 300 * 100, 300))
    tardio = epochs.pop(95)  # el nodo lo tenía en cola cuando se descargó
    base.update(_registros(epochs))
    ingest.actualizar("https://x", "nodo", "s", almacen)

    base.update(_registros([tardio]))
    r = ingest.actualizar("https://x", "nodo", "s", almacen, solape_s=3600)
    assert r.n_nuevos == 1
    assert len(r.df) == 100


def test_sin_solape_se_pierde_el_tardio(base_simulada, tmp_path):
    """Documenta por qué el solape es necesario."""
    base, _ = base_simulada
    almacen = tmp_path / "r.parquet"
    epochs = list(range(T0, T0 + 300 * 100, 300))
    tardio = epochs.pop(95)
    base.update(_registros(epochs))
    ingest.actualizar("https://x", "nodo", "s", almacen)
    base.update(_registros([tardio]))
    r = ingest.actualizar("https://x", "nodo", "s", almacen, solape_s=0)
    assert r.n_nuevos == 0


def test_semilla_evita_la_descarga_completa(base_simulada, tmp_path):
    base, llamadas = base_simulada
    base.update(_registros(range(T0, T0 + 300 * 50, 300)))
    semilla = tmp_path / "cache.parquet"
    ingest.descargar("https://x", "nodo", "s").to_parquet(semilla, index=False)
    llamadas.clear()

    r = ingest.actualizar("https://x", "nodo", "s", tmp_path / "r.parquet", semilla=semilla)
    assert not r.completa
    assert "startAt" in llamadas[0]
    assert len(r.df) == 50


def test_completo_reescribe_el_almacen(base_simulada, tmp_path):
    base, llamadas = base_simulada
    almacen = tmp_path / "r.parquet"
    base.update(_registros(range(T0, T0 + 300 * 20, 300)))
    ingest.actualizar("https://x", "nodo", "s", almacen)
    r = ingest.actualizar("https://x", "nodo", "s", almacen, completo=True)
    assert r.completa and len(r.df) == 20
    assert "limitToLast" in llamadas[-1]


def test_la_version_descargada_prevalece():
    previo = pd.DataFrame({"t_fin": pd.to_datetime([T0], unit="s", utc=True), "x": [1.0]})
    nuevo = pd.DataFrame({"t_fin": pd.to_datetime([T0], unit="s", utc=True), "x": [2.0]})
    assert ingest.fusionar(previo, nuevo)["x"].tolist() == [2.0]


def test_ruta_del_almacen(tmp_path):
    assert ingest.ruta_almacen("ues-x", tmp_path) == (
        tmp_path / "data" / "bronze" / "ues-x" / "registros.parquet"
    )
