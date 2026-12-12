<div align="center">

# RPMGARAGE

**Gestión de taller mecánico, en local.**  
Citas · Clientes · Diagnósticos · Presupuestos · Facturas

`Windows` · `Escritorio` · `Sin nube` · `Datos en tu equipo`

</div>

---

## Qué es

RPMGARAGE es una aplicación de escritorio para talleres mecánicos pequeños. Funciona en un solo equipo Windows, sin internet obligatorio y guardando todos los datos en local.

Está pensada para el día a día del taller: agenda de citas, fichas de cliente con su garaje, diagnósticos con fotos en PDF, presupuestos y facturación con plantilla configurable.

## Funciones

| Módulo | Qué permite |
|---|---|
| **Citas** | Agenda diaria con calendario, estados (pendiente/confirmada/completada/cancelada) y acceso rápido a la ficha del vehículo. |
| **Clientes y garaje** | Ficha de cliente, vehículos por matrícula, historial de citas, presupuestos y facturas. Archivo (no borrado) para conservar trazabilidad. |
| **Diagnóstico** | Entrada del vehículo con motivo, hallazgos, trabajos recomendados, notas y fotos. Genera PDF descargable. |
| **Presupuestos** | Líneas manuales o desde catálogo, IVA, total automático, PDF, validez y conversión a factura. |
| **Facturas** | Borrador editable, emisión con numeración correlativa `AAAA-NNNN` lógica por año, IVA 21% o exenta con motivo, PDF archivado, rectificativas. |
| **Plantilla** | Editor visual A4 para colocar bloques de factura/presupuesto (emisor, cliente, vehículo, líneas, totales, notas, pie, logo) y usar imagen de guía. |
| **Ajustes y copias** | Datos del taller, copia manual y automática diaria (SQLite + fotos/PDF/plantillas) con retención configurable. |

## Cómo funciona

```text
┌─────────────────────────────────────────────────────────┐
│  Ventana de escritorio (pywebview / WebView2)           │
│  ┌───────────────────────────────────────────────────┐  │
│  │  Interfaz web local (Jinja2 + HTMX)               │  │
│  │  Citas · Clientes · Diagnóstico · Presupuestos    │  │
│  └──────────────────────┬────────────────────────────┘  │
│                         │ HTTP local 127.0.0.1          │
│  ┌──────────────────────▼────────────────────────────┐  │
│  │  FastAPI + servicios de negocio                   │  │
│  │  validación · IVA · numeración · PDF · backups    │  │
│  └──────────────────────┬────────────────────────────┘  │
│                         │                               │
│  ┌──────────────────────▼────────────────────────────┐  │
│  │  SQLite (local) + carpetas de datos del usuario  │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

- Los datos se guardan en la carpeta de datos del usuario (`%LOCALAPPDATA%\RPMGARAGE` por defecto).
- Las facturas emitidas no se modifican: se archiva su PDF y se corrigen con rectificativa.
- Los PDF se generan en local (HTML → PDF con motor Chromium/Edge).

## Stack

| Capa | Tecnología |
|---|---|
| Lenguaje | Python 3.12+ |
| Backend | FastAPI + Uvicorn |
| Base de datos | SQLite + SQLAlchemy 2 + Alembic |
| Interfaz | Jinja2 + HTMX (CSS propio, sin CDN) |
| Escritorio | pywebview (WebView2) |
| PDF | Playwright (canal Edge/Chrome) |
| Imágenes | Pillow |
| Tests / calidad | pytest + httpx + Ruff |
| Empaquetado | PyInstaller |

## Desarrollo

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"

# navegador (desarrollo)
uvicorn app.main:app --reload --host 127.0.0.1

# ventana de escritorio
python -m app.desktop
```

Comprobaciones:

```bash
pytest
ruff check .
```

## Build Windows (release)

```bat
packaging\build_windows.bat
```

Genera `dist\RPMGARAGE\RPMGARAGE.exe` (modo carpeta). Para ejecutar en otro equipo:

- Windows 10/11.
- WebView2 Runtime (normalmente ya instalado; el launcher intenta instalarlo si falta).
- Microsoft Edge/Chrome disponible para generar PDFs.

Los datos de la app no van dentro del `.exe`: se crean en la carpeta de datos del usuario.

## Estructura

```text
app/
  main.py            # arranque FastAPI
  desktop.py         # ventana de escritorio
  models/            # SQLAlchemy
  schemas/           # Pydantic
  services/          # lógica de negocio
  routers/           # páginas HTML + API
  documents/         # PDFs (diagnóstico, presupuesto, factura, plantilla)
  templates/         # Jinja2
  static/            # CSS/JS/fuentes locales
migrations/          # Alembic
tests/               # pytest
packaging/           # PyInstaller
```

## Licencia

Uso interno de proyecto. Ajustar antes de publicar como open source.
