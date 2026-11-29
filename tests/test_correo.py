from src.correo import advertencia_smtp_publico, debe_enviar_smtp, modo_canal


def test_smtp_apagado_por_defecto(monkeypatch):
    from src import correo as c

    monkeypatch.setattr(c, "SMTP_ENABLED", False)
    monkeypatch.setattr(c, "MODO_ENVIO", "simulacion")
    assert debe_enviar_smtp() is False
    assert modo_canal() == "simulacion"


def test_smtp_opt_in(monkeypatch):
    from src import correo as c

    monkeypatch.setattr(c, "CORREO_PROVEEDOR", "mailpit")
    monkeypatch.setattr(c, "SMTP_ENABLED", True)
    monkeypatch.setattr(c, "MODO_ENVIO", "mailpit")
    monkeypatch.setattr(c, "OPERACION_PUBLICA", False)
    assert c.debe_enviar_smtp() is True
    assert c.modo_canal() == "smtp"


def test_enviar_usa_smtp_mock(monkeypatch):
    from src import correo as c

    class Dummy:
        def __init__(self, *a, **k):
            self.sent = None

        def __enter__(self):
            return self

        def __exit__(self, *a):
            return False

        def send_message(self, mensaje):
            self.__class__.last = mensaje

        def starttls(self):
            return None

        def login(self, *a):
            return None

    monkeypatch.setattr(c, "smtplib", type("S", (), {"SMTP": Dummy})())
    monkeypatch.setattr(c, "CORREO_PROVEEDOR", "smtp")
    monkeypatch.setattr(c, "SMTP_ENABLED", True)
    monkeypatch.setattr(c, "MODO_ENVIO", "real")
    monkeypatch.setattr(c, "SMTP_STARTTLS", False)
    monkeypatch.setattr(c, "SMTP_USER", "")
    texto = c.enviar("demo@example.com", "Asunto", "Cuerpo", "<p>x</p>", host="mailpit", puerto=1025)
    assert "aceptó" in texto
    assert Dummy.last["To"] == "demo@example.com"


def test_aviso_publico_sin_transporte(monkeypatch):
    from src import correo as c

    monkeypatch.setattr(c, "OPERACION_PUBLICA", True)
    monkeypatch.setattr(c, "CORREO_PROVEEDOR", "")
    monkeypatch.setattr(c, "BREVO_API_KEY", "")
    monkeypatch.setattr(c, "RESEND_API_KEY", "")
    monkeypatch.setattr(c, "SMTP_ENABLED", False)
    monkeypatch.setattr(c, "MODO_ENVIO", "real")
    aviso = advertencia_smtp_publico()
    assert aviso
    assert "brevo" in aviso.lower()
    assert "RESEND_API_KEY" not in aviso or "BREVO_API_KEY" in aviso


def test_aviso_publico_brevo_ok(monkeypatch):
    from src import correo as c

    monkeypatch.setattr(c, "OPERACION_PUBLICA", True)
    monkeypatch.setattr(c, "CORREO_PROVEEDOR", "brevo")
    monkeypatch.setattr(c, "BREVO_API_KEY", "xkeysib-test")
    monkeypatch.setattr(c, "MODO_ENVIO", "real")
    monkeypatch.setattr(c, "SMTP_FROM", "avisos@gmail.com")
    assert advertencia_smtp_publico() is None
    assert modo_canal() == "brevo"
