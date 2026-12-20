# NAOqi Performance Report — Example 06

**Functional tests:** PASSED  
**Performance tests:** PASSED  
**Estado global:** INFO

## Metricas por payload

| Payload | Latencia media | Latencia P95 | Jitter | Perdida | Estado |
|---|---|---|---|---|---|
| small | 0.996 ms | 1.741 ms | 0.479 ms | 0 % | PASS |
| medium | 0.953 ms | 1.694 ms | 0.407 ms | 0 % | PASS |
| large | 1.018 ms | 1.729 ms | 0.488 ms | 0 % | PASS |

## Umbrales aplicados (warning / critico)

| Payload | Latencia media | Latencia P95 | Jitter | Perdida |
|---|---|---|---|---|
| small | 3 ms / 10 ms | 5 ms / 15 ms | 2 ms / 5 ms | 0 % / 2 % |
| medium | 3 ms / 10 ms | 5 ms / 15 ms | 2 ms / 5 ms | 0 % / 2 % |
| large | 3 ms / 10 ms | 5 ms / 15 ms | 2 ms / 5 ms | 0 % / 2 % |

## Avisos

- **INFO** — small: todas las metricas dentro de los limites.
- **INFO** — medium: todas las metricas dentro de los limites.
- **INFO** — large: todas las metricas dentro de los limites.

_Resolucion de la medida: ciclo de sondeo medio 0.413 ms, P95 0.502 ms._
