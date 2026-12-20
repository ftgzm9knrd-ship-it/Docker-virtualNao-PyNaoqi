# NAOqi Performance Report — Example 06

**Functional tests:** PASSED  
**Performance tests:** PASSED  
**Estado global:** INFO

## Metricas por payload

| Payload | Latencia media | Latencia P95 | Jitter | Perdida | Estado |
|---|---|---|---|---|---|
| small | 1.271 ms | 2.269 ms | 0.529 ms | 0 % | PASS |
| medium | 1.38 ms | 2.272 ms | 0.547 ms | 0 % | PASS |
| large | 1.465 ms | 2.264 ms | 0.514 ms | 0 % | PASS |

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

_Resolucion de la medida: ciclo de sondeo medio 0.744 ms, P95 0.839 ms._
