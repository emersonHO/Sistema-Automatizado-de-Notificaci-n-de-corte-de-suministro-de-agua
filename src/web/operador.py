"""Rutas del panel operador: reportes, Grafana y CRUD de usuarios."""

from __future__ import annotations

from pathlib import Path

from fastapi import APIRouter, Form, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates

from src.catalogo import parsear_horas_informe
from src.ciudadano import cancelar_todo, confirmar_publico, registrar_publico
from src.config import GRAFANA_PUBLIC_URL
from src.correo import advertencia_smtp_publico
from src.db import conectar
from src.suscripciones import listar_zonas_lima
from src.url_publica import url_base
from src.web.consultas import listar_usuarios_operador, reporte_operativo, usuario_operador
from src.web.seguridad import admin_requerido, csrf_token, sesion_admin, validar_csrf

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parent / "templates"))


def _exige(request: Request):
    if sesion_admin(request):
        return None
    return RedirectResponse("/admin/login?siguiente=" + request.url.path, status_code=303)


def _ctx(request: Request, **kwargs):
    datos = {
        "request": request,
        "base_url": url_base(),
        "aviso_smtp": advertencia_smtp_publico(),
        "aviso_fuente": (
            "La información procede de una fuente pública de un tercero "
            "y no reemplaza los canales oficiales."
        ),
        "es_admin": sesion_admin(request),
        "auth_activa": admin_requerido(),
        "csrf": csrf_token(request),
        "flash": request.session.pop("flash", None),
        "nav_actual": request.url.path,
        "grafana_public_url": GRAFANA_PUBLIC_URL,
    }
    datos.update(kwargs)
    return datos


@router.get("/admin/reportes", response_class=HTMLResponse)
def reportes(request: Request):
    bloqueo = _exige(request)
    if bloqueo:
        return bloqueo
    with conectar() as conexion:
        datos = reporte_operativo(conexion)
    return templates.TemplateResponse("operador_reportes.html", _ctx(request, reporte=datos))


@router.get("/admin/usuarios", response_class=HTMLResponse)
def usuarios_lista(request: Request, q: str | None = None):
    bloqueo = _exige(request)
    if bloqueo:
        return bloqueo
    with conectar() as conexion:
        filas = listar_usuarios_operador(conexion, q=q)
        distritos = [z for z in listar_zonas_lima(conexion) if z["tipo"] == "DISTRITO"]
    return templates.TemplateResponse(
        "operador_usuarios.html",
        _ctx(request, filas=filas, q=q or "", distritos=distritos),
    )


@router.get("/admin/usuarios/{usuario_id}", response_class=HTMLResponse)
def usuario_detalle(request: Request, usuario_id: int):
    bloqueo = _exige(request)
    if bloqueo:
        return bloqueo
    with conectar() as conexion:
        usuario = usuario_operador(conexion, usuario_id)
    if not usuario:
        request.session["flash"] = "No existe ese usuario."
        return RedirectResponse("/admin/usuarios", status_code=303)
    return templates.TemplateResponse("operador_usuario.html", _ctx(request, usuario=usuario))


@router.post("/admin/usuarios")
def usuario_crear(
    request: Request,
    csrf: str = Form(""),
    correo: str = Form(...),
    distrito: str = Form(...),
    confirmar: str = Form(default=""),
):
    bloqueo = _exige(request)
    if bloqueo:
        return bloqueo
    validar_csrf(request, csrf)
    with conectar() as conexion:
        try:
            if not str(distrito).isdigit():
                raise ValueError("Selecciona un distrito.")
            resultado = registrar_publico(
                correo,
                [{"zona_id": int(distrito)}],
                consentimiento=True,
                conexion=conexion,
            )
            if confirmar in {"on", "true", "1"} and resultado.get("token"):
                confirmar_publico(resultado["token"], conexion)
            conexion.commit()
        except ValueError as error:
            conexion.rollback()
            request.session["flash"] = str(error)
            return RedirectResponse("/admin/usuarios", status_code=303)
    request.session["flash"] = "Usuario registrado."
    return RedirectResponse("/admin/usuarios", status_code=303)


@router.post("/admin/usuarios/{usuario_id}")
def usuario_actualizar(
    request: Request,
    usuario_id: int,
    csrf: str = Form(""),
    activo: str = Form(default=""),
    pausado: str = Form(default=""),
    correo_confirmado: str = Form(default=""),
    max_avisos_dia: str = Form(default="8"),
    resumen_frecuencia: str = Form(default="ninguno"),
    horas_informe: str = Form(default="07:00"),
    formato_correo: str = Form(default="completo"),
):
    bloqueo = _exige(request)
    if bloqueo:
        return bloqueo
    validar_csrf(request, csrf)
    horas = ",".join(parsear_horas_informe(horas_informe) or ["07:00"])
    tope = int(max_avisos_dia) if str(max_avisos_dia).isdigit() else 8
    frecuencia = resumen_frecuencia if resumen_frecuencia in {"ninguno", "diario", "semanal"} else "ninguno"
    formato = formato_correo if formato_correo in {"completo", "breve"} else "completo"
    with conectar() as conexion:
        with conexion.cursor() as cursor:
            cursor.execute(
                """
                UPDATE usuarios SET
                    activo = %s,
                    pausado = %s,
                    correo_confirmado = %s,
                    max_avisos_dia = %s,
                    resumen_frecuencia = %s,
                    horas_informe = %s,
                    formato_correo = %s
                WHERE id = %s
                """,
                (
                    activo in {"on", "true", "1"},
                    pausado in {"on", "true", "1"},
                    correo_confirmado in {"on", "true", "1"},
                    max(1, min(30, tope)),
                    frecuencia,
                    horas,
                    formato,
                    usuario_id,
                ),
            )
        conexion.commit()
    request.session["flash"] = "Usuario actualizado."
    return RedirectResponse(f"/admin/usuarios/{usuario_id}", status_code=303)


@router.post("/admin/usuarios/{usuario_id}/eliminar")
def usuario_eliminar(request: Request, usuario_id: int, csrf: str = Form("")):
    bloqueo = _exige(request)
    if bloqueo:
        return bloqueo
    validar_csrf(request, csrf)
    with conectar() as conexion:
        cancelar_todo(usuario_id, conexion)
        conexion.commit()
    request.session["flash"] = "Usuario desactivado y suscripciones dadas de baja."
    return RedirectResponse("/admin/usuarios", status_code=303)
