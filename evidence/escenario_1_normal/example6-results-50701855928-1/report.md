# NAOqi Performance Report — Example 06

**Functional tests:** PASSED  
**Performance tests:** PASSED  
**Estado global:** INFO

## Metricas por payload

| Payload | Latencia media | Latencia P95 | Jitter | Perdida | Estado |
|---|---|---|---|---|---|
| small | 1.157 ms | 2.027 ms | 0.492 ms | 0 % | PASS |
| medium | 1.196 ms | 1.859 ms | 0.521 ms | 0 % | PASS |
| large | 1.11 ms | 1.693 ms | 0.464 ms | 0 % | PASS |

## Umbrales aplicados (warning / critico)

| Payload | Latencia media | Latencia P95 | Jitter | Perdida |
|---|---|---|---|---|
| small | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |
| medium | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |
| large | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |

## Avisos

- **INFO** — small: todas las metricas dentro de los limites.
- **INFO** — medium: todas las metricas dentro de los limites.
- **INFO** — large: todas las metricas dentro de los limites.

_Resolucion de la medida: ciclo de sondeo medio 0.545 ms, P95 0.626 ms._
