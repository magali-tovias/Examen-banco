-- =====================================================================
-- Inicialización de la base de datos del Sistema Bancario (SQLite)
--
-- Este script es la ÚNICA fuente del esquema: lo ejecuta la aplicación
-- al arrancar (BaseDatos.crear_tablas) y también inicializar_bd.py.
-- Es idempotente: puede ejecutarse varias veces sin perder datos.
--
-- Convención: el dinero se guarda en CENTAVOS (enteros) para evitar
-- errores de redondeo de los números decimales.
-- =====================================================================

-- Cuentas bancarias. El número es único (llave primaria).
CREATE TABLE IF NOT EXISTS cuentas(
    numero          TEXT    PRIMARY KEY,
    titular         TEXT    NOT NULL,
    saldo           INTEGER NOT NULL DEFAULT 0 CHECK (saldo >= 0),
    fecha_apertura  TEXT    NOT NULL
);

-- Movimientos (depósitos y retiros). Cada uno pertenece a una cuenta
-- existente (llave foránea) y guarda el saldo que dejó la operación.
CREATE TABLE IF NOT EXISTS movimientos(
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_cuenta     TEXT    NOT NULL REFERENCES cuentas(numero),
    tipo              TEXT    NOT NULL CHECK (tipo IN ('DEPOSITO','RETIRO')),
    importe           INTEGER NOT NULL CHECK (importe > 0),
    fecha             TEXT    NOT NULL,
    saldo_resultante  INTEGER NOT NULL
);

-- Acelera la consulta del historial de una cuenta.
CREATE INDEX IF NOT EXISTS idx_movimientos_cuenta
    ON movimientos(numero_cuenta, id);
