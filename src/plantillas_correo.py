"""Plantillas HTML/texto de correo ciudadano. No inventan campos ausentes."""

from __future__ import annotations

from src.config import API_URL, SMTP_FROM_NAME
from src.url_publica import url_base


def _esc(texto: str) -> str:
    return (
        str(texto)
        .replace("&", "&amp;")
        .replace("<", "&lt;")
        .replace(">", "&gt;")
        .replace('"', "&quot;")
    )


def envoltorio(titulo: str, cuerpo_html: str, pie_enlaces: str = "") -> str:
    return f"""<!DOCTYPE html>
<html lang="es">
<head><meta charset="utf-8"><meta name="viewport" content="width=device-width, initial-scale=1">
<title>{_esc(titulo)}</title></head>
<body style="margin:0;background:#f4f1ea;font-family:Segoe UI,Arial,sans-serif;color:#1c2430;">
<table role="presentation" width="100%" cellspacing="0" cellpadding="0" style="background:#f4f1ea;padding:24px 12px;">
<tr><td align="center">
<table role="presentation" width="600" cellspacing="0" cellpadding="0" style="max-width:600px;background:#fff;border:1px solid #d9d2c4;border-radius:8px;">
<tr><td style="background:#16324f;color:#fff;padding:16px 24px;font-family:Georgia,serif;font-size:18px;">
{_esc(SMTP_FROM_NAME)}</td></tr>
<tr><td style="padding:24px;">
<h1 style="font-size:20px;color:#16324f;font-family:Georgia,serif;">{_esc(titulo)}</h1>
{cuerpo_html}
{pie_enlaces}
<p style="font-size:13px;color:#5b6775;">La información procede de una fuente pública de un tercero
(<a href="{_esc(API_URL)}">{_esc(API_URL)}</a>), no es un canal oficial de SEDAPAL.
Una coincidencia por distrito no confirma que tu vivienda esté afectada.</p>
</td></tr></table>
</td></tr></table>
</body></html>"""


def pie(gestion: str, baja: str) -> str:
    return f"""<p style="font-size:13px;">
<a href="{_esc(gestion)}">Gestionar preferencias</a> ·
<a href="{_esc(baja)}">Cancelar suscripción</a>
</p>"""


def confirmacion(enlace: str) -> tuple[str, str, str]:
    asunto = "Confirma tu correo para recibir avisos de corte de agua"
    texto = (
        "Para activar los avisos, abre este enlace:\n\n"
        f"{enlace}\n\nCaduca a las pocas horas. Si no te registraste, puedes ignorar el mensaje."
    )
    html = envoltorio(
        "Confirma tu correo",
        "<p>Falta un paso: confirmar esta dirección. Hasta entonces no enviamos avisos.</p>"
        f'<p><a href="{_esc(enlace)}" style="display:inline-block;background:#16324f;color:#fff;'
        f'padding:12px 20px;border-radius:6px;text-decoration:none;">Confirmar correo</a></p>'
        f"<p style='font-size:13px;color:#5b6775;'>Si el botón no abre: {_esc(enlace)}</p>",
    )
    return asunto, texto, html


def interrupcion(
    tipo: str,
    interrupcion: dict,
    coincidencia: dict,
    zona: dict,
    gestion: str,
    baja: str,
) -> tuple[str, str, str]:
    asuntos = {
        "NUEVA": "Corte de agua reportado en tu zona",
        "MODIFICADA": "Cambio en un corte de agua de tu zona",
        "CANCELADA": "Se canceló un corte que teníamos en tu zona",
    }
    asunto = asuntos.get(tipo, "Aviso de interrupción de agua")
    if (zona.get("formato_correo") or "completo") == "breve":
        texto = (
            f"{zona.get('nombre') or 'Tu zona'}: posible coincidencia "
            f"({interrupcion.get('municipalidad') or '—'}). "
            f"Detalle: {url_base()}/interrupciones/{interrupcion.get('id') or ''}\n"
            f"Gestionar: {gestion}"
        )
        html = envoltorio(
            asunto,
            f"<p>{_esc(zona.get('nombre') or 'Tu zona')} · {_esc(interrupcion.get('municipalidad') or '—')}</p>"
            f"<p><a href='{_esc(url_base())}/interrupciones/{_esc(interrupcion.get('id') or '')}'>Ver detalle</a></p>",
            pie(gestion, baja),
        )
        return asunto, texto, html
    campos = [
        ("Zona de interés", zona.get("nombre")),
        ("Tipo de zona", zona.get("tipo")),
        ("Nivel de coincidencia", coincidencia.get("nivel")),
        ("Alcance", "Posible afectación territorial; no confirma un domicilio."),
        ("Distrito o zona reportada", interrupcion.get("municipalidad")),
        ("Tipo de interrupción", interrupcion.get("tipo_incid")),
        ("Áreas o referencias", interrupcion.get("areas_afectadas")),
        ("Sector informado", interrupcion.get("infor_web")),
        ("Inicio publicado", interrupcion.get("fec_deteccion")),
        ("Fecha estimada (no confirmada)", interrupcion.get("fec_estimada")),
        ("Causa informada", interrupcion.get("causa")),
        ("Estado informado", interrupcion.get("estado")),
        ("Identificador", interrupcion.get("cod_incidencia") or interrupcion.get("id")),
        ("Fuente", API_URL),
    ]
    lineas = [
        "Hay un corte publicado que coincide con una zona de tu suscripción.",
        coincidencia.get("explicacion") or "",
    ]
    items = ""
    for etiqueta, valor in campos:
        if valor is None or str(valor).strip() in {"", "None", "null"}:
            continue
        lineas.append(f"{etiqueta}: {valor}")
        items += f"<li><strong>{_esc(etiqueta)}:</strong> {_esc(valor)}</li>"
    lineas += [
        "",
        "La información procede de una fuente pública de un tercero.",
        "Una coincidencia territorial no confirma que tu vivienda esté afectada.",
        f"Preferencias: {gestion}",
        f"Cancelar: {baja}",
        f"Sitio: {url_base()}",
    ]
    html = envoltorio(
        asunto,
        "<p>Este aviso es por coincidencia de zona. <strong>No confirma</strong> que tu vivienda quede sin agua.</p>"
        f"<ul>{items}</ul>"
        f"<p>{_esc(coincidencia.get('explicacion') or '')}</p>",
        pie(gestion, baja),
    )
    return asunto, "\n".join(str(x) for x in lineas if x), html


def gestion_acceso(enlace: str) -> tuple[str, str, str]:
    asunto = "Enlace para revisar tus avisos de agua"
    texto = f"Abre este enlace para cambiar zonas, horarios o pedir un reporte:\n{enlace}\n"
    html = envoltorio(
        "Tu cuenta de avisos",
        f'<p><a href="{_esc(enlace)}">Abrir preferencias</a></p>',
    )
    return asunto, texto, html


def baja_confirmada() -> tuple[str, str, str]:
    asunto = "Dejamos de enviar avisos a este correo"
    texto = "La suscripción quedó cancelada. No enviaremos más avisos a esta dirección."
    html = envoltorio("Suscripción cancelada", f"<p>{texto}</p>")
    return asunto, texto, html


def _bloque_corte(c: dict) -> str:
    return (
        f"<li><strong>{_esc(c.get('distrito'))}</strong> · {_esc(c.get('tipo'))}<br>"
        f"Sector: {_esc(c.get('sector'))}<br>"
        f"Áreas: {_esc(c.get('areas'))}<br>"
        f"Inicio: {_esc(c.get('inicio'))} · Restablecimiento (publicado): {_esc(c.get('fin'))}"
        f"{'<br>Zona de tu suscripción: ' + _esc(c['zona']) if c.get('zona') else ''}"
        f"</li>"
    )


def resumen(informe: dict, gestion: str, baja: str) -> tuple[str, str, str]:
    cfg = informe.get("config") or {}
    coincidencias = informe.get("coincidencias") or []
    otras = informe.get("otras_distrito") or []
    ejemplo = informe.get("ejemplo")
    asunto = "Informe de cortes en tus zonas"
    zonas = cfg.get("nombres") or []
    cfg_txt = (
        f"Sectores: {', '.join(cfg.get('sectores') or ['—'])}. "
        f"Áreas: {', '.join(cfg.get('areas') or ['—'])}. "
        f"Distrito completo: {', '.join(cfg.get('distritos') or ['no'])}. "
        f"Avisos: {'programados' if cfg.get('programada') else 'sin programados'}"
        f" / {'imprevistos' if cfg.get('imprevista') else 'sin imprevistos'}. "
        f"Formato {cfg.get('formato')}. "
        f"Informe {cfg.get('frecuencia')} a las {cfg.get('horas')} (hora Lima). "
        f"Tope {cfg.get('tope')} avisos/día."
    )
    lineas = ["Informe de tus avisos de agua", "", "Cómo está configurada tu cuenta:", cfg_txt, ""]
    html_cfg = f"<p><strong>Tu configuración</strong><br>{_esc(cfg_txt)}</p>"
    html_cfg += f"<p>Zonas activas: {_esc(', '.join(zonas) or 'ninguna')}</p>"

    if not coincidencias:
        aviso = (
            "En tus sectores o áreas no hay cortes coincidentes en el lote actual. "
            "Eso no descarta un corte que la fuente no haya publicado."
        )
        lineas += [aviso, ""]
        html_cuerpo = f"<p>{_esc(aviso)}</p>"
        if otras:
            dia = informe.get("dia_otras") or "el último día con registros"
            lineas.append(f"Cortes de {dia} en otras zonas del mismo distrito:")
            html_cuerpo += (
                f"<p><strong>Otras zonas del distrito ({_esc(dia)})</strong> "
                "— listado breve: área o sector, hora de corte y restablecimiento publicado.</p><ul>"
            )
            for o in otras:
                lineas.append(
                    f"- {o['distrito']} · {o['sector']} · {o['areas'][:80]} · "
                    f"corte {o['inicio']} · agua (publicado) {o['fin']}"
                )
                html_cuerpo += (
                    f"<li>{_esc(o['distrito'])} · sector {_esc(o['sector'])} · "
                    f"{_esc(o['areas'][:100])} · inicio {_esc(o['inicio'])} · "
                    f"restablecimiento {_esc(o['fin'])}</li>"
                )
            html_cuerpo += "</ul>"
    else:
        lineas.append("Cortes que coinciden con tus sectores o áreas:")
        html_cuerpo = "<p><strong>Coincidencias con tu suscripción</strong></p><ul>"
        for c in coincidencias:
            lineas.append(
                f"- {c['distrito']} · {c['tipo']} · {c['sector']} · {c['areas'][:80]} · "
                f"inicio {c['inicio']} · restablecimiento {c['fin']}"
            )
            html_cuerpo += _bloque_corte(c)
        html_cuerpo += "</ul>"

    if ejemplo:
        lineas += [
            "",
            "Ejemplo (último corte de una zona tuya o, si no hay, del distrito):",
            f"{ejemplo['distrito']} · {ejemplo['sector']} · {ejemplo['areas'][:120]} · "
            f"inicio {ejemplo['inicio']} · restablecimiento {ejemplo['fin']}",
        ]
        html_cuerpo += (
            "<p><strong>Último corte de referencia</strong></p>"
            f"<p>{_esc(ejemplo['distrito'])} · {_esc(ejemplo['sector'])}<br>"
            f"{_esc(ejemplo['areas'])}<br>"
            f"Inicio: {_esc(ejemplo['inicio'])} · Restablecimiento publicado: {_esc(ejemplo['fin'])}</p>"
        )

    html_cuerpo += (
        "<p>El aviso se arma con los sectores o las áreas que marcaste "
        "(puedes dejar uno de los dos vacío). No confirma el predio.</p>"
    )
    html = envoltorio(asunto, html_cfg + html_cuerpo, pie(gestion, baja))
    return asunto, "\n".join(lineas), html


def alerta_admin(asunto: str, cuerpo: str) -> tuple[str, str, str]:
    html = envoltorio(asunto, f"<pre style='white-space:pre-wrap'>{_esc(cuerpo)}</pre>")
    return asunto, cuerpo, html
