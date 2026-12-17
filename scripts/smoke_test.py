#!/usr/bin/env python3
"""Prueba de extremo a extremo de la API /api/v1/ (contrato de PLAN_TRABAJO.md, sección 3).

    python3 scripts/smoke_test.py http://<IP_PC2>:8001

Crea datos de prueba y los elimina al terminar, aunque algo falle.
"""
import json
import sys
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone


class Prueba:
    def __init__(self, base):
        self.base = base.rstrip("/") + "/api/v1"
        self.fallos = 0

    def pedir(self, metodo, ruta, cuerpo=None):
        datos = json.dumps(cuerpo).encode() if cuerpo is not None else None
        peticion = urllib.request.Request(
            self.base + ruta, data=datos, method=metodo,
            headers={"Content-Type": "application/json", "X-Request-ID": "smoke-test"})
        try:
            with urllib.request.urlopen(peticion, timeout=10) as respuesta:
                estado, texto = respuesta.status, respuesta.read()
        except urllib.error.HTTPError as error:
            estado, texto = error.code, error.read()
        except OSError as error:
            sys.exit(f"No se pudo conectar con {self.base}: {error}")
        try:
            return estado, json.loads(texto) if texto else None
        except ValueError:
            return estado, None

    def esperar(self, nombre, esperado, metodo, ruta, cuerpo=None):
        estado, datos = self.pedir(metodo, ruta, cuerpo)
        correcto = estado == esperado
        self.fallos += not correcto
        print(f"[{'OK' if correcto else 'FALLA'}] {nombre}: HTTP {estado} (esperado {esperado})")
        return datos if correcto and isinstance(datos, dict) else {}


def main():
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    p = Prueba(sys.argv[1])
    marca = str(int(time.time()))
    ahora = datetime.now(timezone.utc)
    creados = []

    def evento(deporte_id, fecha):
        return {"nombre": f"Evento {marca}", "deporte_id": deporte_id,
                "fecha": fecha.isoformat(), "lugar": "Loja", "descripcion": None}

    p.esperar("API y base de datos activas", 200, "GET", "/health/")
    try:
        deporte = p.esperar("Crear deporte", 201, "POST", "/deportes/",
                            {"nombre": f"Deporte {marca}", "descripcion": None}).get("id")
        if deporte:
            creados.append(f"/deportes/{deporte}/")
        persona = p.esperar("Crear participante", 201, "POST", "/participantes/",
                            {"nombre": "Ana", "apellido": "Prueba",
                             "email": f"prueba{marca}@example.com", "telefono": None}).get("id")
        if persona:
            creados.append(f"/participantes/{persona}/")
        if not (deporte and persona):
            print("Sin deporte o participante no se puede seguir.")
            return 1

        p.esperar("Rechazar deporte duplicado", 400, "POST", "/deportes/",
                  {"nombre": f"Deporte {marca}", "descripcion": None})
        pasado = p.pedir("POST", "/eventos/", evento(deporte, ahora - timedelta(days=1)))
        if pasado[0] == 201 and pasado[1]:
            creados.append(f"/eventos/{pasado[1].get('id')}/")
        p.fallos += pasado[0] != 400
        print(f"[{'OK' if pasado[0] == 400 else 'FALLA'}] Rechazar evento en el pasado: "
              f"HTTP {pasado[0]} (esperado 400)")

        ev = p.esperar("Crear evento futuro", 201, "POST", "/eventos/",
                       evento(deporte, ahora + timedelta(days=7))).get("id")
        if not ev:
            print("Sin evento no se puede seguir.")
            return 1
        creados.append(f"/eventos/{ev}/")

        inscripcion = {"participante_id": persona, "numero_inscripcion": None}
        p.esperar("Inscribir participante", 201, "POST", f"/eventos/{ev}/inscripciones/", inscripcion)
        p.esperar("Rechazar inscripción duplicada", 409, "POST",
                  f"/eventos/{ev}/inscripciones/", inscripcion)
        p.esperar("No eliminar deporte con eventos", 409, "DELETE", f"/deportes/{deporte}/")
        p.esperar("El evento sigue existiendo", 200, "GET", f"/eventos/{ev}/")
        p.esperar("Desinscribir participante", 204, "DELETE",
                  f"/eventos/{ev}/inscripciones/{persona}/")
    finally:
        # En orden inverso: primero los eventos, después el deporte.
        for ruta in reversed(creados):
            estado, _ = p.pedir("DELETE", ruta)
            if estado not in (204, 404):
                print(f"[AVISO] No se pudo limpiar {ruta}: HTTP {estado}")

    print("Todo correcto." if not p.fallos else f"{p.fallos} comprobaciones fallaron.")
    return 1 if p.fallos else 0


if __name__ == "__main__":
    sys.exit(main())
