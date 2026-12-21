# NAOqi Performance Report — Example 06

**Functional tests:** PASSED  
**Performance tests:** FAILED  
**Estado global:** PERFORMANCE_ERROR

## Metricas por payload

| Payload | Latencia media | Latencia P95 | Jitter | Perdida | Estado |
|---|---|---|---|---|---|
| small | 1.232 ms | 2.164 ms | 0.581 ms | 0 % | PASS |
| medium | 1.206 ms | 2.092 ms | 0.562 ms | 0 % | PASS |
| large | 11.344 ms | 12.284 ms | 0.477 ms | 0 % | FAIL |

## Umbrales aplicados (warning / critico)

| Payload | Latencia media | Latencia P95 | Jitter | Perdida |
|---|---|---|---|---|
| small | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |
| medium | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |
| large | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |

## Avisos

- **INFO** — small: todas las metricas dentro de los limites.
- **INFO** — medium: todas las metricas dentro de los limites.
- **ERROR** — Latencia media — large: 11.344 ms supera el umbral critico (7.5 ms). Revisar retardos introducidos en publicador/suscriptor, la carga del runner o cambios en la serializacion del mensaje.
- **ERROR** — Latencia P95 — large: 12.284 ms supera el umbral critico (10.5 ms). Hay picos de latencia: posible contencion de CPU en el runner o pausas del planificador. Repetir la ejecucion y comparar con el historico.

_Resolucion de la medida: ciclo de sondeo medio 0.66 ms, P95 0.772 ms._
