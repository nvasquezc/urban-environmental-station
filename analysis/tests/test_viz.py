"""Pruebas de las figuras de publicación.

No se verifica la apariencia sino las propiedades verificables: que los
estadísticos anotados sean correctos, que los elementos obligatorios estén
presentes y que la paleta sea la declarada.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
import pytest

from uestation.viz import (
    OKABE_ITO,
    SECUENCIA,
    fig_bland_altman,
    fig_boxplot_estratificado,
    fig_diagnostico_nodo,
    fig_dispersion_ajuste,
    fig_evolucion_coeficientes,
    fig_residual_vs_covariable,
    fig_serie_temporal,
)


@pytest.fixture
def pares():
    """Pares estación-referencia con sesgo conocido de +0.50 °C."""
    rng = np.random.default_rng(42)
    ref = np.linspace(12.0, 26.0, 300)
    est = ref + 0.50 + rng.normal(0, 0.12, 300)
    return pd.DataFrame({"referencia": ref, "estacion": est})


@pytest.fixture
def serie():
    t = pd.date_range("2026-09-15", periods=288, freq="5min", tz="UTC")
    prom = 19.0 + 3.0 * np.sin(np.linspace(0, 2 * np.pi, 288))
    return pd.DataFrame({
        "t_fin": t,
        "temp_c.prom": prom,
        "temp_c.min": prom - 0.3,
        "temp_c.max": prom + 0.3,
        "temp_c.n": 149,
        "hr_pct.prom": 62.0,
        "diag.heap": 6656,
        "diag.rssi": -67.0,
        "boot": 1,
    })


class TestPaleta:
    def test_okabe_ito_completa(self):
        assert len(OKABE_ITO) == 9
        assert all(c.startswith("#") and len(c) == 7 for c in OKABE_ITO.values())

    def test_secuencia_sin_repeticiones(self):
        assert len(set(SECUENCIA)) == len(SECUENCIA)


class TestSerieTemporal:
    def test_devuelve_figura(self, serie):
        assert isinstance(fig_serie_temporal(serie), go.Figure)

    def test_banda_presente(self, serie):
        f = fig_serie_temporal(serie, mostrar_banda=True)
        assert any(t.fill == "tonexty" for t in f.data)

    def test_banda_omitible(self, serie):
        f = fig_serie_temporal(serie, mostrar_banda=False)
        assert len(f.data) == 1

    def test_declara_sin_calibrar(self, serie):
        f = fig_serie_temporal(serie, cal="sin-calibrar")
        assert any("SIN CALIBRAR" in a.text for a in f.layout.annotations)

    def test_declara_campania(self, serie):
        f = fig_serie_temporal(serie, cal="2026-11-rmcab")
        assert any("2026-11-rmcab" in a.text for a in f.layout.annotations)


class TestDispersion:
    def test_incluye_linea_identidad(self, pares):
        f = fig_dispersion_ajuste(pares, "estacion", "referencia")
        assert any(t.name == "identidad (1:1)" for t in f.data)

    def test_anota_pendiente_correcta(self, pares):
        f = fig_dispersion_ajuste(pares, "estacion", "referencia")
        texto = f.layout.annotations[0].text
        assert "y = 0.9" in texto or "y = 1.0" in texto
        assert "R² = 0.99" in texto

    def test_ejes_a_igual_escala(self, pares):
        """Sin escala común, una desviación de la identidad se ve distorsionada."""
        f = fig_dispersion_ajuste(pares, "estacion", "referencia")
        assert f.layout.yaxis.scaleanchor == "x"

    def test_rechaza_muestra_insuficiente(self):
        d = pd.DataFrame({"a": [1.0, 2.0], "b": [1.0, 2.0]})
        with pytest.raises(ValueError):
            fig_dispersion_ajuste(d, "a", "b")


class TestBlandAltman:
    def test_sesgo_correcto(self, pares):
        f = fig_bland_altman(pares, "estacion", "referencia")
        textos = [s.text for s in f.layout.shapes if hasattr(s, "text")]
        anot = [a.text for a in f.layout.annotations]
        assert any("+0.4" in t or "+0.5" in t for t in anot + textos if t)

    def test_tres_lineas_de_referencia(self, pares):
        f = fig_bland_altman(pares, "estacion", "referencia")
        horizontales = [s for s in f.layout.shapes if s.type == "line"]
        assert len(horizontales) >= 3

    def test_incluye_tendencia(self, pares):
        f = fig_bland_altman(pares, "estacion", "referencia")
        assert any("tendencia" in (t.name or "") for t in f.data)

    def test_rechaza_muestra_insuficiente(self):
        d = pd.DataFrame({"a": [1.0], "b": [1.0]})
        with pytest.raises(ValueError):
            fig_bland_altman(d, "a", "b")


class TestResidual:
    def test_linea_en_cero(self, pares):
        d = pares.copy()
        d["residual"] = d["estacion"] - d["referencia"]
        d["hr"] = np.linspace(40, 90, len(d))
        f = fig_residual_vs_covariable(d, "residual", "hr")
        assert any(s.type == "line" and s.y0 == 0 for s in f.layout.shapes)

    def test_media_movil_presente(self, pares):
        d = pares.copy()
        d["residual"] = d["estacion"] - d["referencia"]
        d["hr"] = np.linspace(40, 90, len(d))
        f = fig_residual_vs_covariable(d, "residual", "hr")
        assert any("media móvil" in (t.name or "") for t in f.data)


class TestEvolucionCoeficientes:
    def test_barras_de_error(self):
        d = pd.DataFrame({
            "bloque": [1, 2, 3, 4],
            "pendiente": [1.002, 0.998, 0.995, 0.991],
            "ic_inf": [0.996, 0.992, 0.989, 0.985],
            "ic_sup": [1.008, 1.004, 1.001, 0.997],
            "unidad": ["ues-01"] * 4,
        })
        f = fig_evolucion_coeficientes(d)
        assert f.data[0].error_y.array is not None

    def test_varias_unidades_con_marcadores_distintos(self):
        d = pd.DataFrame({
            "bloque": [1, 2] * 3,
            "pendiente": [1.0, 0.99] * 3,
            "ic_inf": [0.99, 0.98] * 3,
            "ic_sup": [1.01, 1.00] * 3,
            "unidad": ["A", "A", "B", "B", "C", "C"],
        })
        f = fig_evolucion_coeficientes(d)
        simbolos = {t.marker.symbol for t in f.data}
        assert len(f.data) == 3
        assert len(simbolos) == 3


class TestBoxplotEstratificado:
    def test_una_caja_por_estrato(self):
        rng = np.random.default_rng(0)
        d = pd.DataFrame({
            "error": rng.normal(0.3, 0.1, 400),
            "franja": ["madrugada", "mañana", "tarde", "noche"] * 100,
        })
        f = fig_boxplot_estratificado(d, "error")
        assert len(f.data) == 4

    def test_umbral_visible(self):
        d = pd.DataFrame({"error": [0.1, 0.2, 0.3], "franja": ["a", "a", "b"]})
        f = fig_boxplot_estratificado(d, "error", umbral=0.5)
        assert any(s.type == "line" for s in f.layout.shapes)


class TestDiagnostico:
    def test_tres_paneles(self, serie):
        f = fig_diagnostico_nodo(serie)
        assert len(f.data) == 3

    def test_marca_reinicios(self, serie):
        d = serie.copy()
        d.loc[100:, "boot"] = 2
        f = fig_diagnostico_nodo(d)
        assert len(f.layout.shapes) >= 1


def test_fig_acf_no_recorta_valores_negativos():
    """El eje vertical debe contener el mínimo de la ACF, sea cual sea."""
    from dashboard.figuras import fig_acf

    rezagos = np.arange(0, 289)
    acf = pd.DataFrame({
        "rezago": rezagos,
        "acf": np.cos(2 * np.pi * rezagos / 288) * np.exp(-rezagos / 400),
        "banda": 0.03,
    })
    fig = fig_acf(acf, {"minutos": 135.0})
    lo, hi = fig.layout.yaxis.range
    assert lo < acf["acf"].min() and hi >= 1.0


class TestHuecosEnFiguras:
    """Las interrupciones del registro no deben dibujarse como datos."""

    @staticmethod
    def _serie_con_hueco():
        t = pd.date_range("2026-10-01", periods=200, freq="5min", tz="UTC")
        t = t.delete(range(80, 140))  # 5 h sin registro
        return t.to_numpy(), np.linspace(0.0, 1.0, len(t))

    def test_inserta_un_nan_por_hueco(self):
        from dashboard.figuras import cortar_huecos

        t, y = self._serie_con_hueco()
        t2, y2 = cortar_huecos(t, y)
        assert len(t2) == len(t) + 1
        assert np.isnan(y2).sum() == 1
        i = int(np.flatnonzero(np.isnan(y2))[0])
        assert t2[i - 1] < t2[i] < t2[i + 1]

    def test_serie_continua_no_cambia(self):
        from dashboard.figuras import cortar_huecos

        t = pd.date_range("2026-10-01", periods=50, freq="5min", tz="UTC").to_numpy()
        y = np.arange(50.0)
        t2, y2 = cortar_huecos(t, y)
        assert len(t2) == 50 and not np.isnan(y2).any()

    def test_rellenos_no_cruzan_el_hueco(self):
        """Cada capa del degradado es un polígono por tramo, separados por None."""
        from dashboard.figuras import _degradado, cortar_huecos

        t, y = self._serie_con_hueco()
        t2, sup, inf = cortar_huecos(t, y + 1.0, y)
        fig = go.Figure()
        _degradado(fig, t2, sup, inf, (0, 0, 0), capas=2)
        assert len(fig.data) == 2
        for traza in fig.data:
            assert traza.fill == "toself"
            assert list(traza.x).count(None) == 2  # dos tramos


class TestFiguraInterrupciones:
    @staticmethod
    def _interrupciones():
        t = pd.Timestamp("2026-10-04 06:35", tz="UTC")
        return pd.DataFrame({
            "inicio": [t, t + pd.Timedelta(days=10)],
            "fin": [t + pd.Timedelta(hours=14), t + pd.Timedelta(days=10, minutes=20)],
            "duracion_h": [14.0, 1 / 3],
            "intervalos_faltantes": [167, 3],
            "arranques": [2, 1],
            "causa_reinicio": ["External System", "Exception"],
            "categoria": ["energia", "firmware"],
        })

    def test_una_traza_por_causa_y_linea_de_autonomia(self):
        from dashboard.figuras import AUTONOMIA_DISENO_H, fig_interrupciones

        fig = fig_interrupciones(self._interrupciones())
        nombres = {t.name for t in fig.data}
        assert nombres == {"Sin alimentación", "Reinicio del firmware"}
        assert any(abs(s.y0 - AUTONOMIA_DISENO_H) < 1e-9 for s in fig.layout.shapes)
        assert fig.layout.yaxis.range[1] > AUTONOMIA_DISENO_H

    def test_descomposicion_sombrea_las_interrupciones(self):
        from dashboard.figuras import fig_descomposicion
        from uestation.decompose import ajustar_ciclo_diurno

        t = pd.date_range("2026-10-01", periods=288 * 6, freq="5min", tz="UTC")
        h = t.tz_convert("America/Bogota").hour
        df = pd.DataFrame({"t_fin": t, "temp_c.prom": 19 + 3 * np.sin(2 * np.pi * h / 24)})
        d = ajustar_ciclo_diurno(df, "temp_c.prom")
        fig = fig_descomposicion(d, interrupciones=self._interrupciones())
        rects = [s for s in fig.layout.shapes if s.type == "rect"]
        assert len(rects) >= 2
        assert "Sin alimentación" in {t.name for t in fig.data}

    def test_sin_interrupciones(self):
        from dashboard.figuras import fig_interrupciones

        assert fig_interrupciones(pd.DataFrame()).layout.annotations
