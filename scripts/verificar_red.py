#!/usr/bin/env python3
"""Comprueba que solo PC 2 (negocio) puede usar la base de datos de PC 3.

En las 3 computadoras (no necesita Docker ni contraseña):
    python3 scripts/verificar_red.py lan --rol pc1 --host <IP_PC3>
    python3 scripts/verificar_red.py lan --rol pc2 --host <IP_PC3>

En una sola PC, con docker-compose.local.yml levantado:
    python3 scripts/verificar_red.py local

Termina con código 0 si el resultado es el esperado y 1 si no lo es.
"""
import argparse
import socket
import struct
import subprocess
import sys

IMAGEN = "postgres:15-alpine"
PROYECTO = "ncapas-local"


def _leer(sock, cantidad):
    datos = b""
    while len(datos) < cantidad:
        parte = sock.recv(cantidad - len(datos))
        if not parte:
            raise ConnectionError("el servidor cerró la conexión")
        datos += parte
    return datos


def consultar_acceso(host, puerto, base, usuario, espera=5):
    """Inicia el protocolo de PostgreSQL y devuelve (estado, detalle).

    Estados: "permitido" (la IP pasa pg_hba y se pide contraseña),
    "rechazado" (pg_hba la rechaza), "sin_conexion" (no hay TCP) u "otro".
    """
    try:
        with socket.create_connection((host, puerto), timeout=espera) as sock:
            sock.settimeout(espera)
            campos = b""
            for clave, valor in (("user", usuario), ("database", base)):
                campos += clave.encode() + b"\0" + valor.encode() + b"\0"
            cuerpo = struct.pack("!i", 196608) + campos + b"\0"
            sock.sendall(struct.pack("!i", len(cuerpo) + 4) + cuerpo)

            tipo = _leer(sock, 1)
            largo = struct.unpack("!i", _leer(sock, 4))[0]
            contenido = _leer(sock, largo - 4)
    except OSError as error:
        return "sin_conexion", str(error)

    if tipo == b"R":
        return "permitido", "PostgreSQL acepta esta IP y pide contraseña"
    if tipo == b"E":
        partes = {p[:1]: p[1:].decode("utf-8", "replace") for p in contenido.split(b"\0") if p}
        mensaje = partes.get(b"M", "error sin mensaje")
        # 28000: la conexión no cumple ninguna regla de pg_hba.conf
        return ("rechazado" if partes.get(b"C") == "28000" else "otro"), mensaje
    return "otro", "respuesta inesperada"


def informar(nombre, correcto, detalle):
    print(f"[{'OK' if correcto else 'FALLA'}] {nombre}\n       {detalle}")
    return correcto


def verificar_lan(args):
    estado, detalle = consultar_acceso(args.host, args.puerto, args.base, args.usuario)
    if args.rol == "pc2":
        return informar("PC 2 -> PC 3 debe estar permitido", estado == "permitido", detalle)

    correcto = estado in ("rechazado", "sin_conexion")
    resultado = informar("PC 1 -> PC 3 debe estar bloqueado", correcto, detalle)
    if estado == "sin_conexion":
        print("       Ojo: esto también ocurre si PC 3 está apagada. "
              "Confirma que PC 2 sí se conecta en este momento.")
    return resultado


def _docker(*args):
    return subprocess.run(["docker", *args], capture_output=True, text=True)


def _psql_desde(red, ip):
    return _docker(
        "run", "--rm", "--network", f"{PROYECTO}_{red}",
        "-e", "PGPASSWORD=eventos_local", "-e", "PGCONNECT_TIMEOUT=5",
        "--entrypoint", "psql", IMAGEN,
        "-h", ip, "-U", "eventos_user", "-d", "eventos_db", "-tAc", "SELECT 1",
    )


def verificar_local(_args):
    contenedor = _docker(
        "compose", "-f", "docker-compose.local.yml", "ps", "-q", "db").stdout.strip()
    if not contenedor:
        print("La base no está levantada. Ejecuta antes, desde la raíz del repo:\n"
              "  docker compose -f docker-compose.local.yml up -d")
        return False
    ip = _docker("inspect", "-f",
                 "{{range .NetworkSettings.Networks}}{{.IPAddress}}{{end}}",
                 contenedor).stdout.strip()

    datos = _psql_desde("red_datos", ip)
    correcto = informar("red_datos (PC 2) -> base: permitido",
                        datos.returncode == 0 and datos.stdout.strip() == "1",
                        datos.stderr.strip() or "SELECT 1 respondió")
    if not correcto:
        print("Sin esta conexión, un bloqueo en las otras redes no demuestra nada.")
        return False

    for red, nombre in (("red_web", "Nginx"), ("red_app", "web-ui")):
        existe = _docker("network", "inspect", f"{PROYECTO}_{red}").returncode == 0
        if not existe:
            _docker("network", "create", f"{PROYECTO}_{red}_prueba")
        red_usada = red if existe else f"{red}_prueba"
        prueba = _psql_desde(red_usada, ip)
        # psql devuelve 2 cuando no logra conectarse; otro código es un fallo de la prueba.
        correcto &= informar(f"{red} ({nombre}, PC 1) -> base: bloqueado",
                             prueba.returncode == 2,
                             (prueba.stderr.strip() or "se conectó").splitlines()[0])
        if not existe:
            _docker("network", "rm", f"{PROYECTO}_{red_usada}")
    return correcto


def main():
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    modos = parser.add_subparsers(dest="modo", required=True)
    lan = modos.add_parser("lan", help="probar entre las 3 computadoras")
    lan.add_argument("--rol", choices=("pc1", "pc2"), required=True)
    lan.add_argument("--host", required=True, help="IP de PC 3")
    lan.add_argument("--puerto", type=int, default=5432)
    lan.add_argument("--base", default="eventos_db")
    lan.add_argument("--usuario", default="eventos_user")
    lan.set_defaults(funcion=verificar_lan)
    local = modos.add_parser("local", help="probar la simulación en una sola PC")
    local.set_defaults(funcion=verificar_local)
    args = parser.parse_args()
    sys.exit(0 if args.funcion(args) else 1)


if __name__ == "__main__":
    main()
