# NAOqi Performance Report — Example 06

**Functional tests:** FAILED  
**Performance tests:** NOT EVALUATED  
**Estado global:** FUNCTIONAL_ERROR

## Metricas por payload

| Payload | Latencia media | Latencia P95 | Jitter | Perdida | Estado |
|---|---|---|---|---|---|
| small | n/d | n/d | n/d | n/d | FAIL |
| medium | n/d | n/d | n/d | n/d | FAIL |
| large | n/d | n/d | n/d | n/d | FAIL |

## Umbrales aplicados (warning / critico)

| Payload | Latencia media | Latencia P95 | Jitter | Perdida |
|---|---|---|---|---|
| small | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |
| medium | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |
| large | 2.5 ms / 7.5 ms | 3.5 ms / 10.5 ms | 1 ms / 3 ms | 0 % / 2 % |

## Avisos

- **ERROR (funcional)** — La verificacion funcional del workflow no fue correcta (resultado: failure). Revisar los logs del publicador y del suscriptor.
- **ERROR (funcional)** — El experimento no termino correctamente (status=timeout).
- **ERROR (funcional)** — No se recibieron mensajes del payload 'small': no se evalua su rendimiento. Comprobar la conexion del publicador con ALMemory.
- **ERROR (funcional)** — No se recibieron mensajes del payload 'medium': no se evalua su rendimiento. Comprobar la conexion del publicador con ALMemory.
- **ERROR (funcional)** — No se recibieron mensajes del payload 'large': no se evalua su rendimiento. Comprobar la conexion del publicador con ALMemory.

_Resolucion de la medida: ciclo de sondeo medio 0.405 ms, P95 0.46 ms._
