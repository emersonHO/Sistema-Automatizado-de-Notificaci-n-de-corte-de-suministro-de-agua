"""Catálogo persistente de sectores y áreas vistos en interrupciones."""

from __future__ import annotations

import re

from psycopg.rows import dict_row

from src.texto import extraer_sectores, normalizar_texto, partir_areas
from src.zonas_lima import canonizar_distrito

_SEP = re.compile(r"[;\n\r|]+")
_NUM = re.compile(r"\b(\d{1,4})\b")
_SOLO_NUMEROS = re.compile(r"^[\d\s,;./-]+$")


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


def _sectores_de_texto(*valores: object) -> list[str]:
    vistos: list[str] = []
    ya = set()
    for valor in valores:
        if valor is None or valor == "":
            continue
        for num in extraer_sectores(valor):
            if num not in ya:
                ya.add(num)
                vistos.append(num)
        crudo = str(valor).strip()
        texto = normalizar_texto(valor)
        if _SOLO_NUMEROS.match(crudo) or "SECTOR" in texto:
            for num in _NUM.findall(texto or crudo):
                if num not in ya:
                    ya.add(num)
                    vistos.append(num)
    return vistos


def items_de_interrupcion(fila: dict) -> list[tuple[str, str, str, str]]:
    """(distrito_normalizado, tipo, clave, etiqueta)."""
    canon = fila.get("municipalidad_normalizada") or canonizar_distrito(fila.get("municipalidad"))[0]
    if canon:
        canon = normalizar_texto(canon) or canon
    else:
        return []
    items = []
    for num in _sectores_de_texto(
        fila.get("infor_web"),
        fila.get("sectores_detectados"),
        fila.get("areas_afectadas"),
    ):
        items.append((canon, "SECTOR", num, num))
    for etq in _etiquetas_area(fila.get("areas_afectadas")):
        clave_l = partir_areas(etq)
        clave = clave_l[0] if clave_l else etq.upper()
        items.append((canon, "AREA", clave, etq))
    return items


def _upsert_items(conexion, items: list[tuple[str, str, str, str]]) -> int:
    if not items:
        return 0
    vistos = set()
    unicos = []
    for item in items:
        if item in vistos:
            continue
        vistos.add(item)
        unicos.append(item)
    with conexion.cursor() as cursor:
        cursor.executemany(
            """
            INSERT INTO catalogo_territorio (distrito_normalizado, tipo, clave, etiqueta, visto_en)
            VALUES (%s, %s, %s, %s, NOW())
            ON CONFLICT (distrito_normalizado, tipo, clave)
            DO UPDATE SET visto_en = NOW(),
                          etiqueta = CASE
                            WHEN length(EXCLUDED.etiqueta) > length(catalogo_territorio.etiqueta)
                            THEN EXCLUDED.etiqueta
                            ELSE catalogo_territorio.etiqueta
                          END
            """,
            unicos,
        )
    return len(unicos)


def incorporar_interrupcion(conexion, registro: dict) -> int:
    """Añade sectores/áreas de un corte nuevo o actualizado. No borra los anteriores."""
    return _upsert_items(conexion, items_de_interrupcion(registro))


def reconstruir_catalogo(conexion) -> int:
    """Recopilación única desde todas las interrupciones almacenadas."""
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
    items = []
    for fila in filas:
        items.extend(items_de_interrupcion(fila))
    return _upsert_items(conexion, items)


def asegurar_catalogo(conexion) -> int:
    """Recopila desde interrupciones si el catálogo está vacío."""
    with conexion.cursor() as cursor:
        cursor.execute("SELECT COUNT(*) FROM interrupciones WHERE ambito_lima IS TRUE")
        n_int = cursor.fetchone()[0]
        cursor.execute("SELECT COUNT(*) FROM catalogo_territorio")
        n_cat = cursor.fetchone()[0]
    if not n_int:
        return int(n_cat or 0)
    if n_cat:
        return int(n_cat)
    return reconstruir_catalogo(conexion)


def catalogo_territorial(conexion) -> dict[str, dict]:
    reconstruir_catalogo(conexion)
    por: dict[str, dict] = {}
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT distrito_normalizado, tipo, etiqueta
            FROM catalogo_territorio
            ORDER BY tipo, etiqueta
            """
        )
        filas = list(cursor.fetchall())
    if filas:
        for fila in filas:
            clave = normalizar_texto(fila["distrito_normalizado"]) or fila["distrito_normalizado"]
            bloque = por.setdefault(clave, {"distrito": clave, "sectores": [], "areas": []})
            if fila["tipo"] == "SECTOR":
                if fila["etiqueta"] not in bloque["sectores"]:
                    bloque["sectores"].append(fila["etiqueta"])
            else:
                if fila["etiqueta"] not in bloque["areas"]:
                    bloque["areas"].append(fila["etiqueta"])
        for bloque in por.values():
            bloque["sectores"] = sorted(
                bloque["sectores"], key=lambda n: int(n) if str(n).isdigit() else 0
            )
            bloque["areas"] = sorted(bloque["areas"], key=lambda x: x.lower())
        return por
    return {}


def catalogo_por_zona_id(conexion) -> dict[str, dict]:
    from src.suscripciones import listar_zonas_lima

    territorial = catalogo_territorial(conexion)
    salida = {}
    for zona in listar_zonas_lima(conexion):
        if zona["tipo"] != "DISTRITO":
            continue
        clave = normalizar_texto(zona["nombre_normalizado"]) or zona["nombre_normalizado"]
        dato = territorial.get(clave) or territorial.get(zona["nombre_normalizado"]) or {
            "distrito": clave,
            "sectores": [],
            "areas": [],
        }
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


def _delta_hora(objetivo: str, ahora) -> float | None:
    partes = (objetivo or "").split(":")
    if len(partes) != 2 or not partes[0].isdigit() or not partes[1].isdigit():
        return None
    candidato = ahora.replace(
        hour=int(partes[0]), minute=int(partes[1]), second=0, microsecond=0
    )
    return abs((ahora - candidato).total_seconds())


def hora_en_ventana(objetivo: str, ahora, minutos: int = 18) -> bool:
    """True si `ahora` cae cerca de la hora pedida.

    18 minutos cubre el cron de ~15 min con algo de deriva, sin solapar
    horarios separados por media hora.
    """
    delta = _delta_hora(objetivo, ahora)
    if delta is None:
        return False
    return delta <= minutos * 60


def hora_mas_cercana(horas: list[str], ahora, minutos: int = 18) -> str | None:
    """Entre las horas que caen en la ventana, elige la más cercana a `ahora`."""
    candidatas = []
    for marca in horas:
        delta = _delta_hora(marca, ahora)
        if delta is not None and delta <= minutos * 60:
            candidatas.append((delta, marca))
    if not candidatas:
        return None
    candidatas.sort()
    return candidatas[0][1]
