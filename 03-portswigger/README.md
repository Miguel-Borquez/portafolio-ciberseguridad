# Laboratorios de PortSwigger

Fallos web practicados en la [Web Security Academy](https://portswigger.net/web-security)
de PortSwigger, un entorno gratuito y autorizado para este tipo de pruebas.

## SQL injection

### 1. [SQL injection en la cláusula WHERE que permite ver datos ocultos](https://portswigger.net/web-security/sql-injection/lab-retrieve-hidden-data)

- **Fallo y causa:** la página pega directo en la consulta lo que escribe el
  usuario, sin separarlo de la orden. Por eso, lo que se escribió dejó de ser
  un dato y pasó a ser parte de la orden. La comilla cierra el dato antes de
  tiempo, `OR 1=1` siempre es verdad y `--` anula el resto, incluido
  `released = 1`, que ocultaba los productos sin publicar.
- **Impacto para un negocio:** un atacante podría ver información que no es
  para cualquier persona, sino solo para el personal de la empresa. Podría
  llegar a datos personales, financieros o legales, lo que sería más grave.
  Se pierde la confidencialidad de la empresa. Si además pudiera modificar
  los datos, también se perdería la integridad, algo que este laboratorio
  no prueba.
- **Cómo lo encontré:** vi que al elegir una categoría cambiaba el final de
  la dirección de la página. Agregué una comilla simple en ese lugar y la web
  respondió con un error 500, una señal de que mi texto podía estar alterando
  la consulta. Hasta ahí llegué solo; para completar el laboratorio me apoyé
  en un video de las soluciones de la comunidad.
- **Código vulnerable y código corregido:** el laboratorio no muestra su
  código, así que este es un ejemplo en Python, con una consulta como la que
  describe el laboratorio. La explicación y la corrección las trabajé con ayuda.

  Vulnerable:

  ```python
  consulta = "SELECT * FROM products WHERE category = '" + categoria + "' AND released = 1"
  cursor.execute(consulta)
  ```

  Corregido, con una consulta parametrizada:

  ```python
  consulta = "SELECT * FROM products WHERE category = ? AND released = 1"
  cursor.execute(consulta, (categoria,))
  ```

  El `?` reserva un lugar para el dato. La base lo busca entero, tal cual, y
  nunca lo lee como parte de la orden.

- **Cómo comprobaría que quedó resuelto:** con la corrección aplicada,
  primero escribiría `Gifts` y tendrían que aparecer solo los productos
  publicados de esa categoría. Después escribiría `Gifts' OR 1=1--` y no
  tendría que aparecer ninguno. La primera prueba muestra que la tienda sigue
  andando; la segunda, que el ataque ya no funciona.

  | Lo que se escribe | Antes | Después |
  |---|---|---|
  | `Gifts` | Regalos publicados | Regalos publicados |
  | `Gifts' OR 1=1--` | Todos, también los ocultos | Ninguno |
