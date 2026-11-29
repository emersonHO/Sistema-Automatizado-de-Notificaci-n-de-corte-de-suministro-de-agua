"""Sectores y áreas observados en el lote almacenado (datos de la API)."""

from __future__ import annotations

import re

from psycopg.rows import dict_row

from src.texto import extraer_sectores, partir_areas
from src.zonas_lima import canonizar_distrito

_SEP = re.compile(r"[;\n\r|]+")


def _etiquetas_area(texto: object) -> list[str]:
    if texto is None:
        return []
    vistos = set()
    salida = []
    for parte in _SEP.split(str(texto)):
        crudo = " ".join(parte.split()).strip(" -·,")
        if len(crudo) < 3:
            continue
        clave = partir_areas(crudo)
        marca = clave[0] if clave else crudo.upper()
        if marca in vistos:
            continue
        vistos.add(marca)
        salida.append(crudo[:120])
    return salida


def catalogo_territorial(conexion) -> dict[str, dict]:
    """Agrupa por distrito canónico lo publicado en interrupciones almacenadas."""
    por: dict[str, dict] = {}
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT municipalidad, municipalidad_normalizada, infor_web,
                   areas_afectadas, sectores_detectados
            FROM interrupciones
            WHERE ambito_lima IS TRUE
            """
        )
        filas = list(cursor.fetchall())
    for fila in filas:
        canon = fila.get("municipalidad_normalizada") or canonizar_distrito(fila.get("municipalidad"))[0]
        if not canon:
            continue
        bloque = por.setdefault(
            canon,
            {"distrito": canon, "sectores": [], "areas": [], "_s": set(), "_a": set()},
        )
        for num in extraer_sectores(fila.get("infor_web")) + extraer_sectores(
            fila.get("sectores_detectados")
        ):
            if num not in bloque["_s"]:
                bloque["_s"].add(num)
                bloque["sectores"].append(num)
        for etq in _etiquetas_area(fila.get("areas_afectadas")):
            clave = partir_areas(etq)
            marca = clave[0] if clave else etq.upper()
            if marca not in bloque["_a"]:
                bloque["_a"].add(marca)
                bloque["areas"].append(etq)
    resultado = {}
    for clave, bloque in por.items():
        sectores = sorted(bloque["sectores"], key=lambda n: int(n) if str(n).isdigit() else 0)
        areas = sorted(bloque["areas"], key=lambda x: x.lower())
        resultado[clave] = {
            "distrito": clave,
            "sectores": sectores,
            "areas": areas,
        }
    return resultado


def catalogo_por_zona_id(conexion) -> dict[str, dict]:
    from src.suscripciones import listar_zonas_lima

    territorial = catalogo_territorial(conexion)
    salida = {}
    for zona in listar_zonas_lima(conexion):
        if zona["tipo"] != "DISTRITO":
            continue
        clave = zona["nombre_normalizado"]
        dato = territorial.get(clave) or {"distrito": clave, "sectores": [], "areas": []}
        salida[str(zona["id"])] = {
            "id": zona["id"],
            "nombre": zona["nombre"],
            "sectores": dato["sectores"],
            "areas": dato["areas"],
        }
    return salida


def parsear_horas_informe(valor: object, *, maximo: int = 4) -> list[str]:
    texto = "" if valor is None else str(valor)
    horas = []
    vistos = set()
    for crudo in texto.replace(";", ",").split(","):
        pieza = crudo.strip()
        if not pieza:
            continue
        if len(pieza) == 5 and pieza[2] == ":" and pieza[:2].isdigit() and pieza[3:].isdigit():
            hh, mm = int(pieza[:2]), int(pieza[3:])
            if 0 <= hh <= 23 and 0 <= mm <= 59:
                marca = f"{hh:02d}:{mm:02d}"
                if marca not in vistos:
                    vistos.add(marca)
                    horas.append(marca)
        if len(horas) >= maximo:
            break
    return horas


def hora_en_ventana(objetivo: str, ahora, minutos: int = 12) -> bool:
    partes = (objetivo or "").split(":")
    if len(partes) != 2 or not partes[0].isdigit() or not partes[1].isdigit():
        return False
    candidato = ahora.replace(
        hour=int(partes[0]), minute=int(partes[1]), second=0, microsecond=0
    )
    return abs((ahora - candidato).total_seconds()) <= minutos * 60
