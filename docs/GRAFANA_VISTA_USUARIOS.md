# Grafana para la vista de usuarios

Render Free no hospeda Grafana. Los ciudadanos ya tienen cifras en `/estadisticas` (sin correos). Grafana es opcional: sirve para un panel más visual, en su PC o en Grafana Cloud.

## A. Lo que ve cualquier usuario (sin Grafana)

1. Abra `https://SU-SERVICIO.onrender.com/estadisticas`.
2. Ahí aparecen totales del lote, tipos de corte, distritos con más registros y el estado de la última captura.
3. Si más adelante publica un dashboard y pone su URL en `GRAFANA_PUBLIC_URL`, ese panel se incrusta debajo en la misma página y en `/admin/reportes`.

No hace falta cuenta de Grafana para usar `/estadisticas`.

## B. Grafana en su PC (demostración o tesis)

1. En la carpeta del proyecto, con Docker Desktop abierto:

   `docker compose --env-file .env.docker up -d prometheus grafana`

2. Abra http://127.0.0.1:3000
3. Usuario inicial: `admin` / la contraseña de `GRAFANA_ADMIN_PASSWORD` en `.env.docker` (cámbiela si el asistente lo pide).
4. En **Connections → Data sources** debe aparecer Prometheus (`http://prometheus:9090`). Los dashboards de `observability/grafana/dashboards/` se cargan solos.
5. Para que Prometheus lea `/metrics` del web en Render:

   - En el web: `PROTEGER_METRICS=true` y `INTERNAL_API_TOKEN` (el mismo secreto que GitHub Actions).
   - En Prometheus local, el scrape usa `Authorization: Bearer` + ese token.
6. Abra los paneles **Estado general**, **Pipeline**, **Notificaciones** e **Informes ciudadano**. Son agregados; no muestran correos.

## C. Grafana Cloud (para incrustar en la web pública)

1. Cree una cuenta en [Grafana Cloud](https://grafana.com/products/cloud/) (plan gratuito alcanza para un dashboard).
2. Cree un **dashboard** con las mismas consultas que en local, o importe un JSON de `observability/grafana/dashboards/`.
3. En el dashboard: **Share → Public dashboard** (o **Embed**) y copie la URL pública. No incruste un enlace que pida login: el iframe de la web pública no puede iniciar sesión.
4. En Render → Environment:

   `GRAFANA_PUBLIC_URL=https://...grafana.net/public-dashboards/...`

5. Redeploy. Compruebe `/estadisticas` y `/admin/reportes`: debe verse el iframe.
6. Si Grafana Cloud debe scrapear `/metrics` de Render, agregue el job con cabecera `Authorization: Bearer` + `INTERNAL_API_TOKEN`. Sin el token, `/metrics` puede devolver 401.

## D. Qué no hacer

- No instale Grafana en el Web Service de Render Free: no hay disco persistente ni RAM suficiente.
- No publique un dashboard con correos, tokens o tablas de usuarios.
- No afirme que Grafana “ya está en producción” solo porque existe `/estadisticas`.
