# NAOqi Performance Report — Example 06

**Functional tests:** PASSED  
**Performance tests:** PASSED  
**Estado global:** INFO

## Metricas por payload

| Payload | Latencia media | Latencia P95 | Jitter | Perdida | Estado |
|---|---|---|---|---|---|
| small | 1.184 ms | 2.08 ms | 0.538 ms | 0 % | PASS |
| medium | 1.161 ms | 2.023 ms | 0.513 ms | 0 % | PASS |
| large | 1.207 ms | 1.914 ms | 0.477 ms | 0 % | PASS |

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

_Resolucion de la medida: ciclo de sondeo medio 0.543 ms, P95 0.629 ms._
