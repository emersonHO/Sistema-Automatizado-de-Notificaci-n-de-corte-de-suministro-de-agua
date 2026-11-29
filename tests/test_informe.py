from src.plantillas_correo import resumen


def _informe(**extra):
    base = {
        "config": {
            "frecuencia": "diario",
            "horas": "07:00,19:00",
            "formato": "completo",
            "inmediato": True,
            "programada": True,
            "imprevista": True,
            "finde": False,
            "tope": 8,
            "nombres": ["Sector 168", "Urb. Demo"],
            "sectores": ["Sector 168"],
            "areas": ["Urb. Demo"],
            "distritos": [],
        },
        "coincidencias": [],
        "otras_distrito": [],
        "ejemplo": None,
        "dia_otras": "",
        "sin_cortes": True,
        "filas": [],
        "zonas": [],
        "total": 0,
    }
    base.update(extra)
    return base


def test_resumen_sin_cortes_incluye_otras_y_config():
    informe = _informe(
        otras_distrito=[
            {
                "distrito": "Independencia",
                "sector": "212",
                "areas": "Urb. Otra",
                "inicio": "29/11/2026 08:00",
                "fin": "29/11/2026 14:00",
            }
        ],
        dia_otras="2026-11-29",
        ejemplo={
            "distrito": "Independencia",
            "sector": "212",
            "areas": "Urb. Otra",
            "inicio": "29/11/2026 08:00",
            "fin": "29/11/2026 14:00",
        },
    )
    asunto, texto, html = resumen(informe, "http://g", "http://b")
    assert "Informe" in asunto
    assert "07:00,19:00" in texto
    assert "Urb. Demo" in texto
    assert "no hay cortes coincidentes" in texto.lower() or "no hay cortes" in texto.lower()
    assert "Urb. Otra" in texto
    assert "08:00" in texto
    assert "14:00" in html
    assert "Tu configuración" in html


def test_resumen_con_coincidencias():
    informe = _informe(
        sin_cortes=False,
        coincidencias=[
            {
                "distrito": "Independencia",
                "tipo": "PROGRAMADA",
                "sector": "168",
                "areas": "Urb. Demo",
                "inicio": "29/11/2026 06:00",
                "fin": "29/11/2026 12:00",
                "zona": "Sector 168",
            }
        ],
        ejemplo={
            "distrito": "Independencia",
            "sector": "168",
            "areas": "Urb. Demo",
            "inicio": "29/11/2026 06:00",
            "fin": "29/11/2026 12:00",
        },
    )
    _, texto, html = resumen(informe, "http://g", "http://b")
    assert "Sector 168" in texto
    assert "PROGRAMADA" in texto
    assert "Urb. Demo" in html
    assert "otras zonas" not in texto.lower()
