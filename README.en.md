<div align="center">

# RPMGARAGE

**Local management for an auto repair shop.**
Appointments · Customers · Diagnostics · Estimates · Invoices

`Windows` · `Desktop` · `No cloud` · `Your data stays on your computer`

</div>

🌐 [Español](README.md) | English

---

## What it is

RPMGARAGE is a desktop application for small auto repair shops. It runs on a single Windows computer, does not require an internet connection, and stores all data locally.

It is designed for everyday shop work: appointment scheduling, customer profiles and their vehicles, diagnostics with photos in PDFs, estimates, and invoicing with a configurable template.

## Features

| Module | What it does |
|---|---|
| **Appointments** | Daily schedule with a calendar, statuses (pending/confirmed/completed/cancelled), and quick access to the vehicle record. |
| **Customers and vehicles** | Customer profiles, vehicles by license plate, and appointment, estimate, and invoice history. Records can be archived (not deleted) to preserve traceability. |
| **Diagnostics** | Record the vehicle’s reason for visit, findings, recommended work, notes, and photos. Generates a downloadable PDF. |
| **Estimates** | Add line items manually or from a catalog, calculate VAT and totals, generate PDFs, set validity dates, and convert estimates to invoices. |
| **Invoices** | Editable drafts; issue invoices with yearly sequential numbering using the `YYYY-NNNN` format; apply 21% VAT or exempt status with a reason; archive PDFs; and issue credit notes. |
| **Templates** | Visual A4 editor for positioning estimate/invoice sections (issuer, customer, vehicle, line items, totals, notes, footer, and logo), with an optional reference image. |
| **Settings and backups** | Shop details, manual and automatic daily backups (SQLite + photos/PDFs/templates), and configurable retention. |

## How it works

```text
┌─────────────────────────────────────────────────────────┐
│  Desktop window (pywebview / WebView2)                  │
│  ┌───────────────────────────────────────────────────┐  │
│  │  Local web interface (Jinja2 + HTMX)              │  │
│  │  Appointments · Customers · Diagnostics · Estimates│ │
│  └──────────────────────┬────────────────────────────┘  │
│                         │ HTTP on 127.0.0.1             │
│  ┌──────────────────────▼────────────────────────────┐  │
│  │  FastAPI + business services                      │  │
│  │  validation · VAT · numbering · PDF · backups     │  │
│  └──────────────────────┬────────────────────────────┘  │
│                         │                               │
│  ┌──────────────────────▼────────────────────────────┐  │
│  │  SQLite (local) + user data folders               │  │
│  └───────────────────────────────────────────────────┘  │
└─────────────────────────────────────────────────────────┘
```

- Data is stored in the user's data folder (`%LOCALAPPDATA%\RPMGARAGE` by default).
- Issued invoices are not modified: their PDFs are archived, and corrections are handled with credit notes.
- PDFs are generated locally (HTML → PDF using Chromium/Edge).

## Stack

| Layer | Technology |
|---|---|
| Language | Python 3.12+ |
| Backend | FastAPI + Uvicorn |
| Database | SQLite + SQLAlchemy 2 + Alembic |
| Interface | Jinja2 + HTMX (custom CSS, no CDN) |
| Desktop | pywebview (WebView2) |
| PDF | Playwright (Edge/Chrome channel) |
| Images | Pillow |
| Tests / quality | pytest + httpx + Ruff |
| Packaging | PyInstaller |

## Development

```bash
python -m venv .venv
.venv\Scripts\activate
pip install -e ".[dev]"

# browser (development)
uvicorn app.main:app --reload --host 127.0.0.1

# desktop window
python -m app.desktop
```

Checks:

```bash
pytest
ruff check .
```

## Windows build (release)

```bat
packaging\build_windows.bat
```

Creates `dist\RPMGARAGE\RPMGARAGE.exe` (folder-based distribution). To run it on another computer:

- Windows 10/11.
- WebView2 Runtime (usually already installed; the launcher attempts to install it if missing).
- Microsoft Edge or Chrome available for PDF generation.

App data is not stored inside the `.exe`; it is created in the user's data folder.

## Structure

```text
app/
  main.py            # FastAPI entry point
  desktop.py         # desktop window
  models/            # SQLAlchemy
  schemas/           # Pydantic
  services/          # business logic
  routers/           # HTML pages + API
  documents/         # PDFs (diagnostics, estimates, invoices, templates)
  templates/         # Jinja2
  static/            # local CSS/JS/fonts
migrations/          # Alembic
tests/               # pytest
packaging/           # PyInstaller
```
