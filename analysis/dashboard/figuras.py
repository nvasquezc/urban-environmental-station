"""Figuras del tablero, adaptadas a fondo oscuro.

Las áreas se rellenan con degradado simulado mediante capas de transparencia
decreciente: Plotly no admite degradados nativos en rellenos, de modo que el
efecto se construye superponiendo trazas con opacidad graduada.

Todas las operaciones numéricas se realizan sobre arrays de numpy y no sobre
Series: la alineación automática por índice de pandas introduce valores nulos
cuando los operandos provienen de objetos con índices distintos.
"""

from __future__ import annotations

import numpy as np
import pandas as pd
import plotly.graph_objects as go
from plotly.subplots import make_subplots

from uestation.decompose import Descomposicion

TZ = "America/Bogota"

# Paleta de la consola
VIOLETA = "#7C6CF6"
CIAN = "#22C7E8"
VERDE = "#2DD4A7"
ROSA = "#F472B6"
AMBAR = "#FBBF24"
ROJO = "#FB7185"

TEXTO = "#EAF0FB"
TEXTO_MED = "#93A3C4"
TEXTO_BAJO = "#64749A"
REJILLA = "rgba(42,55,87,0.55)"

# Interrupciones del registro por causa. Par validado sobre el fondo oscuro
# (#1A2542) con scripts/validate_palette.js de la guía de visualización:
# banda de luminosidad, croma, separación CVD ΔE 8.7 y contraste >= 3:1. El
# gris es neutro (causa no atribuida), no una identidad de serie. Cada banda
# lleva además etiqueta de texto: el color nunca es la única codificación.
INTERRUPCION = {
    "energia": ("#EF5B73", "Sin alimentación"),
    "firmware": ("#D08F10", "Reinicio del firmware"),
    "sin_reinicio": ("#64749A", "Sin registro, nodo activo"),
}

# Autonomía de diseño del respaldo energético (docs/04-respaldo-energetico.md).
AUTONOMIA_DISENO_H = 36.0

# Plotly sustituyó las trazas Mapbox por trazas MapLibre a partir de 5.24.
# Se detecta la disponibilidad para mantener compatibilidad en ambas ramas.
_MAPLIBRE = hasattr(go, "Scattermap")

BASE = {
    "template": "plotly_dark",
    "paper_bgcolor": "rgba(0,0,0,0)",
    "plot_bgcolor": "rgba(0,0,0,0)",
    "font": {"family": "Inter, Segoe UI, Arial, sans-serif",
             "size": 11, "color": TEXTO_MED},
    "margin": {"l": 48, "r": 18, "t": 18, "b": 38},
    "hoverlabel": {"bgcolor": "#1A2542", "bordercolor": "#2A3757",
                   "font": {"color": TEXTO, "size": 11}},
}


def _sin_margen(alto: int, **extra) -> dict:
    """Combina la configuración base con sobrescrituras puntuales."""
    cfg = {k: v for k, v in BASE.items() if k != "margin"}
    cfg["height"] = alto
    cfg.update(extra)
    return cfg


def _ejes(fig: go.Figure) -> go.Figure:
    fig.update_xaxes(showgrid=False, zeroline=False, showline=False,
                     color=TEXTO_BAJO)
    fig.update_yaxes(showgrid=True, gridcolor=REJILLA, gridwidth=1,
                     zeroline=False, showline=False, color=TEXTO_BAJO)
    return fig


def _degradado(fig, x, y_sup, y_inf, color_rgb, capas=5, alpha_max=0.30, **kw):
    """Simula un relleno degradado mediante capas de opacidad decreciente.

    Cada capa es un polígono cerrado (`fill="toself"`) por tramo continuo de la
    serie. Un relleno `tonexty` uniría los tramos a través de los huecos del
    registro y dibujaría cuñas sobre períodos sin medición.
    """
    r, g, b = color_rgb
    xv = np.asarray(x)
    sup = np.asarray(y_sup, dtype=float)
    inf = np.asarray(y_inf, dtype=float)

    validos = ~(np.isnan(sup) | np.isnan(inf))
    cortes = np.flatnonzero(np.diff(validos.astype(int)) != 0) + 1
    tramos = [t for t in np.split(np.arange(len(xv)), cortes) if t.size and validos[t[0]]]

    for i in range(capas):
        f = (i + 1) / capas
        y_mid = inf + (sup - inf) * f
        alpha = alpha_max * (1 - i / capas) ** 1.4
        px: list = []
        py: list = []
        for t in tramos:
            px += list(xv[t]) + list(xv[t][::-1]) + [None]
            py += list(y_mid[t]) + list(inf[t][::-1]) + [None]
        fig.add_trace(go.Scatter(
            x=px, y=py, mode="lines", line={"width": 0},
            fill="toself", fillcolor=f"rgba({r},{g},{b},{alpha:.3f})",
            showlegend=False, hoverinfo="skip"), **kw)
    return fig


def _area_a_cero(fig, x, y, color_rgb, alpha, **kw):
    """Relleno entre la curva y cero que respeta los huecos del registro.

    `fill="tozeroy"` cierra el área a través de los NaN; aquí se dibuja un
    polígono por tramo continuo.
    """
    y = np.asarray(y, dtype=float)
    cero = np.where(np.isnan(y), np.nan, 0.0)
    return _degradado(fig, x, y, cero, color_rgb, capas=1, alpha_max=alpha, **kw)


def cortar_huecos(t, *series, factor: float = 1.5):
    """Inserta un punto NaN en cada interrupción del registro.

    Plotly une con una recta los puntos consecutivos aunque entre ellos falten
    horas o días: una interrupción de 30 h se dibuja como una transición suave
    que nunca se midió. Un NaN en medio de cada hueco corta la línea y el
    relleno. Se considera hueco todo salto mayor que `factor` veces el paso
    mediano de la serie.
    """
    tv = np.asarray(t)
    arrs = [np.asarray(y, dtype=float) for y in series]
    if len(tv) < 3:
        return (tv, *arrs)

    dt = np.diff(tv).astype("timedelta64[s]").astype(float)
    paso = float(np.median(dt))
    if paso <= 0:
        return (tv, *arrs)
    huecos = np.flatnonzero(dt > factor * paso)
    if huecos.size == 0:
        return (tv, *arrs)

    medios = tv[huecos] + (tv[huecos + 1] - tv[huecos]) / 2
    t_out = np.insert(tv, huecos + 1, medios)
    out = [np.insert(y, huecos + 1, np.nan) for y in arrs]
    return (t_out, *out)


def _rgba(hex_color: str, alpha: float) -> str:
    h = hex_color.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) for i in (0, 2, 4))
    return f"rgba({r},{g},{b},{alpha:.2f})"


def _marcar_interrupciones(fig: go.Figure, interr: pd.DataFrame | None,
                           etiqueta_desde_h: float = 6.0) -> go.Figure:
    """Sombrea cada interrupción del registro según su causa.

    Las bandas cubren todas las filas del subplot. Las interrupciones de al
    menos `etiqueta_desde_h` horas llevan su duración escrita; las causas
    presentes se agregan a la leyenda.
    """
    if interr is None or interr.empty:
        return fig
    d = interr.sort_values("inicio").reset_index(drop=True)
    presentes = []
    for _, r in d.iterrows():
        color, _ = INTERRUPCION.get(r["categoria"], INTERRUPCION["sin_reinicio"])
        fig.add_vrect(x0=r["inicio"].tz_convert(TZ), x1=r["fin"].tz_convert(TZ),
                      fillcolor=_rgba(color, 0.22), line_width=0,
                      layer="below", row="all", col=1)
        if r["categoria"] not in presentes:
            presentes.append(r["categoria"])

    # Etiquetas: interrupciones separadas por menos de 2 h se rotulan como un
    # solo episodio (el 4 y 5 de octubre el nodo volvió un intervalo entre dos
    # cortes), para que los rótulos no se superpongan.
    grupos: list[list[int]] = []
    for i in range(len(d)):
        if grupos and (d.loc[i, "inicio"] - d.loc[grupos[-1][-1], "fin"]) < pd.Timedelta(hours=2):
            grupos[-1].append(i)
        else:
            grupos.append([i])
    for g in grupos:
        horas = float(d.loc[g, "duracion_h"].sum())
        if horas < etiqueta_desde_h:
            continue
        x0 = d.loc[g[0], "inicio"].tz_convert(TZ)
        x1 = d.loc[g[-1], "fin"].tz_convert(TZ)
        fig.add_annotation(
            x=x0 + (x1 - x0) / 2, y=1.0, xref="x", yref="y domain",
            text=f"{horas:.0f} h", showarrow=False, yanchor="bottom",
            font={"size": 10, "color": TEXTO_MED})
    for cat in presentes:
        color, nombre = INTERRUPCION.get(cat, INTERRUPCION["sin_reinicio"])
        fig.add_trace(go.Scatter(
            x=[None], y=[None], mode="markers", name=nombre,
            marker={"symbol": "square", "size": 11, "color": _rgba(color, 0.55)},
            hoverinfo="skip"), row=1, col=1)
    return fig


def fig_interrupciones(interr: pd.DataFrame,
                       autonomia_h: float | None = AUTONOMIA_DISENO_H) -> go.Figure:
    """Duración de cada interrupción del registro, por causa.

    Una barra por interrupción en orden cronológico. La línea horizontal marca
    la autonomía de diseño del respaldo energético: toda interrupción por
    falta de alimentación por debajo de ella se habría evitado.
    """
    if interr is None or interr.empty:
        return fig_vacia("Sin interrupciones")

    d = interr.sort_values("inicio").reset_index(drop=True)
    local = d["inicio"].dt.tz_convert(TZ)
    etiquetas = [f"{t:%d %b %H:%M}" for t in local]

    fig = go.Figure()
    for cat, (color, nombre) in INTERRUPCION.items():
        m = (d["categoria"] == cat).to_numpy()
        if not m.any():
            continue
        sub = d[m]
        fig.add_trace(go.Bar(
            x=[e for e, k in zip(etiquetas, m, strict=True) if k],
            y=sub["duracion_h"],
            name=nombre,
            marker={"color": color, "cornerradius": 4},
            text=[f"{h:.1f} h" if h >= 1 else f"{h * 60:.0f} min" for h in sub["duracion_h"]],
            textposition="outside", textfont={"size": 11, "color": TEXTO_MED},
            cliponaxis=False,
            customdata=sub[["intervalos_faltantes", "arranques"]].to_numpy(),
            hovertemplate=("%{x}<br>%{y:.1f} h · %{customdata[0]} intervalos"
                           "<br>%{customdata[1]} arranque(s) al reanudar"
                           "<extra>" + nombre + "</extra>"),
        ))

    if autonomia_h:
        fig.add_hline(y=autonomia_h, line={"color": VERDE, "dash": "dash", "width": 1.4})
        fig.add_annotation(
            x=1.0, xref="paper", y=autonomia_h, yref="y", xanchor="right",
            yanchor="bottom", showarrow=False,
            text=f"Autonomía de diseño del respaldo · {autonomia_h:.0f} h",
            font={"size": 11, "color": VERDE})

    techo = max(float(d["duracion_h"].max()), autonomia_h or 0) * 1.18
    fig.update_layout(
        showlegend=True, barmode="overlay", bargap=0.35,
        legend={"orientation": "h", "y": 1.14, "x": 0,
                "bgcolor": "rgba(0,0,0,0)", "font": {"size": 10}},
        margin={"l": 52, "r": 18, "t": 34, "b": 64},
        **_sin_margen(300))
    _ejes(fig)
    fig.update_xaxes(type="category", tickangle=-35, tickfont={"size": 10})
    fig.update_yaxes(title_text="horas sin registro", title_font_size=10,
                     range=[0, techo])
    return fig


def fig_vacia(mensaje: str = "Sin datos") -> go.Figure:
    fig = go.Figure()
    fig.add_annotation(text=mensaje, xref="paper", yref="paper", x=0.5, y=0.5,
                       showarrow=False, font={"size": 12, "color": TEXTO_BAJO})
    fig.update_layout(xaxis={"visible": False}, yaxis={"visible": False},
                      margin={"l": 10, "r": 10, "t": 10, "b": 10},
                      **_sin_margen(220))
    return fig


# --- Mapa de ubicación ------------------------------------------------------
def fig_mapa(lat: float, lon: float, etiqueta: str = "Nodo",
             zoom: float = 11.2, alto: int = 372) -> go.Figure:
    """Zona de emplazamiento del nodo sobre cartografía clara.

    El nivel de acercamiento se mantiene deliberadamente bajo: la figura
    comunica el sector de la ciudad donde opera el instrumento, sin permitir
    su localización precisa. Las coordenadas no se rotulan.
    """
    capas = [
        dict(size=54, color="rgba(124,108,246,0.14)"),
        dict(size=30, color="rgba(124,108,246,0.34)"),
        dict(size=13, color=VIOLETA),
    ]

    fig = go.Figure()
    traza = go.Scattermap if _MAPLIBRE else go.Scattermapbox

    for i, capa in enumerate(capas):
        final = i == len(capas) - 1
        fig.add_trace(traza(
            lat=[lat], lon=[lon], mode="markers",
            marker={"size": capa["size"], "color": capa["color"]},
            hoverinfo="text" if final else "skip",
            hovertext=etiqueta if final else None,
            showlegend=False,
        ))

    ajuste = {
        "style": "carto-positron",
        "center": {"lat": lat, "lon": lon},
        "zoom": zoom,
    }
    if _MAPLIBRE:
        fig.update_layout(map=ajuste)
    else:
        fig.update_layout(mapbox=ajuste)

    fig.update_layout(
        height=alto,
        margin={"l": 0, "r": 0, "t": 0, "b": 0},
        paper_bgcolor="rgba(0,0,0,0)",
        font=BASE["font"],
        hoverlabel=BASE["hoverlabel"],
        showlegend=False,
    )
    return fig


# --- Descomposición ---------------------------------------------------------
def fig_descomposicion(d: Descomposicion, unidad: str = "°C",
                       interrupciones: pd.DataFrame | None = None) -> go.Figure:
    """Observado, ciclo diurno ajustado y residual con banda de tolerancia.

    Si se entregan `interrupciones` (ver `uestation.qc.clasificar_interrupciones`),
    cada hueco del registro se sombrea según su causa.
    """
    t0 = d.tiempo.dt.tz_convert(TZ).to_numpy()
    resid0 = d.residual.to_numpy(dtype=float)
    # Las anomalías se marcan sobre la serie original; las líneas y rellenos,
    # sobre la serie con cortes en las interrupciones.
    t, obs, ciclo, resid, b_sup, b_inf = cortar_huecos(
        t0,
        d.observado.to_numpy(dtype=float),
        d.ciclo.to_numpy(dtype=float),
        resid0,
        d.banda_superior.to_numpy(dtype=float),
        d.banda_inferior.to_numpy(dtype=float),
    )

    fig = make_subplots(rows=2, cols=1, shared_xaxes=True,
                        vertical_spacing=0.06, row_heights=[0.68, 0.32])

    _degradado(fig, t, b_sup, b_inf, (45, 212, 167),
               capas=4, alpha_max=0.16, row=1, col=1)

    piso = np.where(np.isnan(obs), np.nan, np.nanmin(obs) - 0.6)
    _degradado(fig, t, obs, piso, (124, 108, 246),
               capas=6, alpha_max=0.26, row=1, col=1)

    fig.add_trace(go.Scatter(
        x=t, y=ciclo, mode="lines", name="Ciclo diurno",
        line={"color": VERDE, "width": 2, "dash": "dot"},
        hovertemplate="%{y:.2f} " + unidad + "<extra>ciclo</extra>"), row=1, col=1)

    fig.add_trace(go.Scatter(
        x=t, y=obs, mode="lines", name="Observado",
        line={"color": VIOLETA, "width": 2.2, "shape": "spline", "smoothing": 0.4},
        hovertemplate="%{y:.2f} " + unidad + "<extra>observado</extra>"), row=1, col=1)

    _area_a_cero(fig, t, resid, (34, 199, 232), 0.13, row=2, col=1)
    fig.add_trace(go.Scatter(
        x=t, y=resid, mode="lines", name="Residual",
        line={"color": CIAN, "width": 1.3},
        hovertemplate="%{y:+.3f} " + unidad + "<extra>residual</extra>"), row=2, col=1)

    anom = d.anomalias(k=2.0).to_numpy()
    if anom.any():
        fig.add_trace(go.Scatter(
            x=t0[anom], y=resid0[anom], mode="markers",
            name=f"Anomalías ({int(anom.sum())})",
            marker={"color": AMBAR, "size": 6,
                    "line": {"color": "#0F1729", "width": 1}},
            hovertemplate="%{y:+.3f} " + unidad + "<extra>anomalía</extra>"),
            row=2, col=1)

    for s in (2, -2):
        fig.add_hline(y=s * d.sigma_residual, row=2, col=1,
                      line={"color": "rgba(251,191,36,0.35)",
                            "dash": "dash", "width": 1})

    _marcar_interrupciones(fig, interrupciones)

    fig.update_layout(
        showlegend=True,
        legend={"orientation": "h", "y": 1.13, "x": 0,
                "bgcolor": "rgba(0,0,0,0)", "font": {"size": 10}},
        margin={"l": 48, "r": 18, "t": 34, "b": 34},
        **_sin_margen(340))
    _ejes(fig)
    fig.update_yaxes(title_text=unidad, title_font_size=10, row=1, col=1)
    fig.update_yaxes(title_text="resid.", title_font_size=10, row=2, col=1)
    return fig


# --- Autocorrelación --------------------------------------------------------
def fig_acf(acf: pd.DataFrame, td: dict, intervalo_min: int = 5) -> go.Figure:
    """Autocorrelación con banda de significancia y tiempo de decorrelación."""
    if acf.empty:
        return fig_vacia("Serie insuficiente")

    x = acf["rezago"].to_numpy(dtype=float) * intervalo_min
    y = acf["acf"].to_numpy(dtype=float)
    banda = float(acf["banda"].iloc[0])

    fig = go.Figure()
    fig.add_hrect(y0=-banda, y1=banda, fillcolor="rgba(100,116,154,0.16)",
                  line_width=0, layer="below")
    fig.add_trace(go.Scatter(
        x=x, y=y, mode="lines", name="ACF",
        line={"color": CIAN, "width": 2.2},
        fill="tozeroy", fillcolor="rgba(34,199,232,0.14)",
        hovertemplate="%{x:.0f} min · %{y:.3f}<extra></extra>"))
    fig.add_hline(y=1 / np.e, line={"color": "rgba(251,191,36,0.5)",
                                    "dash": "dot", "width": 1.2})

    tau = td.get("minutos", np.nan)
    if np.isfinite(tau):
        fig.add_vline(x=tau, line={"color": AMBAR, "dash": "dash", "width": 1.6},
                      annotation_text=f"τ = {tau:.0f} min",
                      annotation_position="top right",
                      annotation_font={"size": 11, "color": AMBAR})

    fig.update_layout(showlegend=False, margin=BASE["margin"], **_sin_margen(232))
    _ejes(fig)
    fig.update_xaxes(title_text="rezago (min)", title_font_size=10)
    # El rango inferior se ajusta a los datos: la componente intradiaria filtrada
    # a 24 h presenta autocorrelación negativa marcada entre 6 y 12 h de rezago,
    # que un rango fijo recortaría.
    piso = float(np.nanmin(np.append(y, -banda)))
    fig.update_yaxes(range=[min(-0.25, piso - 0.08), 1.05])
    return fig


# --- Donut de calidad -------------------------------------------------------
def fig_donut_calidad(resumen) -> go.Figure:
    """Proporción de registros aceptados, con el porcentaje al centro.

    Conservada para uso en exportaciones; el tablero presenta esta información
    como barras en el encabezado.
    """
    ok = resumen.n_salida
    desc = max(resumen.n_descartado, 0)
    pct = 100.0 * ok / resumen.n_entrada if resumen.n_entrada else 0.0

    fig = go.Figure(go.Pie(
        values=[ok, desc],
        labels=["Aceptados", "Descartados"],
        hole=0.72,
        marker={"colors": [VERDE, "rgba(251,113,133,0.55)"],
                "line": {"color": "#1A2542", "width": 2}},
        textinfo="none",
        hovertemplate="%{label}: %{value}<extra></extra>",
        sort=False,
    ))
    fig.add_annotation(text=f"<b>{pct:.0f}%</b>", x=0.5, y=0.54,
                       showarrow=False, font={"size": 26, "color": TEXTO})
    fig.add_annotation(text="válidos", x=0.5, y=0.38,
                       showarrow=False, font={"size": 10, "color": TEXTO_BAJO})

    fig.update_layout(
        showlegend=True,
        legend={"orientation": "h", "y": -0.06, "x": 0.5,
                "xanchor": "center", "font": {"size": 10}},
        margin={"l": 8, "r": 8, "t": 8, "b": 8},
        **_sin_margen(214))
    return fig


# --- Matriz hora × día ------------------------------------------------------
def fig_matriz(m: pd.DataFrame, unidad: str = "°C") -> go.Figure:
    if m.empty:
        return fig_vacia("Sin cobertura")

    fig = go.Figure(go.Heatmap(
        z=m.to_numpy(), x=[str(c) for c in m.columns], y=m.index,
        colorscale=[[0, "#1A2542"], [0.3, "#3B4B9E"], [0.6, VIOLETA],
                    [0.85, ROSA], [1, AMBAR]],
        colorbar={"thickness": 9, "len": 0.85, "tickfont": {"size": 9},
                  "outlinewidth": 0},
        hovertemplate="%{x} · %{y}:00 · %{z:.2f} " + unidad + "<extra></extra>",
    ))
    fig.update_layout(margin=BASE["margin"], **_sin_margen(232))
    fig.update_xaxes(showgrid=False, color=TEXTO_BAJO, tickfont_size=9)
    fig.update_yaxes(showgrid=False, color=TEXTO_BAJO, dtick=6, tickfont_size=9)
    return fig


# --- Histograma del residual ------------------------------------------------
def fig_histograma_residual(d: Descomposicion, unidad: str = "°C") -> go.Figure:
    r = d.residual.dropna().to_numpy(dtype=float)
    if r.size < 20:
        return fig_vacia("Serie insuficiente")

    fig = go.Figure()
    fig.add_trace(go.Histogram(
        x=r, nbinsx=34, histnorm="probability density", name="residual",
        marker={"color": "rgba(124,108,246,0.62)",
                "line": {"color": VIOLETA, "width": 1}},
        hovertemplate="%{x:.3f} · %{y:.2f}<extra></extra>"))

    xg = np.linspace(r.min(), r.max(), 240)
    dens = np.exp(-0.5 * (xg / d.sigma_residual) ** 2) / (
        d.sigma_residual * np.sqrt(2 * np.pi))
    fig.add_trace(go.Scatter(
        x=xg, y=dens, mode="lines", name="normal",
        line={"color": AMBAR, "width": 2}))

    fig.update_layout(showlegend=False, margin=BASE["margin"], **_sin_margen(232))
    _ejes(fig)
    fig.update_xaxes(title_text=f"residual ({unidad})", title_font_size=10)
    return fig


# --- Salud del nodo ---------------------------------------------------------
def fig_salud(df: pd.DataFrame) -> go.Figure:
    """Memoria libre y completitud del muestreo, en ejes independientes."""
    t = df["t_fin"].dt.tz_convert(TZ).to_numpy()

    fig = make_subplots(specs=[[{"secondary_y": True}]])

    if "diag.heap" in df.columns:
        th, heap = cortar_huecos(t, df["diag.heap"].to_numpy(dtype=float))
        _area_a_cero(fig, th, heap, (34, 199, 232), 0.10, secondary_y=False)
        fig.add_trace(go.Scatter(
            x=th, y=heap, mode="lines",
            name="Heap (B)",
            line={"color": CIAN, "width": 1.8},
            hovertemplate="%{y:.0f} B<extra>heap</extra>"), secondary_y=False)

    if "temp_c.n" in df.columns:
        tm, muestras = cortar_huecos(t, df["temp_c.n"].to_numpy(dtype=float))
        fig.add_trace(go.Scatter(
            x=tm, y=muestras, mode="lines",
            name="Muestras",
            line={"color": ROSA, "width": 1.6},
            hovertemplate="%{y:.0f}<extra>muestras</extra>"), secondary_y=True)

    if "boot" in df.columns:
        cambios = np.flatnonzero(df["boot"].ne(df["boot"].shift(1)).to_numpy())[1:]
        for i in cambios:
            fig.add_vline(x=t[i], line={"color": "rgba(251,191,36,0.32)",
                                        "dash": "dot", "width": 1})

    fig.update_layout(
        showlegend=True,
        legend={"orientation": "h", "y": 1.16, "x": 0,
                "bgcolor": "rgba(0,0,0,0)", "font": {"size": 10}},
        margin={"l": 48, "r": 42, "t": 30, "b": 34},
        **_sin_margen(232))
    fig.update_xaxes(showgrid=False, color=TEXTO_BAJO)
    fig.update_yaxes(showgrid=True, gridcolor=REJILLA, color=TEXTO_BAJO,
                     secondary_y=False)
    fig.update_yaxes(showgrid=False, color=TEXTO_BAJO, secondary_y=True)
    return fig


# --- Pronóstico -------------------------------------------------------------
def fig_prediccion(d: Descomposicion, pred, horas_contexto: float = 48.0,
                   unidad: str = "°C") -> go.Figure:
    """Serie observada reciente y pronóstico con banda de incertidumbre.

    Solo se muestra el tramo final de la serie observada: el contexto
    relevante para juzgar un pronóstico es el estado inmediatamente anterior.
    La frontera entre observación y predicción se marca explícitamente.
    """
    if pred is None:
        return fig_vacia("Serie insuficiente para pronosticar")

    t_obs = d.tiempo.dt.tz_convert(TZ)
    obs = d.observado.to_numpy(dtype=float)

    corte = t_obs.iloc[-1] - pd.Timedelta(hours=horas_contexto)
    mask = (t_obs >= corte).to_numpy()
    t_ctx = t_obs[mask].to_numpy()
    y_ctx = obs[mask]

    t_pred = pred.tiempo.dt.tz_convert(TZ).to_numpy()

    fig = go.Figure()
    fig.add_trace(go.Scatter(
        x=np.concatenate([t_pred, t_pred[::-1]]),
        y=np.concatenate([pred.superior, pred.inferior[::-1]]),
        fill="toself", fillcolor="rgba(251,191,36,0.13)",
        line={"width": 0}, hoverinfo="skip",
        name="IP 95 %"))

    fig.add_trace(go.Scatter(
        x=t_ctx, y=y_ctx, mode="lines", name="Observado",
        line={"color": VIOLETA, "width": 2, "shape": "spline", "smoothing": 0.4},
        hovertemplate="%{y:.2f} " + unidad + "<extra>observado</extra>"))

    fig.add_trace(go.Scatter(
        x=t_pred, y=pred.esperado, mode="lines", name="Pronóstico",
        line={"color": AMBAR, "width": 2.2, "dash": "dash"},
        hovertemplate="%{y:.2f} " + unidad + "<extra>pronóstico</extra>"))

    fig.add_vline(x=t_obs.iloc[-1], line={"color": "rgba(147,163,196,0.45)",
                                          "dash": "dot", "width": 1.4},
                  annotation_text="ahora", annotation_position="top",
                  annotation_font={"size": 10, "color": TEXTO_MED})

    fig.update_layout(
        showlegend=True,
        legend={"orientation": "h", "y": 1.14, "x": 0,
                "bgcolor": "rgba(0,0,0,0)", "font": {"size": 10}},
        margin={"l": 48, "r": 18, "t": 32, "b": 34},
        **_sin_margen(290))
    _ejes(fig)
    fig.update_yaxes(title_text=unidad, title_font_size=10)
    return fig


def fig_error_horizonte(v, unidad: str = "°C") -> go.Figure:
    """Error absoluto medio acumulado por horizonte de pronóstico.

    Las barras muestran el error sobre todas las predicciones hasta cada
    horizonte. Las líneas de referencia —ciclo sin persistencia y media
    climatológica— corresponden a la ventana completa de 24 h y permiten
    juzgar en qué horizontes el modelo aporta sobre cada referencia.

    El error a horizontes cortos no constituye por sí solo evidencia de
    destreza: debe contrastarse con la persistencia ingenua del último valor.
    """
    if v is None or not v.mae_por_horizonte:
        return fig_vacia("Validación no disponible")

    etiquetas = [f"≤ {k}" for k in v.mae_por_horizonte]
    valores = list(v.mae_por_horizonte.values())
    colores = [CIAN, VIOLETA, AMBAR][: len(valores)]

    fig = go.Figure(go.Bar(
        x=etiquetas, y=valores,
        marker={"color": colores, "line": {"width": 0}},
        text=[f"{x:.2f}" for x in valores], textposition="outside",
        textfont={"color": TEXTO, "size": 11},
        hovertemplate="%{x}: %{y:.3f} " + unidad + "<extra></extra>",
        width=0.55,
    ))

    fig.add_hline(y=v.mae_ciclo, line={"color": VERDE, "dash": "dash", "width": 1.4},
                  annotation_text=f"ciclo sin persistencia · {v.mae_ciclo:.2f}",
                  annotation_position="top left",
                  annotation_font={"size": 10, "color": VERDE})
    fig.add_hline(y=v.mae_climatologia,
                  line={"color": ROJO, "dash": "dot", "width": 1.4},
                  annotation_text=f"climatología · {v.mae_climatologia:.2f}",
                  annotation_position="top left",
                  annotation_font={"size": 10, "color": ROJO})

    techo = max(max(valores), v.mae_climatologia) * 1.25
    fig.update_layout(showlegend=False, margin={"l": 48, "r": 18, "t": 18, "b": 34},
                      **_sin_margen(260))
    _ejes(fig)
    fig.update_yaxes(title_text=f"MAE ({unidad})", title_font_size=10,
                     range=[0, techo])
    return fig
