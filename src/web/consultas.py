from __future__ import annotations

import time

from psycopg.rows import dict_row

from src.privacidad import enmascarar_correo


def resumen_panel(conexion) -> dict:
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute("SELECT COUNT(*) AS n FROM interrupciones")
        total = cursor.fetchone()["n"]
        cursor.execute(
            """
            SELECT * FROM ejecuciones_proceso
            ORDER BY fecha_inicio DESC
            LIMIT 1
            """
        )
        ultima = cursor.fetchone()
        cursor.execute(
            """
            SELECT estado, COUNT(*) AS n
            FROM notificaciones
            GROUP BY estado
            """
        )
        estados = {fila["estado"]: fila["n"] for fila in cursor.fetchall()}
        cursor.execute(
            """
            SELECT id, cod_incidencia, municipalidad, tipo_incid, estado,
                   fec_deteccion, fec_estimada, ultima_captura, version_relevante
            FROM interrupciones
            ORDER BY ultima_captura DESC
            LIMIT 15
            """
        )
        recientes = list(cursor.fetchall())
        cursor.execute(
            """
            SELECT COUNT(*) FILTER (WHERE tipo_evento = 'NUEVA') AS nuevas,
                   COUNT(*) FILTER (WHERE tipo_evento = 'MODIFICADA') AS modificadas
            FROM historial_interrupciones
            WHERE fecha_registro >= NOW() - INTERVAL '14 days'
            """
        )
        hist = cursor.fetchone()
        cursor.execute(
            """
            SELECT
              COUNT(*) FILTER (WHERE ambito_lima) AS lima,
              COUNT(*) FILTER (WHERE upper(tipo_incid) = 'PROGRAMADA') AS programadas,
              COUNT(*) FILTER (WHERE upper(tipo_incid) = 'IMPREVISTA') AS imprevistas
            FROM interrupciones
            """
        )
        dist = cursor.fetchone()
        cursor.execute(
            """
            SELECT total_recibido, total_reportado, captura_completa, last_sync, fecha_captura
            FROM capturas ORDER BY id DESC LIMIT 1
            """
        )
        ultima_captura = cursor.fetchone()
        cursor.execute("SELECT COUNT(*) AS n FROM usuarios WHERE activo")
        usuarios_n = cursor.fetchone()["n"]
        cursor.execute("SELECT COUNT(*) AS n FROM suscripciones WHERE activa AND confirmada")
        sus_n = cursor.fetchone()["n"]
    return {
        "total_interrupciones": total,
        "lima": dist["lima"] if dist else 0,
        "programadas": dist["programadas"] if dist else 0,
        "imprevistas": dist["imprevistas"] if dist else 0,
        "ultima": ultima,
        "ultima_captura": ultima_captura,
        "estados_notif": estados,
        "recientes": recientes,
        "nuevas_14d": hist["nuevas"] if hist else 0,
        "modificadas_14d": hist["modificadas"] if hist else 0,
        "usuarios_activos": usuarios_n,
        "suscripciones_confirmadas": sus_n,
    }


def listar_interrupciones(
    conexion,
    distrito=None,
    tipo=None,
    q=None,
    sector=None,
    vigencia=None,
    pagina=1,
    limite=50,
):
    filtros = []
    params: list = []
    if distrito:
        filtros.append("municipalidad_normalizada = %s")
        params.append(distrito.strip().upper())
    if tipo:
        filtros.append("upper(tipo_incid) = %s")
        params.append(tipo.strip().upper())
    if sector:
        filtros.append("sectores_detectados ILIKE %s")
        params.append(f"%{sector.strip()}%")
    if q:
        filtros.append(
            "(areas_afectadas ILIKE %s OR infor_web ILIKE %s OR municipalidad ILIKE %s OR causa ILIKE %s)"
        )
        like = f"%{q.strip()}%"
        params.extend([like, like, like, like])
    if vigencia == "futura":
        filtros.append("fec_deteccion > NOW()")
    elif vigencia == "reciente":
        filtros.append("(fec_deteccion >= NOW() - INTERVAL '7 days' OR actualizado_en_fuente >= NOW() - INTERVAL '7 days')")
    where = ("WHERE " + " AND ".join(filtros)) if filtros else ""
    pagina = max(1, int(pagina or 1))
    limite = min(100, max(1, int(limite or 50)))
    offset = (pagina - 1) * limite
    sql = f"""
        SELECT id, cod_incidencia, municipalidad, tipo_incid, estado, causa,
               areas_afectadas, infor_web, fec_deteccion, fec_estimada,
               ambito_lima, version_relevante, ultima_captura, sectores_detectados
        FROM interrupciones
        {where}
        ORDER BY COALESCE(actualizado_en_fuente, fec_deteccion) DESC NULLS LAST, id DESC
        LIMIT %s OFFSET %s
    """
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(f"SELECT COUNT(*) AS n FROM interrupciones {where}", params)
        total = cursor.fetchone()["n"]
        cursor.execute(sql, [*params, limite, offset])
        filas = list(cursor.fetchall())
    return {
        "filas": filas,
        "total": total,
        "pagina": pagina,
        "limite": limite,
        "paginas": max(1, (total + limite - 1) // limite),
    }


def detalle_interrupcion(conexion, interrupcion_id: int):
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute("SELECT * FROM interrupciones WHERE id = %s", (interrupcion_id,))
        fila = cursor.fetchone()
        if not fila:
            return None, []
        cursor.execute(
            """
            SELECT version_origen, version_relevante, tipo_evento, cambio_relevante,
                   campos_modificados, fecha_registro
            FROM historial_interrupciones
            WHERE interrupcion_id = %s
            ORDER BY version_origen
            """,
            (interrupcion_id,),
        )
        historial = list(cursor.fetchall())
    return fila, historial


def listar_ejecuciones(conexion, limite=100):
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT * FROM ejecuciones_proceso
            ORDER BY fecha_inicio DESC
            LIMIT %s
            """,
            (limite,),
        )
        return list(cursor.fetchall())


def estadisticas_notificaciones(conexion) -> dict:
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT estado, COUNT(*) AS n
            FROM notificaciones
            GROUP BY estado
            """
        )
        por_estado = {fila["estado"]: fila["n"] for fila in cursor.fetchall()}
        cursor.execute("SELECT COUNT(*) AS n FROM notificaciones")
        total = cursor.fetchone()["n"]
        cursor.execute("SELECT COUNT(*) AS n FROM intentos_notificacion")
        intentos = cursor.fetchone()["n"]
        cursor.execute(
            """
            SELECT COUNT(*) AS n FROM usuarios
            WHERE correo_confirmado IS TRUE
            """
        )
        destinatarios = cursor.fetchone()["n"]
    return {
        "total": total,
        "por_estado": por_estado,
        "intentos": intentos,
        "destinatarios_confirmados": destinatarios,
    }


def obtener_notificacion(conexion, notificacion_id: int):
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT n.id, n.interrupcion_id, n.tipo_evento, n.nivel_coincidencia,
                   n.estado, n.canal, n.motivo, n.intentos, n.max_intentos,
                   n.ultimo_error, n.creada_en, n.actualizada_en,
                   n.procesada_en, n.finalizada_en, n.proximo_intento,
                   n.version_relevante, n.suscripcion_id, n.asunto,
                   u.correo, z.nombre AS zona, z.tipo AS zona_tipo
            FROM notificaciones n
            JOIN usuarios u ON u.id = n.usuario_id
            LEFT JOIN suscripciones s ON s.id = n.suscripcion_id
            LEFT JOIN zonas z ON z.id = s.zona_id
            WHERE n.id = %s
            """,
            (notificacion_id,),
        )
        fila = cursor.fetchone()
        if not fila:
            return None
        fila = dict(fila)
        fila["destinatario"] = enmascarar_correo(fila.pop("correo"))
        return fila


def listar_destinatarios(conexion, limite=200):
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT u.id AS usuario_id, u.correo, u.correo_confirmado, u.creado_en,
                   s.id AS suscripcion_id, s.activa, s.confirmada,
                   z.tipo AS zona_tipo, z.nombre AS zona
            FROM usuarios u
            LEFT JOIN suscripciones s ON s.usuario_id = u.id
            LEFT JOIN zonas z ON z.id = s.zona_id
            ORDER BY u.id, s.id
            LIMIT %s
            """,
            (limite,),
        )
        filas = []
        for fila in cursor.fetchall():
            fila = dict(fila)
            fila["destinatario"] = enmascarar_correo(fila.pop("correo"))
            filas.append(fila)
        return filas


def listar_notificaciones(conexion, limite=200, estado: str | None = None):
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT n.id, n.interrupcion_id, n.tipo_evento, n.nivel_coincidencia,
                   n.estado, n.canal, n.motivo, n.intentos, n.ultimo_error, n.creada_en,
                   n.version_relevante, n.suscripcion_id, u.correo,
                   z.nombre AS zona, z.tipo AS zona_tipo
            FROM notificaciones n
            JOIN usuarios u ON u.id = n.usuario_id
            LEFT JOIN suscripciones s ON s.id = n.suscripcion_id
            LEFT JOIN zonas z ON z.id = s.zona_id
            WHERE (%s::text IS NULL OR n.estado = %s)
            ORDER BY n.creada_en DESC
            LIMIT %s
            """,
            (estado, estado, limite),
        )
        filas = []
        for fila in cursor.fetchall():
            fila = dict(fila)
            fila["destinatario"] = enmascarar_correo(fila.pop("correo"))
            filas.append(fila)
        return filas


def listar_auditoria(conexion, limite=100):
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT h.id, h.interrupcion_id, h.tipo_evento, h.cambio_relevante,
                   h.version_origen, h.version_relevante, h.fecha_registro,
                   i.municipalidad, i.cod_incidencia
            FROM historial_interrupciones h
            JOIN interrupciones i ON i.id = h.interrupcion_id
            ORDER BY h.fecha_registro DESC
            LIMIT %s
            """,
            (limite,),
        )
        return list(cursor.fetchall())


def sondear_url(url: str, timeout: float = 1.5) -> dict:
    import urllib.error
    import urllib.request

    inicio = time.perf_counter()
    try:
        with urllib.request.urlopen(url, timeout=timeout) as resp:
            codigo = resp.getcode()
        return {
            "ok": 200 <= codigo < 400,
            "codigo": codigo,
            "ms": int((time.perf_counter() - inicio) * 1000),
        }
    except Exception as error:
        return {
            "ok": False,
            "codigo": None,
            "ms": int((time.perf_counter() - inicio) * 1000),
            "error": str(error)[:160],
        }


def reporte_operativo(conexion) -> dict:
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT COALESCE(municipalidad, 'Sin distrito') AS etiqueta, COUNT(*) AS n
            FROM interrupciones
            WHERE ambito_lima IS TRUE
            GROUP BY 1
            ORDER BY n DESC
            LIMIT 12
            """
        )
        por_distrito = list(cursor.fetchall())
        cursor.execute(
            """
            SELECT COALESCE(tipo_incid, 's/d') AS etiqueta, COUNT(*) AS n
            FROM interrupciones
            GROUP BY 1
            ORDER BY n DESC
            """
        )
        por_tipo = list(cursor.fetchall())
        cursor.execute(
            """
            SELECT estado, COUNT(*) AS n
            FROM notificaciones
            GROUP BY estado
            ORDER BY n DESC
            """
        )
        notif_estado = list(cursor.fetchall())
        cursor.execute(
            """
            SELECT (creada_en AT TIME ZONE 'UTC')::date AS dia, COUNT(*) AS n
            FROM notificaciones
            WHERE creada_en >= NOW() - INTERVAL '14 days'
            GROUP BY 1
            ORDER BY 1
            """
        )
        notif_dias = list(cursor.fetchall())
        cursor.execute(
            """
            SELECT z.tipo, COUNT(*) AS n
            FROM suscripciones s
            JOIN zonas z ON z.id = s.zona_id
            WHERE s.activa AND s.baja_en IS NULL
            GROUP BY z.tipo
            ORDER BY n DESC
            """
        )
        dist_zonas = list(cursor.fetchall())
        cursor.execute(
            """
            SELECT COUNT(*) FILTER (WHERE activo) AS activos,
                   COUNT(*) FILTER (WHERE correo_confirmado) AS confirmados,
                   COUNT(*) FILTER (WHERE pausado) AS pausados,
                   COUNT(*) AS total
            FROM usuarios
            """
        )
        usuarios = dict(cursor.fetchone() or {})
        cursor.execute(
            """
            SELECT COUNT(*) AS n FROM resumenes_enviados
            WHERE creado_en >= NOW() - INTERVAL '14 days'
            """
        )
        informes_14d = cursor.fetchone()["n"]
        cursor.execute(
            """
            SELECT r.id, r.fecha_local, r.tipo, r.estado, r.detalle, r.creado_en, u.correo
            FROM resumenes_enviados r
            JOIN usuarios u ON u.id = r.usuario_id
            ORDER BY r.creado_en DESC
            LIMIT 20
            """
        )
        informes = []
        for fila in cursor.fetchall():
            fila = dict(fila)
            fila["destinatario"] = enmascarar_correo(fila.pop("correo"))
            informes.append(fila)
        cursor.execute(
            """
            SELECT n.id, n.tipo_evento, n.nivel_coincidencia, n.estado, n.creada_en,
                   i.municipalidad, i.cod_incidencia, z.nombre AS zona, z.tipo AS zona_tipo
            FROM notificaciones n
            LEFT JOIN interrupciones i ON i.id = n.interrupcion_id
            LEFT JOIN suscripciones s ON s.id = n.suscripcion_id
            LEFT JOIN zonas z ON z.id = s.zona_id
            ORDER BY n.creada_en DESC
            LIMIT 15
            """
        )
        notif_recientes = list(cursor.fetchall())
        cursor.execute(
            """
            SELECT id, municipalidad, tipo_incid, fec_deteccion, fec_estimada,
                   areas_afectadas, infor_web, cod_incidencia
            FROM interrupciones
            WHERE ambito_lima IS TRUE
            ORDER BY COALESCE(actualizado_en_fuente, fec_deteccion) DESC NULLS LAST
            LIMIT 12
            """
        )
        cortes_recientes = list(cursor.fetchall())
        max_d = max((int(f["n"]) for f in por_distrito), default=1) or 1
        max_n = max((int(f["n"]) for f in notif_estado), default=1) or 1
        max_dia = max((int(f["n"]) for f in notif_dias), default=1) or 1
        for fila in por_distrito:
            fila["pct"] = round(100 * int(fila["n"]) / max_d)
        for fila in notif_estado:
            fila["pct"] = round(100 * int(fila["n"]) / max_n)
        for fila in notif_dias:
            fila["pct"] = round(100 * int(fila["n"]) / max_dia)
            fila["dia"] = str(fila["dia"])
    return {
        "por_distrito": por_distrito,
        "por_tipo": por_tipo,
        "notif_estado": notif_estado,
        "notif_dias": notif_dias,
        "dist_zonas": dist_zonas,
        "usuarios": usuarios,
        "informes_14d": informes_14d,
        "informes": informes,
        "notif_recientes": notif_recientes,
        "cortes_recientes": cortes_recientes,
    }


def listar_usuarios_operador(conexion, q: str | None = None, limite=200):
    with conexion.cursor(row_factory=dict_row) as cursor:
        if q and q.strip():
            cursor.execute(
                """
                SELECT u.id, u.correo, u.correo_confirmado, u.activo, u.pausado,
                       u.creado_en, u.resumen_frecuencia, u.formato_correo,
                       u.max_avisos_dia, u.horas_informe,
                       COUNT(s.id) FILTER (WHERE s.activa AND s.baja_en IS NULL) AS zonas
                FROM usuarios u
                LEFT JOIN suscripciones s ON s.usuario_id = u.id
                WHERE u.correo ILIKE %s
                GROUP BY u.id
                ORDER BY u.id DESC
                LIMIT %s
                """,
                ("%" + q.strip()[:80] + "%", limite),
            )
        else:
            cursor.execute(
                """
                SELECT u.id, u.correo, u.correo_confirmado, u.activo, u.pausado,
                       u.creado_en, u.resumen_frecuencia, u.formato_correo,
                       u.max_avisos_dia, u.horas_informe,
                       COUNT(s.id) FILTER (WHERE s.activa AND s.baja_en IS NULL) AS zonas
                FROM usuarios u
                LEFT JOIN suscripciones s ON s.usuario_id = u.id
                GROUP BY u.id
                ORDER BY u.id DESC
                LIMIT %s
                """,
                (limite,),
            )
        return list(cursor.fetchall())


def usuario_operador(conexion, usuario_id: int):
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT id, correo, correo_confirmado, activo, pausado, creado_en,
                   resumen_frecuencia, formato_correo, max_avisos_dia, horas_informe,
                   aviso_inmediato, silenciar_finde, alerta_programada, alerta_imprevista
            FROM usuarios WHERE id = %s
            """,
            (usuario_id,),
        )
        usuario = cursor.fetchone()
        if not usuario:
            return None
        cursor.execute(
            """
            SELECT s.id, s.activa, s.confirmada, s.pausada, z.tipo, z.nombre, z.distrito_padre
            FROM suscripciones s
            JOIN zonas z ON z.id = s.zona_id
            WHERE s.usuario_id = %s
            ORDER BY s.id
            """,
            (usuario_id,),
        )
        usuario["suscripciones"] = list(cursor.fetchall())
        return usuario


def intentos_de(conexion, notificacion_id: int):
    with conexion.cursor(row_factory=dict_row) as cursor:
        cursor.execute(
            """
            SELECT fecha_intento, resultado, mensaje, modo, worker_id
            FROM intentos_notificacion
            WHERE notificacion_id = %s
            ORDER BY fecha_intento
            """,
            (notificacion_id,),
        )
        return list(cursor.fetchall())
