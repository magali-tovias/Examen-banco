import tkinter as tk
from tkinter import ttk, messagebox
import sqlite3
import os
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import datetime
from decimal import Decimal


# Archivo de la base de datos (junto al programa) y formato de fechas
ARCHIVO_BD = os.path.join(os.path.dirname(os.path.abspath(__file__)), "banco.db")
FORMATO_FECHA = "%Y-%m-%d %H:%M:%S"

# Esquema de la base de datos (el dinero se guarda en centavos)
ESQUEMA_SQL = """
CREATE TABLE IF NOT EXISTS cuentas(
    numero          TEXT    PRIMARY KEY,
    titular         TEXT    NOT NULL,
    saldo           INTEGER NOT NULL DEFAULT 0 CHECK (saldo >= 0),
    fecha_apertura  TEXT    NOT NULL
);
CREATE TABLE IF NOT EXISTS movimientos(
    id                INTEGER PRIMARY KEY AUTOINCREMENT,
    numero_cuenta     TEXT    NOT NULL REFERENCES cuentas(numero),
    tipo              TEXT    NOT NULL CHECK (tipo IN ('DEPOSITO','RETIRO')),
    importe           INTEGER NOT NULL CHECK (importe > 0),
    fecha             TEXT    NOT NULL,
    saldo_resultante  INTEGER NOT NULL
);
CREATE INDEX IF NOT EXISTS idx_movimientos_cuenta
    ON movimientos(numero_cuenta, id);
"""


# =========================================================
# EXCEPCIONES DEL BANCO (mensajes listos para el usuario)
# =========================================================
class ErrorBancario(Exception):
    pass


# =========================================================
# FORMATO DE DINERO Y FECHAS
# =========================================================
def dinero(centavos):

    return f"${centavos / 100:,.2f}"


def fecha_visible(fecha_iso):

    return datetime.strptime(fecha_iso, FORMATO_FECHA).strftime("%d/%m/%Y %H:%M")


# =========================================================
# ACCESO A DATOS (único que conoce SQLite)
# =========================================================
class BaseDatos:

    def __init__(self, archivo=ARCHIVO_BD):

        # Crear o conectar con la base de datos
        self.conexion = sqlite3.connect(archivo)
        self.conexion.execute("PRAGMA foreign_keys = ON")
        self.cursor = self.conexion.cursor()

        # Crear tablas
        self.crear_tablas()

    # =====================================================
    # CREAR TABLAS
    # =====================================================
    def crear_tablas(self):

        self.conexion.executescript(ESQUEMA_SQL)
        self.conexion.commit()

    # =====================================================
    # CUENTAS
    # =====================================================
    def insertar_cuenta(self, numero, titular):

        fecha = datetime.now().strftime(FORMATO_FECHA)

        self.cursor.execute(
            """
            INSERT INTO cuentas (numero, titular, saldo, fecha_apertura)
            VALUES (?, ?, 0, ?)
            """,
            (numero, titular, fecha)
        )
        self.conexion.commit()

    def ultimo_numero(self):

        # Se ignoran números largos de versiones anteriores
        self.cursor.execute(
            """
            SELECT MAX(CAST(numero AS INTEGER))
            FROM cuentas
            WHERE length(numero) <= 4
            """
        )
        fila = self.cursor.fetchone()
        return fila[0] or 0

    def obtener_cuenta(self, numero):

        self.cursor.execute(
            "SELECT numero, titular, saldo FROM cuentas WHERE numero = ?",
            (numero,)
        )
        return self.cursor.fetchone()

    # =====================================================
    # MOVIMIENTOS (saldo y movimiento en UNA sola transacción)
    # =====================================================
    def registrar_movimiento(self, numero, tipo, centavos):

        fecha = datetime.now().strftime(FORMATO_FECHA)

        try:
            self.cursor.execute("BEGIN IMMEDIATE")

            self.cursor.execute(
                "SELECT saldo FROM cuentas WHERE numero = ?",
                (numero,)
            )
            fila = self.cursor.fetchone()

            if fila is None:
                raise ErrorBancario("La cuenta indicada no existe.")

            if tipo == "DEPOSITO":
                nuevo = fila[0] + centavos
            else:
                nuevo = fila[0] - centavos

            if nuevo < 0:
                raise ErrorBancario(
                    f"Saldo insuficiente. Saldo disponible: ${fila[0] / 100:,.2f}"
                )

            self.cursor.execute(
                "UPDATE cuentas SET saldo = ? WHERE numero = ?",
                (nuevo, numero)
            )
            self.cursor.execute(
                """
                INSERT INTO movimientos
                    (numero_cuenta, tipo, importe, fecha, saldo_resultante)
                VALUES (?, ?, ?, ?, ?)
                """,
                (numero, tipo, centavos, fecha, nuevo)
            )

            self.conexion.commit()
            return nuevo

        except Exception:
            # Si algo falla, el saldo y el historial quedan intactos
            self.conexion.rollback()
            raise

    def historial(self, numero):

        self.cursor.execute(
            """
            SELECT fecha, tipo, importe, saldo_resultante
            FROM movimientos
            WHERE numero_cuenta = ?
            ORDER BY id DESC
            """,
            (numero,)
        )
        return self.cursor.fetchall()

    def cerrar(self):

        self.conexion.close()


# =========================================================
# REGLAS BANCARIAS (validaciones y operaciones)
# =========================================================
class Banco:

    def __init__(self, base_datos):

        self.bd = base_datos

    # =====================================================
    # VALIDAR DATOS
    # =====================================================
    def validar_titular(self, nombre):

        nombre = " ".join(nombre.split())

        if not re.fullmatch(r"[^\W\d_]+(?:[ .'\-]+[^\W\d_]+)*\.?", nombre):
            raise ErrorBancario("El nombre solo puede contener letras y espacios.")

        if len(nombre.split(" ")) < 2:
            raise ErrorBancario(
                "Escriba el nombre completo del titular (nombre y apellido)."
            )

        return nombre

    def validar_importe(self, texto):

        # Acepta 1000, 350.50, $1,000.00 y devuelve centavos
        texto = texto.strip().lstrip("$").strip()

        if not re.fullmatch(r"(\d+|\d{1,3}(,\d{3})+)(\.\d{1,2})?", texto):
            raise ErrorBancario(
                "Importe inválido. Use un número positivo con hasta dos decimales."
            )

        valor = Decimal(texto.replace(",", ""))

        if valor <= 0:
            raise ErrorBancario("El importe debe ser mayor que $0.00.")

        return int(valor * 100)

    # =====================================================
    # ABRIR CUENTA
    # =====================================================
    def abrir_cuenta(self, titular):

        nombre = self.validar_titular(titular)

        for _ in range(20):
            numero = f"{self.bd.ultimo_numero() + 1:04d}"

            try:
                self.bd.insertar_cuenta(numero, nombre)
                return numero, nombre

            except sqlite3.IntegrityError:
                # Número ocupado: se intenta con el siguiente
                continue

        raise ErrorBancario("No se pudo generar un número de cuenta único.")

    # =====================================================
    # CONSULTAR, DEPOSITAR Y RETIRAR
    # =====================================================
    def obtener_cuenta(self, numero):

        numero = numero.strip()

        if numero == "":
            raise ErrorBancario("Indique el número de cuenta.")

        cuenta = self.bd.obtener_cuenta(numero)

        if cuenta is None:
            raise ErrorBancario("La cuenta indicada no existe.")

        return cuenta

    def depositar(self, numero, importe):

        return self.bd.registrar_movimiento(
            self.obtener_cuenta(numero)[0], "DEPOSITO", self.validar_importe(importe)
        )

    def retirar(self, numero, importe):

        return self.bd.registrar_movimiento(
            self.obtener_cuenta(numero)[0], "RETIRO", self.validar_importe(importe)
        )

    def historial(self, numero):

        return self.bd.historial(self.obtener_cuenta(numero)[0])


# =========================================================
# INTERFAZ
# =========================================================
class BancoApp:

    def __init__(self, ventana, banco, base_datos):
        self.ventana = ventana
        self.ventana.title("Sistema Bancario")
        self.ventana.geometry("1000x620")
        self.ventana.config(bg="#E8F5E9")

        self.banco = banco
        self.bd = base_datos

        # -----------------------------
        # TÍTULO
        # -----------------------------
        titulo = tk.Label(
            self.ventana,
            text="SISTEMA BANCARIO",
            font=("Arial", 20, "bold"),
            bg="#C8E6C9",
            fg="#1B5E20"
        )
        titulo.pack(pady=15)

        # -----------------------------
        # FRAME DE DATOS
        # -----------------------------
        frame_datos = tk.Frame(self.ventana, bg="#A5D6A7")
        frame_datos.pack(pady=10)

        # Titular
        tk.Label(frame_datos, text="Titular:", bg="#A5D6A7", fg="#1B3A1F",
                 font=("Arial", 11)).grid(row=0, column=0, padx=10, pady=8, sticky="e")
        self.txt_titular = tk.Entry(frame_datos, width=35)
        self.txt_titular.grid(row=0, column=1, padx=10)

        # Número de cuenta
        tk.Label(frame_datos, text="No. de cuenta:", bg="#A5D6A7", fg="#1B3A1F",
                 font=("Arial", 11)).grid(row=0, column=2, padx=10, pady=8, sticky="e")
        self.txt_numero = tk.Entry(frame_datos, width=35)
        self.txt_numero.grid(row=0, column=3, padx=10)

        # Importe
        tk.Label(frame_datos, text="Importe ($):", bg="#A5D6A7", fg="#1B3A1F",
                 font=("Arial", 11)).grid(row=1, column=0, padx=10, pady=8, sticky="e")
        self.txt_importe = tk.Entry(frame_datos, width=35)
        self.txt_importe.grid(row=1, column=1, padx=10)

        # Saldo
        tk.Label(frame_datos, text="Saldo:", bg="#A5D6A7", fg="#1B3A1F",
                 font=("Arial", 11)).grid(row=1, column=2, padx=10, pady=8, sticky="e")
        self.lbl_saldo = tk.Label(frame_datos, text="—", bg="#A5D6A7", fg="#1B5E20",
                                  font=("Arial", 14, "bold"))
        self.lbl_saldo.grid(row=1, column=3, padx=10, sticky="w")

        # -----------------------------
        # FRAME DE BOTONES
        # -----------------------------
        frame_botones = tk.Frame(self.ventana, bg="#A5D6A7")
        frame_botones.pack(pady=15)

        tk.Button(frame_botones, text="Abrir cuenta", width=12, bg="#2E7D32",
                  fg="white", command=self.abrir_cuenta).grid(row=0, column=0, padx=5)

        tk.Button(frame_botones, text="Buscar", width=12, bg="#F9A825",
                  fg="white", command=self.consultar).grid(row=0, column=1, padx=5)

        tk.Button(frame_botones, text="Depositar", width=12, bg="#00897B",
                  fg="white", command=self.depositar).grid(row=0, column=2, padx=5)

        tk.Button(frame_botones, text="Retirar", width=12, bg="#D84315",
                  fg="white", command=self.retirar).grid(row=0, column=3, padx=5)

        tk.Button(frame_botones, text="Limpiar", width=12, bg="#78909C",
                  fg="white", command=self.limpiar).grid(row=0, column=4, padx=5)

        tk.Button(frame_botones, text="Salir", width=12, bg="#4E342E",
                  fg="white", command=self.salir).grid(row=0, column=5, padx=5)

        # -----------------------------
        # DATAGRID - HISTORIAL
        # -----------------------------
        estilo = ttk.Style()
        estilo.theme_use("clam")
        estilo.configure("Treeview", background="#F1F8E9", fieldbackground="#F1F8E9",
                         foreground="#1B3A1F", rowheight=24)
        estilo.configure("Treeview.Heading", background="#2E7D32",
                         foreground="white", font=("Arial", 10, "bold"))
        estilo.map("Treeview", background=[("selected", "#00897B")])

        frame_tabla = tk.Frame(self.ventana)
        frame_tabla.pack(pady=10, padx=20, fill="both", expand=True)

        self.tabla = ttk.Treeview(
            frame_tabla,
            columns=("fecha", "tipo", "importe", "saldo"),
            show="headings"
        )

        self.tabla.heading("fecha", text="Fecha y hora")
        self.tabla.heading("tipo", text="Operación")
        self.tabla.heading("importe", text="Importe")
        self.tabla.heading("saldo", text="Saldo resultante")

        self.tabla.column("fecha", width=200)
        self.tabla.column("tipo", width=150)
        self.tabla.column("importe", width=150, anchor="e")
        self.tabla.column("saldo", width=150, anchor="e")

        # Barra de desplazamiento
        scroll = ttk.Scrollbar(frame_tabla, orient="vertical",
                               command=self.tabla.yview)
        self.tabla.configure(yscrollcommand=scroll.set)
        scroll.pack(side="right", fill="y")

        self.tabla.pack(fill="both", expand=True)

    # =====================================================
    # ABRIR CUENTA
    # =====================================================
    def abrir_cuenta(self):

        try:
            numero, titular = self.banco.abrir_cuenta(self.txt_titular.get())
        except ErrorBancario as e:
            messagebox.showwarning("Advertencia", str(e))
            return

        messagebox.showinfo(
            "Cuenta abierta",
            f"Titular: {titular}\nNúmero de cuenta: {numero}\nSaldo inicial: $0.00"
        )

        self.txt_titular.delete(0, tk.END)
        self.txt_numero.delete(0, tk.END)
        self.txt_numero.insert(0, numero)
        self.consultar()

    # =====================================================
    # BUSCAR / CONSULTAR CUENTA
    # =====================================================
    def consultar(self):

        try:
            numero, titular, saldo = self.banco.obtener_cuenta(self.txt_numero.get())
        except ErrorBancario as e:
            self.lbl_saldo.config(text="—")
            self.llenar_historial([])
            messagebox.showwarning("Buscar", str(e))
            return

        self.txt_titular.delete(0, tk.END)
        self.txt_titular.insert(0, titular)
        self.lbl_saldo.config(text=dinero(saldo))
        self.llenar_historial(self.banco.historial(numero))

    # =====================================================
    # DEPOSITAR Y RETIRAR
    # =====================================================
    def depositar(self):

        self.operar(self.banco.depositar, "Depósito")

    def retirar(self):

        self.operar(self.banco.retirar, "Retiro")

    def operar(self, accion, nombre):

        try:
            accion(self.txt_numero.get(), self.txt_importe.get())
        except ErrorBancario as e:
            messagebox.showwarning("Operación rechazada", str(e))
            return

        messagebox.showinfo(nombre, f"{nombre} realizado correctamente")
        self.txt_importe.delete(0, tk.END)
        self.consultar()

    # =====================================================
    # HISTORIAL
    # =====================================================
    def llenar_historial(self, movimientos):

        for fila in self.tabla.get_children():
            self.tabla.delete(fila)

        for fecha, tipo, importe, saldo in movimientos:
            self.tabla.insert("", tk.END, values=(
                fecha_visible(fecha),
                "Depósito" if tipo == "DEPOSITO" else "Retiro",
                dinero(importe),
                dinero(saldo)
            ))

    # =====================================================
    # LIMPIAR
    # =====================================================
    def limpiar(self):

        self.txt_titular.delete(0, tk.END)
        self.txt_numero.delete(0, tk.END)
        self.txt_importe.delete(0, tk.END)
        self.lbl_saldo.config(text="—")
        self.llenar_historial([])

    # =====================================================
    # SALIR
    # =====================================================
    def salir(self):

        respuesta = messagebox.askyesno("Salir", "¿Desea salir del programa?")

        if respuesta:
            self.bd.cerrar()
            self.ventana.destroy()


# =========================================================
# INICIALIZAR LA BASE DE DATOS (--inicializar)
# =========================================================
def inicializar(con_demo=False):

    bd = BaseDatos()
    print(f"Base de datos lista en {ARCHIVO_BD}")

    # Datos ficticios de demostración
    if con_demo:
        banco = Banco(bd)
        n1, _ = banco.abrir_cuenta("Ana Lopez Garcia")
        banco.depositar(n1, "1000.00")
        banco.retirar(n1, "350.00")
        n2, _ = banco.abrir_cuenta("Luis Perez Torres")
        banco.depositar(n2, "2500.50")
        print(f"Datos ficticios creados: cuentas {n1} y {n2}")

    bd.cerrar()


# =========================================================
# PRUEBAS MÍNIMAS DEL EXAMEN (--pruebas)
# =========================================================
def ejecutar_pruebas():

    carpeta = tempfile.mkdtemp()
    archivo = os.path.join(carpeta, "pruebas.db")
    filas = []

    def registrar(paso, accion, esperado, obtenido):
        filas.append((paso, accion, esperado, obtenido,
                      "Sí" if esperado == obtenido else "NO"))

    def intentar(funcion, *args):
        try:
            funcion(*args)
            return "aceptada"
        except ErrorBancario as e:
            return f"rechazada: {e}"
        except sqlite3.Error as e:
            return f"rechazada (error de BD): {e}"

    def estado(banco, numero):
        saldo = dinero(banco.obtener_cuenta(numero)[2])
        return f"{saldo} / {len(banco.historial(numero))} movimientos"

    bd = BaseDatos(archivo)
    banco = Banco(bd)

    # 1. Abrir cuenta: inicia en $0.00
    numero, _ = banco.abrir_cuenta("Maria Hernandez Ruiz")
    registrar(1, "Abrir cuenta de 'Maria Hernandez Ruiz'",
              "Cuenta 0001, $0.00 / 0 movimientos",
              f"Cuenta {numero}, {estado(banco, numero)}")

    # 2. Depositar $1,000.00
    banco.depositar(numero, "$1,000.00")
    registrar(2, "Depositar $1,000.00", "$1,000.00 / 1 movimientos",
              estado(banco, numero))

    # 3. Retirar $350.00: queda $650.00
    banco.retirar(numero, "350.00")
    registrar(3, "Retirar $350.00 (queda $650.00)", "$650.00 / 2 movimientos",
              estado(banco, numero))

    # 4. Retiro mayor al saldo: se rechaza y no cambia nada
    registrar(4, "Retirar $700.00 (saldo insuficiente)",
              "rechazada: Saldo insuficiente. Saldo disponible: $650.00",
              intentar(banco.retirar, numero, "700.00"))
    registrar("4b", "Saldo e historial se conservan",
              "$650.00 / 2 movimientos", estado(banco, numero))

    # 5. Importe inválido: se rechaza y no cambia nada
    registrar(5, "Depositar importe inválido 'abc'",
              "rechazada: Importe inválido. Use un número positivo con hasta dos decimales.",
              intentar(banco.depositar, numero, "abc"))
    registrar("5b", "Saldo e historial se conservan",
              "$650.00 / 2 movimientos", estado(banco, numero))

    # 6. Reinicio real: un proceso nuevo abre el mismo archivo
    bd.cerrar()
    proceso = subprocess.run(
        [sys.executable, os.path.abspath(__file__), "--consultar", archivo, numero],
        capture_output=True, text=True
    )
    registrar(6, "Reiniciar (proceso nuevo) y consultar cuenta 0001",
              "$650.00 / 2 movimientos",
              proceso.stdout.strip() or proceso.stderr.strip())

    # 7. Retirar exactamente el saldo: queda en $0.00
    bd = BaseDatos(archivo)
    banco = Banco(bd)
    banco.retirar(numero, "650.00")
    registrar(7, "Retirar exactamente $650.00", "$0.00 / 3 movimientos",
              estado(banco, numero))

    # Pruebas adicionales
    invalidos = ["-5", "0", "10.999", ""]
    rechazados = 0
    for texto in invalidos:
        if intentar(banco.depositar, numero, texto).startswith("rechazada"):
            rechazados += 1
    registrar(8, "Depositar importes inválidos: -5, 0, 10.999 y vacío",
              "4 rechazados, $0.00 / 3 movimientos",
              f"{rechazados} rechazados, {estado(banco, numero)}")

    registrar(9, "Depositar en cuenta inexistente 9999",
              "rechazada: La cuenta indicada no existe.",
              intentar(banco.depositar, "9999", "10"))

    registrar(10, "Abrir cuenta con nombre incompleto 'Ana'",
              "rechazada: Escriba el nombre completo del titular (nombre y apellido).",
              intentar(banco.abrir_cuenta, "Ana"))

    # Fallo de la base de datos al guardar el movimiento: rollback
    bd.conexion.execute(
        "CREATE TRIGGER falla BEFORE INSERT ON movimientos "
        "BEGIN SELECT RAISE(ABORT, 'fallo simulado'); END"
    )
    resultado = intentar(banco.depositar, numero, "100")
    bd.conexion.execute("DROP TRIGGER falla")
    registrar(11, "Fallo de BD al guardar el movimiento (rollback)",
              "rechazada (error de BD): fallo simulado; $0.00 / 3 movimientos",
              f"{resultado}; {estado(banco, numero)}")

    bd.cerrar()
    shutil.rmtree(carpeta, ignore_errors=True)

    # Mostrar resultados
    for paso, accion, esperado, obtenido, ok in filas:
        print(f"[{'OK' if ok == 'Sí' else 'FALLA'}] Paso {paso}: {accion}")
        print(f"      Esperado: {esperado}")
        print(f"      Obtenido: {obtenido}")

    todo_ok = all(fila[4] == "Sí" for fila in filas)
    print("\nRESULTADO:", "TODAS LAS PRUEBAS COINCIDEN" if todo_ok else "HAY FALLAS")

    return 0 if todo_ok else 1


# PROGRAMA PRINCIPAL
if __name__ == "__main__":

    if "--pruebas" in sys.argv:
        sys.exit(ejecutar_pruebas())

    elif "--inicializar" in sys.argv:
        inicializar("--demo" in sys.argv)

    elif "--consultar" in sys.argv:
        # Uso interno de las pruebas (reinicio real)
        i = sys.argv.index("--consultar")
        banco = Banco(BaseDatos(sys.argv[i + 1]))
        numero = sys.argv[i + 2]
        saldo = dinero(banco.obtener_cuenta(numero)[2])
        print(f"{saldo} / {len(banco.historial(numero))} movimientos")

    else:
        base_datos = BaseDatos()

        ventana = tk.Tk()

        aplicacion = BancoApp(ventana, Banco(base_datos), base_datos)

        ventana.mainloop()