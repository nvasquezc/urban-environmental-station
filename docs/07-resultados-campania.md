# Resultados de la campaña

<!-- Generado por analysis/tools/exportar_figuras.py el 2026-12-10 01:22 UTC. No editar a mano. -->

**Nodo:** `ues-b1c9fe`  
**Período:** 2026-09-15 17:25 a 2026-12-09 20:10 (hora local) · 85.1 días  
**Estado de calibración:** sin calibrar

## Operación

| Indicador | Valor |
|---|---|
| Registros válidos | 23664 de 23723 (99.8 %) |
| Completitud | 96.5% |
| Interrupciones | 31 · 850 intervalos · 73.4 h |
| Arranques | 21 · 4 espontáneos |
| Intervalos recuperados por la cola persistente | 1559 |
| Intervalos con sonido saturado (marcados) | 16.5 % |
| Memoria libre mínima | 3072 B · deriva -0.1 B/h |

![Estabilidad del nodo](figuras/07-estabilidad-nodo.png)

## Señal

| Magnitud | Valor |
|---|---|
| Varianza explicada por el ciclo diurno | 0.724 |
| Dispersión residual | 1.098 °C |
| Amplitud diurna | 4.74 °C |
| Pendiente global | +0.0098 °C/día |
| Tendencia incorporada | no — pendiente por debajo del umbral de relevancia (0.1 °C/día); se excluyen derivas mayores que 0.011 °C/día |
| IC 95 % de la pendiente | [+0.0020, +0.0177] °C/día |
| Pendiente mínima detectable (α = 0.05, potencia 0.80) | 0.0112 °C/día |
| Autocorrelación de primer orden | 0.9984 |
| Tamaño efectivo de muestra | 119 de 23664 |

![Descomposición de la señal](figuras/01-descomposicion.png)

![Patrón hora por día](figuras/05-patron-hora-dia.png)

![Distribución del residual](figuras/06-distribucion-residual.png)

## Escalas temporales del residual

| Magnitud | Valor |
|---|---|
| Tiempo de decorrelación intradiario | 140 min |
| Tiempo de decorrelación del residual completo | 860 min |
| Fracción sinóptica de la varianza residual | 61% |
| Dispersión sinóptica | 0.829 °C |
| Dispersión intradiaria | 0.663 °C |
| Correlación entre jornadas consecutivas | +0.60 |
| Cadencia de transmisión sugerida | 45 min |

El tiempo de decorrelación del residual completo incorpora regímenes de varios días y crece con la longitud del registro: describe el período observado, no el proceso. El de la componente intradiaria, obtenido tras un filtro pasa altos de 24 h, es el que fija la cadencia de muestreo.

![Persistencia intradiaria](figuras/02-persistencia-intradiaria.png)

## Pronóstico

Validación de origen móvil sobre 5 ventanas de 24 h, cada una pronosticada con parámetros estimados exclusivamente sobre los datos que la preceden.

| Métrica | Valor |
|---|---|
| Error absoluto medio | 0.479 °C |
| Raíz del error cuadrático medio | 0.642 °C |
| Sesgo | -0.106 °C |
| Destreza frente a la climatología | +0.686 |
| Destreza frente al ciclo sin persistencia | +0.136 |
| Cobertura de la banda | 98.0% (nominal 95%) |

| Horizonte | Error absoluto medio |
|---|---|
| ≤ 1 h | 0.067 °C |
| ≤ 6 h | 0.219 °C |
| ≤ 24 h | 0.479 °C |

El error a horizontes cortos no constituye por sí solo evidencia de destreza: debe contrastarse con la persistencia ingenua del último valor.

![Pronóstico](figuras/03-pronostico.png)

![Error por horizonte](figuras/04-error-horizonte.png)

---

**Alcance.** Lecturas sin corrección por calibración. La incertidumbre reportada recoge solo la dispersión intra-intervalo y constituye una cota inferior: la componente de calibración permanece indeterminada hasta completar la co-ubicación con una referencia trazable. Estos valores no deben emplearse con fines normativos.
