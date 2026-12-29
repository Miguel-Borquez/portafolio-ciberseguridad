# Detector de accesos sospechosos en Python

Script que lee los registros de SSH de un servidor Linux y avisa cuando encuentra patrones de acceso sospechosos. Usa solo la biblioteca estándar de Python.

> Los registros de ejemplo son inventados. Los usuarios no existen y las IP pertenecen a rangos reservados para documentación (RFC 5737).

## Qué detecta

| Alerta | Condición | Ventana |
|---|---|---|
| CRITICA | Acceso correcto después de 5 o más fallos desde la misma IP | 1 minuto |
| ALTA | 5 o más fallos desde la misma IP | 5 minutos |
| MEDIA | Una IP falla con 4 o más usuarios distintos | 5 minutos |
| BAJA | Acceso correcto entre las 00:00 y las 05:59 | No aplica |

La regla crítica avisa aunque el usuario que entra sea distinto del que falló.

**Por qué elegí estos límites.** Un atacante prueba claves de forma continua. Una persona cansada o dormida, en cambio, a la segunda falla se toma un momento para ver qué está escribiendo mal. Por eso 5 fallos en un minuto apuntan más a un ataque que a un error.

**Sobre la regla baja.** El horario se puede leer de dos maneras: un atacante puede aprovechar la madrugada porque hay poco tráfico, pero justamente por eso un acceso a esa hora es más fácil de identificar.

**Por qué la dejo en BAJA.** La hora es una sola señal y no alcanza para afirmar que es un ataque, pero igual corroboraría el acceso. Tampoco me alarmaría que alguien entre al segundo o tercer intento. La subiría a crítica si antes hubo más de 5 fallos o pruebas con distintos usuarios.

## Cómo usarlo

Necesita Python 3.11 o superior.

1. Exportar los registros en el servidor:

   ```bash
   sudo journalctl -u ssh --since "2 days ago" -o short-iso --no-pager > auth.log
   ```

   El formato `short-iso` es obligatorio: el script necesita la fecha completa.

2. Ejecutar el detector:

   ```bash
   python detector.py auth.log
   ```

## Pruebas

### Registro con un caso para cada regla

`python detector.py ejemplo-alertas.log`

```text
Eventos leídos: 16
[ALTA] 203.0.113.10: 5 fallos en 5 minutos
[ALTA] 203.0.113.20: 5 fallos en 5 minutos
[CRITICA] 28/12 11:00:50 203.0.113.20 entró como operador después de 5 fallos en 1 minuto
[MEDIA] 28/12 15:00:35 203.0.113.50 probó 4 usuarios distintos: admin, guest, oracle, test
[BAJA] 28/12 03:15:00 203.0.113.60 entró como analista
```

Son cinco líneas para cuatro reglas porque el caso crítico también dispara la alerta alta: primero hay 5 fallos y después un acceso.

### Registro con actividad normal

`python detector.py ejemplo-normal.log`

```text
Eventos leídos: 8
```

No genera alertas, aunque incluye errores de tipeo seguidos de un acceso correcto y un acceso a las 06:00 en punto.

### Registro real de mi laboratorio

Lo probé con los registros de una máquina propia, que no se publican. Contenían 24 fallos y 4 accesos correctos desde una sola IP. El resultado fue una alerta ALTA.

El primer acceso correcto posterior al último fallo ocurrió 12 horas y 24 minutos después. La regla crítica no avisó porque quedó fuera de su ventana.

## Comparación con Wazuh

Mismo período y mismo equipo (22/12/2026, de 18:55 a 20:00, UTC-3):

| | Wazuh 5.0 | Mi script |
|---|---|---|
| Fallos registrados | 6 | 24 |
| Qué muestra | Los eventos, a medida que los procesa | Una alerta por IP al llegar a 5 fallos |
| Severidad | Low | ALTA |

**Por qué los números no coinciden.** Los 6 fallos de Wazuh son los de las 19:47 y 19:48. Los 18 que faltan son anteriores a las 19:46, cuando se recuperó el Engine, que estaba caído. Lo más probable es que falten por esa caída.

**Qué vio mi script que Wazuh no.** Pudo ver los 24 fallos aunque el Engine estuviera caído, porque quedaron registrados en la máquina víctima y el script los lee desde ahí.

**Qué ve Wazuh que mi script no.** El script solo lee los accesos por SSH: no detecta si se modifican archivos o usuarios. Además, me entero recién al ejecutarlo. Con Wazuh lo puedo ver casi al instante, más todavía si configuro alertas.

**Cómo detectaría una caída así.** Si Wazuh no muestra eventos de un equipo, pero la máquina sí los tiene en sus registros, algo está fallando y hay que revisarlo.

**Cuál usaría.** Los dos, porque son complementarios: si uno se cae, puede estar el otro.

## Falso positivo posible

**Caso:** un ingreso de madrugada para hacer mantenimiento. Es el horario en que se hace, porque nadie está usando la infraestructura. La regla baja avisaría aunque el acceso sea legítimo.

**Cómo lo reduciría:** con una excepción para un usuario determinado, el que hace el mantenimiento.

**Riesgo:** ignoraríamos la alerta también cuando la amenaza es real, por ejemplo si alguien usa esa cuenta.

**Mejora que aplicaría (todavía no está programada):**

- Exigir que coincidan el usuario, su IP habitual y el horario.
- Registrar el acceso en lugar de ignorarlo.
- No aplicar nunca la excepción a la regla crítica.

## Qué haría ante una alerta crítica

1. Aislar el equipo, sin apagarlo.
2. Bloquear la cuenta y quitarle los permisos, para que el atacante no pueda seguir escalando.
3. Hacer un análisis forense.
4. Aplicar nuevas reglas para contrarrestar futuros ataques.

## Limitaciones

- La regla crítica no detecta ataques lentos: con menos de 5 fallos por minuto, el acceso posterior no genera la alerta.
- La regla baja termina a las 05:59:59. Un acceso a las 06:00 en punto no avisa.
- Las reglas ALTA y MEDIA avisan una sola vez por IP. Un segundo ataque desde la misma IP no genera otra alerta.
- Los fallos se cuentan por IP. Un ataque repartido entre muchas IP puede pasar inadvertido.
- Analiza un archivo ya exportado, no vigila en tiempo real.

## Conclusiones

Qué aprendí:

- A auditar registros y a crear avisos para una o varias "puertas de entrada".
- A distinguir cuándo un acceso es crítico, cuándo solo hay que corroborarlo y cuándo es un error o un falso positivo.
- Cómo funciona un sistema de monitoreo y cómo se hace "a la antigua", leyendo los registros directamente en la máquina.
