# Laboratorio de detección con Wazuh

Monté un laboratorio casero con Wazuh 5.0, generé actividad sospechosa contra una máquina propia e investigué tres hallazgos como lo haría un analista SOC. Después audité la configuración de SSH de esa máquina con la guía CIS.

> Todas las pruebas se hicieron en equipos propios, dentro de una red privada y con fines de aprendizaje.

## Resumen

| # | Hallazgo | Severidad en Wazuh | MITRE ATT&CK | Resultado |
|---|---|---|---|---|
| 1 | Accesos fallidos por SSH | Low | T1110 | Detectado, sin acceso obtenido |
| 2 | Cuenta nueva con permisos de administrador | Low y medium | T1136.001, T1098 | Responsable e IP identificados |
| 3 | Archivo creado, modificado y borrado en `/root` | Low y medium | T1565.001, T1070.004 | Cambio recuperado pese al borrado |
| 4 | Auditoría de SSH con la guía CIS | No aplica | No aplica | De 17 controles fallados a 1, falso positivo |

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

## Hallazgo 4: auditoría de SSH con la guía CIS

- **Fecha:** 31/12/2026 y 01/01/2027 (UTC-3)
- **Equipo revisado:** `victim-machine`
- **Guía:** CIS Ubuntu Linux 24.04 LTS Benchmark v1.0.0
- **Herramienta:** Configuration Assessment de Wazuh, con comprobación manual

### Qué revisé y por qué

Revisé la configuración de SSH de mi Ubuntu de prueba comparándola con la guía CIS, usando Wazuh. Lo hice porque en el hallazgo 1 detecté un ataque de muchos intentos de clave por SSH.

### Resultado de cada escaneo

| Escaneo | Controles de SSH fallados | Qué pasó antes |
|---|---|---|
| 1 | [17](capturas/05-ssh-17-fallados.png) | Estado inicial |
| 2 | [8](capturas/06-ssh-8-fallados.png) | Cambié `PermitRootLogin`, `MaxAuthTries` y `LoginGraceTime` |
| 3 | [5](capturas/07-ssh-5-fallados.png) | Configuré `AllowUsers`, `MaxStartups` y `Banner` |
| 4 | [1](capturas/08-ssh-1-fallado.png) | Corregí los permisos, `ClientAlive`, `DisableForwarding` y `MACs` |

**No todos los controles bajaron por mis cambios.** Entre el primer escaneo y el segundo, al menos 7 dejaron de fallar sin que los tocara. La causa no está probada. Sospecho que el primer escaneo no pudo leer la configuración de SSH.

### Qué corregí después del segundo escaneo

| Control | Antes | Después |
|---|---|---|
| Usuarios permitidos (`AllowUsers`) | Sin lista | Solo `victimmachine` |
| Conexiones sin autenticar (`MaxStartups`) | `10:30:100` | `10:30:60` |
| Cartel de aviso (`Banner`) | Ninguno | `/etc/issue.net` |
| Permisos de `sshd_config` | 644 | 600 |
| `ClientAliveInterval` / `ClientAliveCountMax` | 0 / 3 | 15 / 3 |
| `DisableForwarding` | `no` | `yes` |
| `MACs` | Incluían `umac-64` y `hmac-sha1` | Solo `hmac-sha2` |

### El problema más importante

No había una lista de usuarios permitidos (`AllowUsers`), por lo que un atacante podía probar claves con cualquier cuenta existente. Lo corregí creando la lista y lo comprobé intentando entrar con `root`. El registro mostró:

```
User root from [IP omitida] not allowed because not listed in AllowUsers
```

### El control que sigue en rojo

`PermitRootLogin` (regla 35659) es un falso positivo:

- **Valor real:** `sudo sshd -T` responde `permitrootlogin no`, es decir, el ajuste está aplicado.
- **Por qué falla igual:** la regla exige cumplir todas sus pruebas (`condition: all`), y una busca la línea en `/etc/ssh/sshd_config`. Yo la escribí en `/etc/ssh/sshd_config.d/10-cis.conf`.

### Conclusión

No alcanza con mirar el panel de Wazuh, porque puede dar falsos positivos. Por eso, antes de dar un fallo por real, lo compruebo a mano en la máquina, empezando por los más graves.

![Primer escaneo: 17 controles de SSH fallados](capturas/05-ssh-17-fallados.png)

![Último escaneo: 1 control fallado, falso positivo](capturas/08-ssh-1-fallado.png)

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
