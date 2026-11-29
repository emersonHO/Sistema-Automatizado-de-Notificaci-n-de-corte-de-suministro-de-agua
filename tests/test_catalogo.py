from src.catalogo import (
    catalogo_por_zona_id,
    hora_en_ventana,
    incorporar_interrupcion,
    parsear_horas_informe,
    reconstruir_catalogo,
)
from src.ciudadano import construir_zonas_formulario


def test_sectores_sin_palabra_sector(conexion):
    from src.catalogo import items_de_interrupcion

    items = items_de_interrupcion(
        {
            "municipalidad": "Santa Anita",
            "municipalidad_normalizada": "SANTA ANITA",
            "infor_web": "168, 212",
            "areas_afectadas": "Urb. Demo",
        }
    )
    tipos = {(t, c) for _, t, c, _ in items}
    assert ("SECTOR", "168") in tipos
    assert ("SECTOR", "212") in tipos


def test_parsear_horas_informe():
    assert parsear_horas_informe("07:00, 19:00") == ["07:00", "19:00"]
    assert parsear_horas_informe("25:00") == []
    assert len(parsear_horas_informe("06:00,07:00,08:00,12:00,18:00")) == 4


def test_hora_en_ventana():
    from datetime import datetime

    from src.catalogo import hora_mas_cercana

    ahora = datetime(2026, 11, 29, 7, 5)
    assert hora_en_ventana("07:00", ahora)
    assert not hora_en_ventana("19:00", ahora)
    assert hora_en_ventana("07:00", datetime(2026, 11, 29, 7, 16))
    assert not hora_en_ventana("07:00", datetime(2026, 11, 29, 7, 25))
    assert hora_mas_cercana(["07:00", "07:15"], datetime(2026, 11, 29, 7, 14)) == "07:15"
    assert hora_mas_cercana(["19:00"], ahora) is None


def test_catalogo_desde_lote(conexion):
    with conexion.cursor() as cursor:
        cursor.execute(
            """
            INSERT INTO interrupciones (
                id, municipalidad, municipalidad_normalizada, areas_afectadas,
                infor_web, ambito_lima, datos, hash_origen
            ) VALUES (
                900001, 'Independencia', 'INDEPENDENCIA',
                'Urb. Santa Aurelia; A.H. El Amauta',
                'Sectores 168 y 212', TRUE, '{}'::jsonb, repeat('0', 64)
            )
            """
        )
    conexion.commit()
    catalogo = catalogo_por_zona_id(conexion)
    indep = next(v for v in catalogo.values() if v["nombre"].upper().startswith("INDEPENDENCIA"))
    assert "168" in indep["sectores"]
    assert "212" in indep["sectores"]
    assert any("Aurelia" in a or "AURELIA" in a.upper() for a in indep["areas"])


def test_catalogo_no_borra_al_incorporar_nuevo(conexion):
    reconstruir_catalogo(conexion)
    incorporar_interrupcion(
        conexion,
        {
            "municipalidad": "Independencia",
            "municipalidad_normalizada": "INDEPENDENCIA",
            "infor_web": "Sector 999",
            "areas_afectadas": "Urb. Nueva Vista",
        },
    )
    conexion.commit()
    cat = catalogo_por_zona_id(conexion)
    indep = next(v for v in cat.values() if v["nombre"].upper().startswith("INDEPENDENCIA"))
    assert "999" in indep["sectores"]
    assert any("Vista" in a for a in indep["areas"])


def test_construir_zonas_multi(conexion):
    from src.suscripciones import listar_zonas_lima

    distritos = [z for z in listar_zonas_lima(conexion) if z["tipo"] == "DISTRITO"]
    did = str(distritos[0]["id"])
    zonas = construir_zonas_formulario(
        conexion,
        distrito_id=did,
        todo_distrito=False,
        sectores=["168", "212"],
        areas=["Urb. Demo", "A.H. Prueba"],
    )
    assert any(z.get("tipo") == "SECTOR" for z in zonas)
    assert sum(1 for z in zonas if z.get("tipo") == "AREA") == 2
