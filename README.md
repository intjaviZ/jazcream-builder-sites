# builder-sites

Servicio **FastAPI** encargado de recibir la instantánea (snapshot) de una publicación y generar **HTML estático semántico y optimizado para SEO** en disco (`dist/`), junto con índice, páginas de categoría, `sitemap.xml` y `robots.txt`.

> **Nota de seguridad:** Este servicio no tiene autenticación porque está diseñado para ser consumido únicamente por la API central (CMS Core) en una red privada o en `127.0.0.1`. Nunca debe exponerse directamente a internet.

## Arquitectura por capas

```
router → controller → service → (repository, renderer)
```

- `app/routers/`: declaración de rutas HTTP, códigos de estado y dependencias (`Depends`).
- `app/controllers/`: traducción entre HTTP y el servicio de dominio (`201`/`200`, `204`, `HTMLResponse`).
- `app/services/`: reglas de negocio (slugs reservados, checksum SHA-256, exclusión mutua con `threading.Lock`, reconstrucción de índice/categorías/sitemap).
- `app/repositories/`: persistencia en disco mediante `Protocol` (`PageRepository`) e implementación atómica (`FileSystemPageRepository`).
- `app/renderers/`: renderizado puro con Jinja2 (`autoescape=True`), tokens de tema cerrados (`theme.py`) y plantillas semánticas.
- `app/schemas/`: modelos Pydantic v2 estrictos (`extra="forbid"`).

## Requisitos

- Python 3.12+
- Windows 11 (PowerShell)

## Instalación y arranque (PowerShell)

1. Crear y activar el entorno virtual e instalar dependencias:

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements-dev.txt
```

2. Crear el archivo `.env` a partir de `.env.example`:

```powershell
Copy-Item .env.example .env
```

3. Levantar el servicio (siempre en un solo proceso, sin `--workers`):

```powershell
uvicorn app.main:app --host 127.0.0.1 --port 8001 --reload
```

## Variables de entorno

| Variable | Obligatoria | Por defecto | Descripción |
| --- | --- | --- | --- |
| `SITE_BASE_URL` | Sí | — | URL pública base sin barra final (ej. `https://misitio.com`) |
| `SITE_NAME` | No | `JAZCREAM` | Nombre del sitio en cabecera, `<title>` y Open Graph |
| `SITE_DESCRIPTION` | No | `""` | Meta description de la página de inicio |
| `SITE_LANG` | No | `es` | Atributo `lang` del documento HTML |
| `OUTPUT_DIR` | No | `./dist` | Carpeta pública donde se genera el sitio estático |
| `DATA_DIR` | No | `./data` | Carpeta privada para metadatos (`data/meta/<slug>.json`) |
| `PORT` | No | `8001` | Puerto de referencia para `uvicorn` |
| `METRICS_BEACON_URL` | No | `""` | URL pública de `beacon.js` en `metrics-api` (ej. `http://127.0.0.1:8002/v1/beacon.js`). Si está vacía, se omite el beacon |
| `METRICS_SITE_KEY` | No | `""` | Clave pública que coincide con `BEACON_PUBLIC_KEY` en `metrics-api`. Si está vacía, se omite el beacon |

> **Nota sobre analítica (`metrics-api`):** cuando `METRICS_BEACON_URL` y `METRICS_SITE_KEY` están configuradas, el `<script defer>` se inyecta únicamente en el HTML estático generado en `dist/` (con `data-slug` en artículos y sin `data-slug` en inicio y categorías), nunca en `POST /api/v1/render`. Recuerda incluir el origen del sitio estático (ej. `http://127.0.0.1:8080`) en `ALLOWED_ORIGINS` de `metrics-api`.

## Ejemplos de uso con `Invoke-RestMethod`

### 1. Verificar estado del servicio

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8001/health" -Method Get
```

### 2. Publicar o actualizar una página (`PUT /api/v1/pages/{slug}`)

```powershell
$body = @{
    slug             = "mi-primera-entrada"
    title            = "Mi primera entrada"
    meta_description = "Primer post del blog"
    category         = @{ name = "Tecnología"; slug = "tecnologia" }
    author           = "Admin Demo"
    published_at     = "2026-10-13T10:00:00Z"
    template         = @{
        regions = @("site_header", "article_header", "content", "site_footer")
        theme   = @{ font = "sans"; accent = "#4f35d2"; max_width = "medium" }
    }
    blocks           = @(
        @{ type = "header"; level = 2; text = "Bienvenidos al blog" }
        @{ type = "paragraph"; text = "Este es un proyecto universitario." }
        @{ type = "image"; url = "https://misitio.com/img/logo.png"; alt = "Logo del blog" }
        @{ type = "quote"; text = "Escribir es pensar." }
        @{ type = "code"; language = "python"; code = "print('hola')" }
    )
} | ConvertTo-Json -Depth 6

Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/v1/pages/mi-primera-entrada" `
    -Method Put `
    -ContentType "application/json; charset=utf-8" `
    -Body ([System.Text.Encoding]::UTF8.GetBytes($body))
```

### 3. Consultar metadatos de una página (`GET /api/v1/pages/{slug}`)

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/v1/pages/mi-primera-entrada" -Method Get
```

### 4. Vista previa en memoria sin escribir en disco (`POST /api/v1/render`)

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/v1/render" `
    -Method Post `
    -ContentType "application/json; charset=utf-8" `
    -Body ([System.Text.Encoding]::UTF8.GetBytes($body))
```

### 5. Eliminar una página (`DELETE /api/v1/pages/{slug}`)

```powershell
Invoke-RestMethod -Uri "http://127.0.0.1:8001/api/v1/pages/mi-primera-entrada" -Method Delete
```

## Servir el sitio generado localmente

Para inspeccionar el HTML generado en el navegador:

```powershell
python -m http.server 8080 -d dist
```

Luego abre `http://127.0.0.1:8080/`, `http://127.0.0.1:8080/mi-primera-entrada/` y `http://127.0.0.1:8080/categoria/tecnologia/`.

## Ejecutar pruebas

```powershell
python -m pytest -v
```
