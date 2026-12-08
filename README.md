# Sistema Bancario

Aplicación de escritorio desarrollada en **Python**, utilizando
**Tkinter** para la interfaz gráfica y **SQLite** para almacenar cuentas
y movimientos bancarios. El sistema utiliza datos ficticios y permite
abrir cuentas, consultar saldos, realizar depósitos y retiros, y revisar
el historial de operaciones.

## Características principales

-   Apertura de cuentas con nombre completo del titular.
-   Generación de un número de cuenta único.
-   Saldo inicial de **\$0.00**.
-   Búsqueda de cuentas por número.
-   Depósitos y retiros con importes positivos de hasta dos decimales.
-   Consulta del saldo disponible y del historial de movimientos.
-   Almacenamiento persistente de la información en SQLite.
-   Validación de datos y mensajes claros cuando una operación no puede
    realizarse.

## Tecnologías utilizadas

-   **Python 3.9 o superior**
-   **Tkinter**, para la interfaz gráfica.
-   **SQLite**, para la base de datos (incluido con Python).

No se requieren paquetes externos instalados mediante `pip`. Es
necesario contar con una instalación de Python que incluya Tkinter.

## Organización y arquitectura

El programa concentra el código en el archivo `sistema_bancario.py` y
separa las responsabilidades en tres capas:

  -----------------------------------------------------------------------
  Capa                    Clase                   Responsabilidad
  ----------------------- ----------------------- -----------------------
  Interfaz                `BancoApp`              Muestra la ventana, los
                                                  formularios, los
                                                  botones, el saldo y el
                                                  historial. Captura los
                                                  datos del usuario.

  Reglas bancarias        `Banco`                 Valida titulares e
                                                  importes y realiza las
                                                  operaciones bancarias.

  Acceso a datos          `BaseDatos`             Gestiona SQLite,
                                                  ejecuta consultas
                                                  parametrizadas y guarda
                                                  el saldo y el
                                                  movimiento en una misma
                                                  transacción.
  -----------------------------------------------------------------------

También se utiliza `ErrorBancario` para comunicar errores de las
operaciones. Las funciones `dinero()` y `fecha_visible()` permiten dar
formato a los importes y las fechas.

### Flujo de una operación

1.  El usuario selecciona una acción desde la ventana de `BancoApp`.
2.  La interfaz obtiene los datos de los campos y llama al método
    correspondiente de `Banco`.
3.  `Banco` valida la cuenta y el importe antes de solicitar el registro
    de la operación.
4.  `BaseDatos` actualiza el saldo y registra el movimiento dentro de
    una sola transacción.
5.  Si ocurre un error, la operación se revierte y la interfaz muestra
    el mensaje correspondiente.

## Requisitos

-   Python **3.9 o superior**.
-   Tkinter.
-   SQLite, incluido con Python.
-   Sistema operativo Windows, macOS o Linux.

### Instalación de Tkinter

En Windows, instala Python desde [python.org](https://www.python.org/) y
asegúrate de marcar las opciones **tcl/tk and IDLE** y **Add python.exe
to PATH**.

En macOS, instala Python desde [python.org](https://www.python.org/).

En Ubuntu o Debian, puedes instalar Tkinter con:

``` bash
sudo apt install python3 python3-tk
```

Para comprobar la instalación:

``` bash
python --version
python -c "import tkinter; print('Tkinter OK')"
```

En Linux y macOS puede ser necesario utilizar `python3` en lugar de
`python`.

## Instalación y ejecución

1.  Descarga o clona el repositorio.
2.  Coloca el archivo `sistema_bancario.py` en una carpeta.
3.  Abre una terminal en esa carpeta.
4.  Ejecuta uno de los siguientes comandos según lo que necesites.

### Inicializar la base de datos

Crea el archivo `banco.db` vacío:

``` bash
python sistema_bancario.py --inicializar
```

Para inicializarla y agregar dos cuentas ficticias de demostración:

``` bash
python sistema_bancario.py --inicializar --demo
```

### Abrir la aplicación

``` bash
python sistema_bancario.py
```

Si el archivo `banco.db` todavía no existe, la aplicación lo crea
automáticamente al iniciar.

### Ejecutar las pruebas

``` bash
python sistema_bancario.py --pruebas
```

> Si tu equipo utiliza `python3` o `py` como comando de Python,
> sustituye `python` por el comando correspondiente.

## Uso de la aplicación

La ventana principal, titulada **Sistema Bancario**, contiene los campos
de titular, número de cuenta, importe y saldo. También incluye los
botones **Abrir cuenta**, **Buscar**, **Depositar**, **Retirar**,
**Limpiar** y **Salir**, además de una tabla con el historial.

### Abrir una cuenta

1.  Escribe el nombre completo del titular, incluyendo nombre y
    apellido.
2.  Selecciona **Abrir cuenta**.
3.  El sistema muestra un aviso con el titular, el número asignado y el
    saldo inicial de \$0.00.
4.  El número de cuenta queda disponible en el formulario.

### Buscar una cuenta

1.  Escribe el número de cuenta.
2.  Selecciona **Buscar**.
3.  La aplicación muestra el titular, el saldo actual y el historial de
    movimientos.

### Depositar o retirar dinero

1.  Escribe el número de cuenta y el importe.
2.  Utiliza un formato válido, por ejemplo `1000`, `350.50` o
    `$1,000.00`.
3.  Selecciona **Depositar** o **Retirar**.
4.  Si la operación es válida, se actualizan el saldo y el historial y
    aparece un mensaje de confirmación.

Un retiro por el importe exacto del saldo disponible deja la cuenta en
**\$0.00**.

### Limpiar y salir

-   **Limpiar:** vacía los campos y la tabla de la ventana, pero no
    elimina la información guardada en la base de datos.
-   **Salir:** solicita confirmación antes de cerrar el programa. Los
    datos permanecen guardados para la siguiente ejecución.

## Base de datos

La información se almacena en el archivo SQLite `banco.db`, ubicado
junto al programa.

La base de datos utiliza dos tablas principales:

### `cuentas`

Almacena el número de cuenta, el titular, el saldo y la fecha de
apertura. El número de cuenta funciona como llave primaria y el saldo no
puede ser negativo.

### `movimientos`

Almacena el identificador del movimiento, el número de cuenta
relacionado, el tipo de operación, el importe, la fecha y el saldo
resultante. El tipo de operación se limita a `DEPOSITO` o `RETIRO`, y
cada movimiento está relacionado con una cuenta mediante una llave
foránea.

Los saldos y los importes se guardan en **centavos como números
enteros**, para evitar errores de redondeo. Cada operación válida
actualiza el saldo y registra el movimiento dentro de una misma
transacción. Si falla, se realiza una reversión (*rollback*) para
conservar los datos anteriores.

## Validaciones y mensajes de error

El sistema contempla, entre otras, las siguientes validaciones:

  -----------------------------------------------------------------------
  Situación                           Comportamiento
  ----------------------------------- -----------------------------------
  Nombre con números o símbolos       Solicita corregir el nombre.

  Nombre incompleto                   Solicita el nombre y apellido del
                                      titular.

  Número de cuenta vacío              Solicita indicar el número de
                                      cuenta.

  Cuenta inexistente                  Informa que la cuenta no está
                                      registrada.

  Importe vacío, negativo o con       Rechaza el importe e indica el
  formato incorrecto                  formato esperado.

  Importe igual a cero                Solicita un importe mayor que
                                      \$0.00.

  Retiro superior al saldo disponible Informa que el saldo es
                                      insuficiente.
  -----------------------------------------------------------------------

Cuando una operación se rechaza, el saldo y el historial permanecen sin
cambios.

## Pruebas de funcionamiento

El examen práctico establece los siguientes casos mínimos para comprobar
el funcionamiento:

  -----------------------------------------------------------------------
  Prueba                  Acción                  Resultado esperado
  ----------------------- ----------------------- -----------------------
  1                       Abrir una cuenta        Se asigna un número
                                                  único y el saldo inicia
                                                  en \$0.00.

  2                       Depositar \$1,000.00    El saldo queda en
                                                  \$1,000.00.

  3                       Retirar \$350.00        El saldo queda en
                                                  \$650.00.

  4                       Intentar retirar        Se rechaza por saldo
                          \$700.00                insuficiente y se
                                                  conserva el saldo de
                                                  \$650.00.

  5                       Intentar depositar un   Se rechaza la operación
                          importe inválido        y no cambia el saldo ni
                                                  el historial.

  6                       Cerrar y volver a abrir La cuenta, el saldo y
                          la aplicación           los movimientos siguen
                                                  disponibles.

  7                       Retirar \$650.00        El saldo queda en
                                                  \$0.00.
  -----------------------------------------------------------------------

Las evidencias de ejecución y los resultados obtenidos deben acompañar
la entrega del proyecto.

## Problemas frecuentes

  -----------------------------------------------------------------------
  Problema                            Posible solución
  ----------------------------------- -----------------------------------
  `No module named 'tkinter'`         Instala Tkinter siguiendo las
                                      instrucciones de tu sistema
                                      operativo.

  El comando `python` no se reconoce  Revisa la instalación de Python y
                                      la opción `Add python.exe to PATH`;
                                      también puedes probar `py` en
                                      Windows o `python3` en Linux/macOS.

  `database is locked`                Cierra las demás instancias de la
                                      aplicación que estén utilizando el
                                      mismo archivo `banco.db`.

  Necesitas comenzar con datos nuevos Cierra la aplicación y elimina
                                      `banco.db`. Al iniciar de nuevo, se
                                      creará una base de datos vacía.
  -----------------------------------------------------------------------

## Entrega del proyecto

Para la entrega del examen práctico, el repositorio debe ser accesible
para su evaluación e incluir:

-   Código fuente documentado.
-   Inicialización de la base de datos.
-   Este archivo README con la guía de instalación y ejecución.
-   Manual de usuario.
-   Evidencias de las pruebas realizadas.

Durante la presentación se debe ejecutar la aplicación y explicar cómo
colaboran las clases `BancoApp`, `Banco` y `BaseDatos`.

## Información académica

**Asignatura:** Programación Orientada a Objetos\
**Proyecto:** Examen práctico final -- Sistema bancario de escritorio\
**Profesora:** M.E.R. Maira Selene Ríos Gómez

------------------------------------------------------------------------

*Este proyecto utiliza datos ficticios y tiene fines académicos.*
