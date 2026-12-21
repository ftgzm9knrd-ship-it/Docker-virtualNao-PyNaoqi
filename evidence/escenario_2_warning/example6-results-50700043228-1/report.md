# NAOqi Performance Report — Example 06

**Functional tests:** PASSED  
**Performance tests:** PASSED WITH WARNINGS  
**Estado global:** WARNING

## Metricas por payload

| Payload | Latencia media | Latencia P95 | Jitter | Perdida | Estado |
|---|---|---|---|---|---|
| small | 1.272 ms | 2.22 ms | 0.572 ms | 0 % | PASS |
| medium | 4.336 ms | 5.16 ms | 0.504 ms | 0 % | WARN |
| large | 1.324 ms | 2.11 ms | 0.491 ms | 0 % | PASS |

## Umbrales aplicados (warning / critico)

| Payload | Latencia media | Latencia P95 | Jitter | Perdida |
|---|---|---|---|---|
| small | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |
| medium | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |
| large | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |

## Avisos

- **INFO** — small: todas las metricas dentro de los limites.
- **WARNING** — Latencia media — medium: 4.336 ms supera el umbral de advertencia (2.5 ms) sin superar el critico (7.5 ms). Revisar retardos introducidos en publicador/suscriptor, la carga del runner o cambios en la serializacion del mensaje.
- **WARNING** — Latencia P95 — medium: 5.16 ms supera el umbral de advertencia (3.5 ms) sin superar el critico (10.5 ms). Hay picos de latencia: posible contencion de CPU en el runner o pausas del planificador. Repetir la ejecucion y comparar con el historico.
- **INFO** — large: todas las metricas dentro de los limites.

_Resolucion de la medida: ciclo de sondeo medio 0.657 ms, P95 0.783 ms._
