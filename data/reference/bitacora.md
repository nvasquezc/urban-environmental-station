# Bitácora de campaña

Registro de toda intervención física o evento externo que afecte la continuidad del
registro. Sin esta anotación, una discontinuidad en los datos resulta indistinguible
de un fallo del instrumento (protocolo §11).

Las horas de las interrupciones provienen de `clasificar_interrupciones`, calculadas
sobre los registros crudos. Corresponden al último intervalo registrado antes del
corte y al primero tras la recuperación, en hora local. Las versiones anteriores de
esta bitácora usaban `detectar_huecos` sobre los registros aceptados por el control de
calidad, y por eso contaban como interrupciones algunos intervalos que existieron pero
fueron descartados. Esos casos se corrigen abajo.

## Interrupciones del registro

| Fecha | Hora local | Nodo | Evento | Causa | Registró |
|---|---|---|---|---|---|
| 2026-09-15 | 16:45 | ues-b1c9fe | Inicio de la campaña | — | NVC |
| 2026-10-04 | 01:35 – 15:15 | ues-b1c9fe | Interrupción, 163 intervalos | Corte del suministro eléctrico comercial | NVC |
| 2026-10-04 | 15:20 – 05:50 (+1 d) | ues-b1c9fe | Interrupción, 173 intervalos | Corte del suministro eléctrico comercial | NVC |
| 2026-10-06 | 08:30 – 09:45 | ues-b1c9fe | Interrupción, 14 intervalos; 2 arranques | Corte del suministro eléctrico comercial | NVC |
| 2026-10-06 | 19:00 – 19:10 | ues-b1c9fe | Interrupción, 1 intervalo; 2 arranques | Por confirmar | NVC |
| 2026-10-15 | 23:15 – 04:55 (+2 d) | ues-b1c9fe | Interrupción, 355 intervalos; arranque al recuperar | Por confirmar; arranque por encendido | NVC |
| 2026-10-22 | 06:40 – 06:55 | ues-b1c9fe | Interrupción, 2 intervalos; arranque al recuperar | Por confirmar; arranque por encendido | NVC |
| 2026-11-27 | 14:45 – 14:55 | ues-b1c9fe | Interrupción, 1 intervalo; arranque al recuperar | Por confirmar; arranque por encendido | NVC |
| 2026-12-02 | antes de 21:55 | ues-b1c9fe | Arranques 34 a 39 sin ningún registro | Por confirmar: ciclos de encendido breves | NVC |
| 2026-12-02 | 22:00 – 00:55 (+1 d) | ues-b1c9fe | Interrupción, 34 intervalos; arranque al recuperar | Por confirmar; arranque por encendido | NVC |
| 2026-12-03 | 20:30 – 00:20 (+1 d) | ues-b1c9fe | Interrupción, 45 intervalos; 2 arranques | Por confirmar; arranque por encendido | NVC |
| 2026-12-05 | 03:55 – 04:15 | ues-b1c9fe | Interrupción, 3 intervalos; arranque al recuperar | Por confirmar; arranque por encendido | NVC |

## Reinicios del firmware

No interrumpen el registro más de un intervalo, pero indican fallas del instrumento.

| Fecha | Hora local | Nodo | Causa informada por el nodo | Registró |
|---|---|---|---|---|
| 2026-10-25 | 20:25 | ues-b1c9fe | Hardware Watchdog | NVC |
| 2026-12-08 | 15:25 | ues-b1c9fe | Exception | NVC |
| 2026-12-09 | 11:40 | ues-b1c9fe | Exception | NVC |

## Correcciones a anotaciones anteriores

Estos tramos figuraban como interrupciones, pero los registros existen en la base y
fueron descartados por el control de calidad (muestras insuficientes o intervalo con
reinicio). No son pérdida de registro.

| Fecha | Hora local | Anotación anterior |
|---|---|---|
| 2026-09-22 | 15:15 – 16:05 | Interrupción, 8 intervalos |
| 2026-10-06 | 10:05 – 10:25 | Interrupciones breves, 2 intervalos |
| 2026-10-19 | 20:55 – 21:40 | Interrupciones breves, 3 intervalos |
| 2026-10-23 | 02:05 – 03:50 | Interrupción, 20 intervalos, sin arranque |

## Observaciones

Al 9 de diciembre la campaña suma 21 arranques. Tres son espontáneos: un watchdog y
dos excepciones. Los demás declaran `External System` o `Power On`, causas de
encendido. Las 10 interrupciones del registro terminan con un arranque por encendido,
lo que indica falta de alimentación. Solo las del 4 y 6 de octubre están confirmadas
como cortes del suministro comercial.

Las interrupciones del 4 y 5 de octubre suman 28 horas continuas sin registro, y la
del 15 al 17 de octubre, 29.7 horas. El nodo carece de respaldo energético, de modo
que un corte del suministro detiene la medición, no solo la transmisión. Estos
eventos sustentan el requisito de batería para campañas de co-ubicación de 28 días
(protocolo §5.3) y el diseño de la mini UPS (`docs/04-respaldo-energetico.md`).
