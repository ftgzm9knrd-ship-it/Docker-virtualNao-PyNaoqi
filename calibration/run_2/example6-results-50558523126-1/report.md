# NAOqi Performance Report — Example 06

**Functional tests:** PASSED  
**Performance tests:** PASSED  
**Estado global:** INFO

## Metricas por payload

| Payload | Latencia media | Latencia P95 | Jitter | Perdida | Estado |
|---|---|---|---|---|---|
| small | 1.265 ms | 2.062 ms | 0.554 ms | 0 % | PASS |
| medium | 1.076 ms | 1.819 ms | 0.431 ms | 0 % | PASS |
| large | 1.201 ms | 1.95 ms | 0.463 ms | 0 % | PASS |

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

_Resolucion de la medida: ciclo de sondeo medio 0.565 ms, P95 0.649 ms._
