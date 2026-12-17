"""Fitness function AST para verificar arquitectura de capas cerradas en PC 2."""

import ast
import sys
from pathlib import Path
from typing import List, Tuple

EVENTOS_DIR = Path(__file__).resolve().parent


def _extraer_imports(ruta_archivo: Path) -> List[Tuple[int, str]]:
    """Extrae módulos importados como (linea, modulo_completo)."""
    tree = ast.parse(ruta_archivo.read_text(encoding='utf-8'), filename=str(ruta_archivo))
    imports: List[Tuple[int, str]] = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for alias in node.names:
                imports.append((node.lineno, alias.name))
        elif isinstance(node, ast.ImportFrom):
            modulo = node.module or ''
            prefijo = '.' * node.level
            base = f'{prefijo}{modulo}' if modulo else prefijo
            imports.append((node.lineno, base))
            for alias in node.names:
                imports.append((node.lineno, f'{base}.{alias.name}' if modulo else f'{base}{alias.name}'))
    return imports


def _verificar_archivo_sin_imports(nombre_archivo: str, prohibidos: Tuple[str, ...]) -> List[str]:
    ruta = EVENTOS_DIR / nombre_archivo
    if not ruta.exists():
        return []
    violaciones = []
    for linea, modulo in _extraer_imports(ruta):
        for prohibido in prohibidos:
            if modulo == prohibido or modulo.startswith(f'{prohibido}.'):
                violaciones.append(
                    f'{nombre_archivo}:{linea} importa "{modulo}" (prohibido por regla de capas cerradas).'
                )
    return violaciones


def _verificar_forms_sin_orm_directo() -> List[str]:
    ruta = EVENTOS_DIR / 'forms.py'
    if not ruta.exists():
        return []
    tree = ast.parse(ruta.read_text(encoding='utf-8'), filename=str(ruta))
    violaciones = []
    for node in ast.walk(tree):
        if isinstance(node, ast.Attribute) and node.attr == 'objects':
            violaciones.append(
                f'forms.py:{node.lineno} accede directamente a ".objects" en lugar de usar *Service.'
            )
    return violaciones


def verificar_capas_cerradas() -> List[str]:
    """Ejecuta todas las reglas AST de arquitectura en capas cerradas."""
    violaciones: List[str] = []

    prohibidos_presentacion = (
        '.models',
        'eventos.models',
        '.repositories',
        'eventos.repositories',
        'django.db',
    )
    for archivo in ('views.py', 'api_views.py', 'serializers.py'):
        violaciones.extend(_verificar_archivo_sin_imports(archivo, prohibidos_presentacion))

    violaciones.extend(_verificar_forms_sin_orm_directo())

    prohibidos_negocio = (
        '.views',
        'eventos.views',
        '.api_views',
        'eventos.api_views',
        '.forms',
        'eventos.forms',
        '.serializers',
        'eventos.serializers',
        'rest_framework',
        'django.db.connection',
    )
    violaciones.extend(_verificar_archivo_sin_imports('services.py', prohibidos_negocio))

    prohibidos_datos = (
        '.services',
        'eventos.services',
        '.views',
        'eventos.views',
        '.api_views',
        'eventos.api_views',
        '.forms',
        'eventos.forms',
        '.serializers',
        'eventos.serializers',
        'rest_framework',
    )
    violaciones.extend(_verificar_archivo_sin_imports('repositories.py', prohibidos_datos))

    return violaciones


def main() -> int:
    violaciones = verificar_capas_cerradas()
    if violaciones:
        print('FALLO FITNESS FUNCTION (Capas Cerradas):', file=sys.stderr)
        for v in violaciones:
            print(f' - {v}', file=sys.stderr)
        return 1
    print('OK Fitness Function: Arquitectura de capas cerradas verificada sin violaciones.')
    return 0


if __name__ == '__main__':
    raise SystemExit(main())
