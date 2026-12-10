# Resultados de la campaña

<!-- Generado por analysis/tools/exportar_figuras.py el 2026-12-10 01:50 UTC. No editar a mano. -->

**Nodo:** `ues-b1c9fe`  
**Período:** 2026-09-15 17:25 a 2026-12-09 19:40 (hora local) · 85.1 días  
**Estado de calibración:** sin calibrar

## Operación

| Indicador | Valor |
|---|---|
| Registros válidos | 23658 de 23717 (99.8 %) |
| Completitud | 96.5% |
| Interrupciones del registro | 10 · 791 intervalos · 66.7 h |
| Atribuidas a falta de alimentación | 10 · 66.7 h (inferencia por causa de arranque) |
| Arranques | 21 · 3 espontáneos · 13 sin registro propio |
| Intervalos recuperados por la cola persistente | 1558 |
| Intervalos con sonido saturado (marcados) | 16.4 % |
| Memoria libre mínima | 3072 B · deriva -0.1 B/h |

![Estabilidad del nodo](figuras/07-estabilidad-nodo.png)

## Interrupciones y respaldo energético

Una interrupción es un tramo sin registros, calculado sobre los datos crudos: un intervalo descartado por el control de calidad existió y no se cuenta. La causa se infiere del arranque con que se reanuda la serie; el nodo aún no mide su alimentación.

| Inicio (hora local) | Duración | Intervalos | Arranques al reanudar | Causa |
|---|---|---|---|---|
| 2026-10-04 01:35 | 13.67 h | 163 | 2 | sin alimentación |
| 2026-10-04 15:20 | 14.50 h | 173 | 2 | sin alimentación |
| 2026-10-06 08:30 | 1.25 h | 14 | 2 | sin alimentación |
| 2026-10-06 19:00 | 0.17 h | 1 | 2 | sin alimentación |
| 2026-10-15 23:15 | 29.67 h | 355 | 1 | sin alimentación |
| 2026-10-22 06:40 | 0.25 h | 2 | 1 | sin alimentación |
| 2026-11-27 14:45 | 0.17 h | 1 | 1 | sin alimentación |
| 2026-12-02 22:00 | 2.92 h | 34 | 1 | sin alimentación |
| 2026-12-03 20:30 | 3.83 h | 45 | 2 | sin alimentación |
| 2026-12-05 03:55 | 0.33 h | 3 | 1 | sin alimentación |

La interrupción más larga duró 29.7 h. Un respaldo con 36 h de autonomía las habría cubierto todas; su diseño está en [`04-respaldo-energetico.md`](04-respaldo-energetico.md).

![Interrupciones del registro](figuras/08-interrupciones.png)

## Señal

| Magnitud | Valor |
|---|---|
| Varianza explicada por el ciclo diurno | 0.724 |
| Dispersión residual | 1.098 °C |
| Amplitud diurna | 4.74 °C |
| Pendiente global | +0.0098 °C/día |
| Tendencia incorporada | no — pendiente por debajo del umbral de relevancia (0.1 °C/día); el IC 95 % excluye derivas mayores que 0.018 °C/día (la pendiente es distinta de cero, pero irrelevante) |
| IC 95 % de la pendiente | [+0.0019, +0.0177] °C/día |
| Pendiente mínima detectable (α = 0.05, potencia 0.80) | 0.0112 °C/día |
| Autocorrelación de primer orden | 0.9984 |
| Tamaño efectivo de muestra | 119 de 23658 |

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
| Error absoluto medio | 0.476 °C |
| Raíz del error cuadrático medio | 0.638 °C |
| Sesgo | -0.099 °C |
| Destreza frente a la climatología | +0.688 |
| Destreza frente al ciclo sin persistencia | +0.141 |
| Cobertura de la banda | 98.0% (nominal 95%) |

| Horizonte | Error absoluto medio |
|---|---|
| ≤ 1 h | 0.074 °C |
| ≤ 6 h | 0.210 °C |
| ≤ 24 h | 0.476 °C |

El error a horizontes cortos no constituye por sí solo evidencia de destreza: debe contrastarse con la persistencia ingenua del último valor.

![Pronóstico](figuras/03-pronostico.png)

![Error por horizonte](figuras/04-error-horizonte.png)

---

**Alcance.** Lecturas sin corrección por calibración. La incertidumbre reportada recoge solo la dispersión intra-intervalo y constituye una cota inferior: la componente de calibración permanece indeterminada hasta completar la co-ubicación con una referencia trazable. Estos valores no deben emplearse con fines normativos.
