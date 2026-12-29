# Laboratorio de detección con Wazuh

Monté un laboratorio casero con Wazuh 5.0, generé actividad sospechosa contra una máquina propia e investigué tres hallazgos como lo haría un analista SOC.

> Todas las pruebas se hicieron en equipos propios, dentro de una red privada y con fines de aprendizaje.

## Resumen

| # | Hallazgo | Severidad en Wazuh | MITRE ATT&CK | Resultado |
|---|---|---|---|---|
| 1 | Accesos fallidos por SSH | Low | T1110 | Detectado, sin acceso obtenido |
| 2 | Cuenta nueva con permisos de administrador | Low y medium | T1136.001, T1098 | Responsable e IP identificados |
| 3 | Archivo creado, modificado y borrado en `/root` | Low y medium | T1565.001, T1070.004 | Cambio recuperado pese al borrado |

## Entorno

| Equipo | Función |
|---|---|
| VM Wazuh 5.0.0 | Recibe, procesa y muestra los eventos |
| VM Ubuntu Server 24.04 (`victim-machine`) | Equipo monitoreado con el agente de Wazuh |
| PC con Windows (`192.168.100.7`) | Origen de las pruebas |

Las dos máquinas virtuales corren en VirtualBox, en modo puente.

---

## Hallazgo 1: accesos fallidos por SSH

- **Fecha:** 22/12/2026, 19:18, repetido a las 19:47 (UTC-3)
- **Origen:** 192.168.100.7
- **Usuario probado:** `poc-attacker` (no existe)
- **Regla:** Failed authentication attempt (low)

### Qué pasó

Se registraron 12 intentos fallidos en 2 minutos, desde una misma IP y contra un usuario inexistente. El patrón corresponde a fuerza bruta.

### Investigación

- Los registros de SSH de Ubuntu muestran los 12 fallos, entre las 19:18:03 y las 19:20:01.
- Un fallo aislado puede ser un error de tipeo. Lo sospechoso es la repetición.
- Un intento puede generar más de un evento, porque SSH y PAM registran por separado. Por eso conté intentos y no solo eventos.
- Ningún intento con `poc-attacker` obtuvo acceso.

### Conclusión y medidas

Prueba autorizada, detectada correctamente. En una empresa:

1. Comprobar si hubo un acceso correcto después de los fallos.
2. Bloquear la IP de origen y escalar si hubo acceso.
3. Usar llaves SSH en lugar de claves y limitar qué IP pueden conectarse.
4. Crear una alerta por repetición de fallos desde una misma IP.

![Hallazgo de acceso fallido](capturas/01-acceso-fallido.png)

---

## Hallazgo 2: cuenta nueva con permisos de administrador

- **Fecha:** 23/12/2026, 08:13:24 (UTC-3)
- **Responsable:** `victimmachine`, desde 192.168.100.7
- **Cuenta creada:** `poc-user`, agregada al grupo `sudo`
- **Reglas:** New user account created (low) y User added to privileged group sudo (medium)

### Línea de tiempo

| Hora | Evento |
|---|---|
| 08:12:09 | `victimmachine` ingresa por SSH |
| 08:13:24 | Crea `poc-user` y le da permisos de administrador |
| 08:18 (aprox.) | Borra la cuenta |

### Investigación

- Los hallazgos no indicaban quién había creado la cuenta. Los registros de `sudo` identificaron a `victimmachine`.
- Los registros de SSH mostraron la IP de origen.
- No hubo accesos SSH con `poc-user`.

### Relación con el hallazgo 1

Comparten la IP. Mi primera hipótesis fue que la clave se había obtenido por fuerza bruta, pero la descarté: no hubo fallos contra `victimmachine`, y su primer acceso (22/12, 19:05) fue anterior al ataque (19:18). En un caso real, investigaría si la clave fue robada o si actuó el propio titular.

### Conclusión y medidas

Prueba autorizada. En un caso real lo trataría como una posible intrusión con persistencia:

1. Aislar el equipo sin apagarlo, para conservar evidencia.
2. Escalar el caso y bloquear la IP de origen.
3. Bloquear `victimmachine` y restablecer sus credenciales.
4. Buscar otras cuentas, tareas programadas y archivos cambiados.

![Cuenta creada y agregada al grupo sudo](capturas/02-cuenta-nueva.png)

---

## Hallazgo 3: archivo creado, modificado y borrado en /root

- **Fecha:** 24/12/2026, 18:12:17 a 18:12:27 (UTC-3)
- **Archivo:** `/root/fim-test.txt`
- **Responsable:** `victimmachine`, con permisos de root mediante `sudo`
- **Reglas:** File created (low), File modified (medium) y File deleted (medium)

### Línea de tiempo

| Hora | Acción | Programa |
|---|---|---|
| 18:12:17 | Creado, 11 bytes | |
| 18:12:22 | Modificado, 32 bytes | `sh` |
| 18:12:27 | Borrado | `rm` |

### Investigación

- Configuré el monitoreo de `/root` con eBPF, para saber qué usuario y qué programa hacen cada cambio.
- Wazuh conservó el texto agregado ("Contenido modificado"), aunque el archivo ya no existe.
- El hash SHA-256 del archivo borrado coincide con el del modificado: no hubo cambios intermedios.
- El archivo existió unos 10 segundos, un patrón compatible con un intento de borrar rastros.

### Conclusión y medidas

Prueba autorizada. En una empresa:

1. Aislar el equipo para evitar que el ataque escale, sin apagarlo.
2. Escalar el caso y confirmar con el titular de la cuenta si fue él.
3. Hacer un análisis forense: qué más cambió, desde cuándo y cómo se obtuvo el acceso.
4. Corregir la causa y restablecer las credenciales.
5. Documentar lo ocurrido y ajustar las alertas, para reducir el riesgo de que se repita.

![Archivo creado, modificado y borrado](capturas/03-cambios-archivo.png)

---

## Problema que resolví

**Síntoma:** el agente figuraba conectado, pero no se guardaba ningún evento de `victim-machine`.

**Qué descarté:** el reloj de los equipos, la conexión del agente y las reglas de detección.

**Causa:** el Engine de Wazuh, que procesa los eventos, no respondía. Los registros del servidor mostraban `Connection refused` cada 10 minutos.

**Solución:** reinicié `wazuh-manager` y comprobé que volvieran a llegar eventos. Desde entonces, reviso el estado del Engine antes de cada práctica.

![Eventos antes y después de la recuperación](capturas/04-recuperacion-engine.png)

## Qué aprendí

- La gravedad no depende solo de los fallos, sino de si hubo acceso y qué pasó después.
- Hallazgos de severidad baja pueden ser críticos al relacionarlos.
- `@timestamp` indica cuándo se procesó un evento, no siempre cuándo ocurrió.
- Hay que separar lo probado de lo que se sospecha.
- Que un agente figure conectado no garantiza que se estén guardando sus eventos.
