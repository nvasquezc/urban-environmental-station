# Urban Environmental Station

[![DOI](https://zenodo.org/badge/DOI/10.5281/zenodo.22740967.svg)](https://doi.org/10.5281/zenodo.22740967)
[![License: Apache-2.0](https://img.shields.io/badge/license-Apache--2.0-blue.svg)](LICENSE)
[![Firmware CI](https://github.com/nvasquezc/urban-environmental-station/actions/workflows/firmware.yml/badge.svg)](https://github.com/nvasquezc/urban-environmental-station/actions/workflows/firmware.yml)
[![Analysis CI](https://github.com/nvasquezc/urban-environmental-station/actions/workflows/analysis.yml/badge.svg)](https://github.com/nvasquezc/urban-environmental-station/actions/workflows/analysis.yml)

Estación ambiental urbana de bajo costo con trazabilidad metrológica declarada, y
una cadena de análisis que distingue lo que el instrumento mide de lo que los datos
permiten afirmar.

## Motivación

Bogotá opera cerca de veinte estaciones de referencia para una ciudad de unos ocho
millones de habitantes. La densidad espacial resultante no captura la variabilidad
intraurbana de temperatura, humedad y ruido a escala de barrio.

Los sensores de bajo costo pueden cerrar esa brecha, pero solo si su incertidumbre
está caracterizada. Este proyecto no propone reemplazar la red de referencia: propone
densificarla y, sobre todo, cuantificar cuánto se le puede creer a un sensor de bajo
costo y por cuánto tiempo.

## Pregunta de investigación

¿Es posible estimar la deriva de sensores ambientales de bajo costo a partir de los
residuales entre nodos vecinos y una estación de referencia, sin recalibración física
periódica?

## Estado

**v0.3.0 — prototipo en operación continua, sin calibrar.** Un nodo registra
temperatura, humedad relativa y presión en Bogotá desde el 15 de septiembre de 2026.
La cadena de análisis incorpora control de calidad, separación de escalas temporales,
pronóstico con persistencia de régimen validado fuera de muestra y prescripción
operativa. El respaldo energético (mini UPS) está en diseño: esquemático y lista de
materiales, revisión A.

Las mediciones de nivel sonoro usan un transductor sin ponderación frecuencial ni
sensibilidad declarada, y no deben usarse con fines normativos ni legales.
Ver [limitaciones conocidas](docs/06-limitaciones-conocidas.md).

## Resultados de la campaña

**15 de septiembre a 9 de diciembre de 2026 · 85.1 días · nodo `ues-b1c9fe`**

| Indicador | Valor |
|---|---|
| Registros válidos | 23 658 de 23 717 (99.8 %) |
| Completitud | 96.5 % |
| Arranques | 21: 3 espontáneos (1 por watchdog, 2 por excepción) y 13 sin registro propio |
| Intervalos recuperados por la cola persistente | 1 558 |
| Registro perdido | 66.7 h en 10 interrupciones; la mayor, de 29.7 h (15 a 17 de octubre) |

![Descomposición de la señal](docs/figuras/01-descomposicion.png)

**El registro se pierde por falta de energía, no por el firmware.** Las 10
interrupciones terminan con un arranque por encendido, y las bandas rojas de la figura
las marcan. Los tres reinicios espontáneos costaron como mucho un intervalo cada uno.
La cola persistente cubre la pérdida de red de datos, no la de alimentación: sin
energía, el nodo no mide. La atribución es una inferencia, porque el nodo aún no mide
su alimentación; solo los cortes del 4 y 5 de octubre están confirmados en la
bitácora.

![Interrupciones del registro](docs/figuras/08-interrupciones.png)

De ahí sale el diseño de una **mini UPS**: cargador con ruta de potencia, tres celdas
18650 y salida de 5 V, con 36 h de autonomía de diseño. Además, avisa al firmware
cuando falta la red, para que la causa de cada interrupción quede medida y no
inferida. Diseño y cálculos en [respaldo energético](docs/04-respaldo-energetico.md);
esquemático KiCad en [`hardware/mini-ups`](hardware/mini-ups/). Estado: esquemático y
lista de materiales, sin prototipo.

**El tiempo de decorrelación depende de la escala que se mida.** Sobre el residual
completo del ciclo diurno resulta de 860 min, pero varía entre 360 y 1245 min según el
tramo analizado (CV de 0.37 a 0.54): describe el período, no el proceso. Separada la
componente intradiaria mediante un filtro pasa altos de 24 h, el valor es de 140 min
y no varía entre particiones del registro (CV de 0.00 a 0.04). El valor se ha
mantenido con 21, 40 y 85 días de registro (145, 140 y 140 min). Solo este último es
una propiedad del proceso, y justifica ampliar la cadencia de transmisión de 5 a
45 minutos sin perder dinámica intradiaria.

![Persistencia intradiaria](docs/figuras/02-persistencia-intradiaria.png)

**La autocorrelación reduce el tamaño efectivo de muestra de 23 658 a 119.** Con una
autocorrelación de primer orden de 0.998, tratar las observaciones como
independientes sobreestima la significancia estadística en más de un orden de
magnitud.

**Hay una pendiente pequeña, distinta de cero y por debajo del umbral de relevancia.**
La pendiente global es de +0.0098 °C/día, con intervalo de confianza del 95 % de
[+0.002, +0.018] °C/día: el intervalo excluye el cero, pero también cualquier deriva
mayor que 0.018 °C/día, muy por debajo del umbral de 0.1 °C/día. En 85 días equivale a
unos 0.8 °C, y podría reflejar el paso de la temporada de lluvias de octubre y
noviembre a la más seca de diciembre. Sin una referencia, la serie no permite separar
la deriva del sensor de la evolución del clima.

**El contraste por bloques ya había rechazado un falso positivo.** A los nueve días,
el ajuste global detectó una deriva de +0.27 °C/día, significativa incluso tras
corregir por autocorrelación, que el criterio de homogeneidad rechazó (CV = 1.93).
Con 85 días, la pendiente es 27 veces menor.

**El 61 % de la varianza residual corresponde a regímenes de varios días**, con una
correlación de 0.60 entre medias diarias consecutivas.

**La validación del pronóstico todavía no permite concluir.** Sobre las cinco últimas
ventanas de 24 h, el pronóstico con persistencia de régimen tiene destreza de +0.69
frente a la climatología y de +0.14 frente al ciclo diurno sin persistencia. Ese
segundo valor ha cambiado de signo entre actualizaciones (+0.09 a los 21 días, −0.23 a
los 40, +0.14 a los 85): con cinco ventanas no es estable. La banda de predicción
cubre el 98 % de las observaciones frente al 95 % nominal. Siguen pendientes la
validación sobre más ventanas y el contraste frente a la persistencia ingenua.

![Pronóstico](docs/figuras/03-pronostico.png)

**El canal de sonido analógico no es informativo.** El canal está acotado por el piso
de ruido y por la saturación. El control de calidad marca el 16.4 % de los intervalos
(más del 1 % de bloques saturados) y los excluye de la agregación. Ver
[limitaciones conocidas](docs/06-limitaciones-conocidas.md).

Informe completo, con todas las figuras y cifras generadas desde los datos:
[resultados de la campaña](docs/07-resultados-campania.md).

## Consola de monitoreo

Dos vistas. La de resumen presenta el estado del instrumento, la descomposición de la
señal, la persistencia intradiaria y el contraste de tendencia. La de pronóstico aloja
la proyección a 24 horas, su validación por horizonte y las recomendaciones
operativas.

```bash
cd analysis
uv run python -m dashboard.app    # http://127.0.0.1:8050
```

Las figuras de este repositorio se generan con el mismo código que alimenta la
consola, de modo que son reproducibles a partir de los datos:

```bash
uv run python tools/exportar_figuras.py
```

## Reproducir el análisis

```bash
cd analysis
uv sync
uv run pytest -q                          # pruebas sobre datos sintéticos
uv run python tools/resumen_campania.py   # estado de la campaña
uv run python tools/estabilidad_tau.py    # prueba de estabilidad de τ
uv run python tools/exportar_figuras.py   # figuras e informe de resultados
```

Las credenciales se leen de `analysis/.env`, excluido del control de versiones:

```
FIREBASE_DB_URL=https://<proyecto>-default-rtdb.firebaseio.com
FIREBASE_SECRET=<secreto de base de datos>
UES_DEVICE_ID=<identificador del nodo>
```

Los registros se acumulan en `data/bronze/<nodo>/registros.parquet` (excluido del
control de versiones). Cada actualización descarga solo lo nuevo:

```bash
uv run python -m uestation.ingest              # incremental
uv run python -m uestation.ingest --completo   # rehace el almacén
```

La consola usa el mismo almacén. Sin conexión, recurre a la última copia local.

## Arquitectura

Nodo embebido → agregación de intervalos de 5 min alineados al reloj → cola
persistente en LittleFS → Firebase RTDB → control de calidad → separación de escalas
→ pronóstico y prescripción → consola.

Cada decisión de diseño, con la alternativa descartada y el costo asumido, se
documenta en [arquitectura](docs/01-arquitectura.md).

## Estructura del repositorio

```
firmware/            ESP8266 / ESP32-S3, PlatformIO
analysis/
  src/uestation/     qc · aggregate · decompose · escalas · forecast · viz
  dashboard/         consola de monitoreo (Dash)
  tools/             resumen, estabilidad de τ, exportación de figuras, diagnóstico
  tests/             pruebas sobre datos sintéticos con defectos controlados
docs/                visión, arquitectura, protocolo, esquema, limitaciones, resultados
data/reference/      metadatos de unidades y bitácora de campaña
```

## Variables medidas

| Variable | Sensor | Rango declarado | Incertidumbre |
|---|---|---|---|
| Temperatura | AHT20 | −20 a 60 °C | pendiente de co-ubicación |
| Humedad relativa | AHT20 | 0 a 100 % | pendiente de co-ubicación |
| Presión (QFE) | BMP280 | 500 a 1100 hPa | pendiente de co-ubicación |
| Nivel sonoro | DFR0034 | sin determinar | **no trazable** |

## Plataformas soportadas

| Entorno | Hardware | Frontend de sonido |
|---|---|---|
| `esp8266_d1mini` | ESP8266 D1 mini | Analógico (no trazable) |
| `esp32s3_analog` | ESP32-S3 | Analógico (no trazable) |
| `esp32s3_i2s` | ESP32-S3 | MEMS I2S con ponderación A |

## Compilar el firmware

```bash
cp firmware/include/secrets.example.h firmware/include/secrets.h
# editar secrets.h con las credenciales propias
pio run -d firmware -e esp8266_d1mini -t upload
```

Requiere PlatformIO Core >= 6.2.0 y el módulo `intelhex` para los builds de ESP32.

## Documentación

- [Visión y alcance](docs/00-vision-y-alcance.md)
- [Arquitectura](docs/01-arquitectura.md)
- [Protocolo de calibración](docs/02-protocolo-calibracion.md)
- [Esquema de datos](docs/03-esquema-de-datos.md)
- [Respaldo energético](docs/04-respaldo-energetico.md)
- [Limitaciones conocidas](docs/06-limitaciones-conocidas.md)
- [Resultados de la campaña](docs/07-resultados-campania.md)
- [Registro de cambios](CHANGELOG.md)

## Cómo citar

Vásquez Castro, N. O. (2026). *Urban Environmental Station: estación ambiental urbana
de bajo costo con trazabilidad metrológica* (v0.3.0). Zenodo.
https://doi.org/10.5281/zenodo.22740967

Metadatos completos en [CITATION.cff](CITATION.cff).

## Licencias

Código Apache-2.0 · Documentación y datos CC BY 4.0 · Hardware CERN-OHL-P v2.
Ver [LICENSE-docs.md](LICENSE-docs.md).

## Autor

Néstor Oswaldo Vásquez Castro · [ORCID 0009-0003-6483-790X](https://orcid.org/0009-0003-6483-790X)
Jitter Ingeniería SAS / Universidad Central · Bogotá, Colombia
