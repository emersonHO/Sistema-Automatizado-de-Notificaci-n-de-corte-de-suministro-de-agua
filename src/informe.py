"""Armado del informe al ciudadano. No inventa cortes ni horarios."""

from __future__ import annotations

from datetime import date, datetime
from zoneinfo import ZoneInfo

from psycopg.rows import dict_row

from src.config import ZONA_SISTEMA
from src.correspondencia import coincidencia_notificable, evaluar_par
from src.suscripciones import suscripciones_activas
from src.texto import normalizar_texto


def _texto(valor) -> str:
    if valor is None:
        return ""
    if isinstance(valor, datetime):
        return valor.strftime("%d/%m/%Y %H:%M")
    texto = str(valor).strip()
    return "" if texto.lower() in {"none", "null", "nan"} else texto


def _fecha_local(valor) -> date | None:
    if not isinstance(valor, datetime):
        return None
    zona = ZoneInfo(ZONA_SISTEMA)
    if valor.tzinfo is None:
        return valor.date()
    return valor.astimezone(zona).date()


def _linea_corta(fila: dict) -> dict:
    return {
        "id": fila.get("id"),
        "distrito": _texto(fila.get("municipalidad")) or "—",
        "sector": _texto(fila.get("infor_web") or fila.get("sectores_detectados")) or "—",
        "areas": _texto(fila.get("areas_afectadas")) or "—",
        "tipo": _texto(fila.get("tipo_incid")) or "—",
        "inicio": _texto(fila.get("fec_deteccion")) or "no informado",
        "fin": _texto(fila.get("fec_estimada")) or "no informado",
        "causa": _texto(fila.get("causa")),
        "codigo": _texto(fila.get("cod_incidencia") or fila.get("id")),
        "zona": _texto(fila.get("zona")),
        "nivel": (fila.get("coincidencia") or {}).get("nivel") or "",
        "alcance": (fila.get("coincidencia") or {}).get("estado") or "",
    }


def _distritos_de(zonas: list[dict]) -> list[str]:
    vistos: list[str] = []
    for zona in zonas:
        tipo = (zona.get("tipo") or "").upper()
        if tipo == "DISTRITO":
            clave = normalizar_texto(zona.get("nombre_normalizado") or zona.get("nombre"))
        else:
            clave = normalizar_texto(zona.get("distrito_padre") or "")
        if clave and clave not in vistos:
            vistos.append(clave)
    return vistos


def _ejemplo(coincidentes: list[dict], todas: list, distritos: list[str]) -> dict | None:
    for nivel in ("AREA", "SECTOR"):
        for fila in coincidentes:
            if (fila.get("coincidencia") or {}).get("nivel") == nivel:
                return fila
    if coincidentes:
        return coincidentes[0]
    for fila in todas:
        mun = normalizar_texto(fila.get("municipalidad_normalizada") or fila.get("municipalidad"))
        if mun in distritos:
            return dict(fila)
    return None


def _otras_del_distrito(todas: list, ids_ok: set, distritos: list[str]) -> list[dict]:
    candidatas = []
    for fila in todas:
        if fila.get("id") in ids_ok:
            continue
        mun = normalizar_texto(fila.get("municipalidad_normalizada") or fila.get("municipalidad"))
        if mun not in distritos:
            continue
        candidatas.append(fila)
    fechas = [f for f in (_fecha_local(c.get("fec_deteccion")) for c in candidatas) if f]
    if not fechas:
        return []
    ultimo = max(fechas)
    return [c for c in candidatas if _fecha_local(c.get("fec_deteccion")) == ultimo][:12]


def armar_informe(usuario_id: int, conexion, *, limite: int = 40) -> dict:
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id, correo, aviso_inmediato, ventana_inicio, ventana_fin,
                   resumen_frecuencia, informe_sin_cortes, alerta_programada,
                   alerta_imprevista, silenciar_finde, formato_correo,
                   max_avisos_dia, horas_informe
            FROM usuarios WHERE id = %s
            """,
            (usuario_id,),
        )
        usuario = cursor.fetchone() or {}
        cursor.execute(
            """
            SELECT id, municipalidad, municipalidad_normalizada, areas_afectadas, infor_web,
                   tipo_incid, estado, causa, fec_deteccion, fec_estimada,
                   cod_incidencia, datos, sectores_detectados
            FROM interrupciones
            WHERE ambito_lima IS TRUE
            ORDER BY COALESCE(actualizado_en_fuente, fec_deteccion) DESC NULLS LAST
            LIMIT 800
            """
        )
        todas = list(cursor.fetchall())

    zonas = [s for s in suscripciones_activas(conexion) if s["usuario_id"] == usuario_id]
    coincidentes: list[dict] = []
    for fila in todas:
        registro = dict(fila.get("datos") or {})
        registro.update({k: fila[k] for k in fila if k != "datos"})
        for sus in zonas:
            zona = {
                "id": sus["zona_id"],
                "tipo": sus["tipo"],
                "nombre": sus["nombre"],
                "nombre_normalizado": sus["nombre_normalizado"],
                "distrito_padre": sus["distrito_padre"],
                "ambito_lima": sus["ambito_lima"],
            }
            resultado = evaluar_par(registro, zona)
            if coincidencia_notificable(resultado):
                coincidentes.append(
                    {**registro, "coincidencia": resultado, "zona": sus["nombre"]}
                )
                break
        if len(coincidentes) >= limite:
            break

    ids_ok = {c.get("id") for c in coincidentes}
    distritos = _distritos_de(zonas)
    ejemplo = _ejemplo(coincidentes, todas, distritos)
    otras = _otras_del_distrito(todas, ids_ok, distritos) if not coincidentes else []

    horas = usuario.get("horas_informe") or "07:00"
    return {
        "usuario": usuario,
        "zonas": zonas,
        "filas": coincidentes,
        "total": len(coincidentes),
        "sin_cortes": len(coincidentes) == 0,
        "config": {
            "frecuencia": usuario.get("resumen_frecuencia") or "ninguno",
            "horas": horas,
            "formato": usuario.get("formato_correo") or "completo",
            "inmediato": bool(usuario.get("aviso_inmediato", True)),
            "programada": bool(usuario.get("alerta_programada", True)),
            "imprevista": bool(usuario.get("alerta_imprevista", True)),
            "finde": bool(usuario.get("silenciar_finde")),
            "tope": usuario.get("max_avisos_dia") or 8,
            "nombres": [z["nombre"] for z in zonas],
            "sectores": [z["nombre"] for z in zonas if z.get("tipo") == "SECTOR"],
            "areas": [z["nombre"] for z in zonas if z.get("tipo") == "AREA"],
            "distritos": [z["nombre"] for z in zonas if z.get("tipo") == "DISTRITO"],
        },
        "ejemplo": _linea_corta(ejemplo) if ejemplo else None,
        "otras_distrito": [_linea_corta(f) for f in otras],
        "coincidencias": [_linea_corta(f) for f in coincidentes],
        "dia_otras": str(_fecha_local(otras[0].get("fec_deteccion"))) if otras else "",
    }
