from __future__ import annotations

import io
import json
import re
from pathlib import Path
from typing import Any

from fastapi import APIRouter, File, Request, UploadFile
from fastapi.responses import HTMLResponse, JSONResponse, RedirectResponse, Response
from fastapi.templating import Jinja2Templates
from PIL import Image, UnidentifiedImageError

from app.config import get_settings
from app.documents.template_engine import load_layout, render_document_html, save_layout
from app.services import backup_service, settings_service

router = APIRouter()
templates = Jinja2Templates(directory=str(Path(__file__).resolve().parents[2] / "templates"))

ALLOWED_GUIDE_TYPES = {"image/jpeg": "jpg", "image/png": "png", "image/webp": "webp"}
ALLOWED_LOGO_TYPES = {**ALLOWED_GUIDE_TYPES, "image/svg+xml": "svg"}
MAX_UPLOAD_BYTES = 10 * 1024 * 1024
MANDATORY_BLOCKS = {"issuer", "doc_meta", "client", "lines", "totals"}


def _sample_doc(kind: str = "invoice") -> dict[str, Any]:
    is_quote = kind in {"quote", "quote_many"}
    many = kind in {"invoice_many", "quote_many"}
    base = {
        "doc_title": "Presupuesto" if is_quote else "Factura",
        "number": "PRE-2026-001" if is_quote else "2026-001",
        "date": "12/05/2026",
        "valid_until": "27/05/2026" if is_quote else None,
        "rectifies": None,
        "client_name": "María López García",
        "client_phone": "612 345 678",
        "vehicle_plate": "1234 ABC",
        "vehicle_model": "Seat Ibiza 1.9 TDI",
        "lines": [
            {
                "concept": "Cambio de aceite y filtro",
                "quantity": 1,
                "unit_price": "80,00 €",
                "total": "80,00 €",
            },
            {
                "concept": "Pastillas de freno delanteras",
                "quantity": 1,
                "unit_price": "65,00 €",
                "total": "65,00 €",
            },
            {"concept": "Mano de obra", "quantity": 2, "unit_price": "35,00 €", "total": "70,00 €"},
        ],
        "subtotal": "215,00 €",
        "vat": "45,15 €",
        "total": "260,15 €",
        "vat_label": "Sí (21%)",
        "vat_reason": "",
        "notes": "Vehículo entregado con revisión de niveles.",
    }
    if many:
        extra = []
        for i in range(4, 24):
            extra.append({
                "concept": f"Línea de ejemplo {i}",
                "quantity": 1,
                "unit_price": "25,00 €",
                "total": "25,00 €",
            })
        base["lines"] = base["lines"] + extra
        base["subtotal"] = "715,00 €"
        base["vat"] = "150,15 €"
        base["total"] = "865,15 €"
    if kind == "no_vat":
        base.update({
            "doc_title": "Factura",
            "vat": "0,00 €",
            "total": base["subtotal"],
            "vat_label": "No",
            "vat_reason": "Operación exenta según artículo aplicable.",
        })
    return base


def _validate_layout(layout: dict[str, Any]) -> list[str]:
    errors: list[str] = []
    if not isinstance(layout, dict):
        return ["El layout debe ser un objeto JSON."]
    blocks = layout.get("blocks")
    if not isinstance(blocks, list) or not blocks:
        return ["El layout debe contener bloques."]
    seen: set[str] = set()
    for i, block in enumerate(blocks):
        if not isinstance(block, dict):
            errors.append(f"Bloque {i + 1}: formato no válido.")
            continue
        btype = str(block.get("type") or "")
        bid = str(block.get("id") or btype or i)
        seen.add(btype)
        for key in ("x", "y", "w", "h"):
            try:
                val = float(block.get(key, 0))
            except (TypeError, ValueError):
                errors.append(f"{bid}: {key} no es numérico.")
                continue
            if key in ("w", "h") and val <= 0:
                errors.append(f"{bid}: {key} debe ser mayor que 0.")
        try:
            x, y, w, h = (float(block.get(k, 0)) for k in ("x", "y", "w", "h"))
            if x < 0 or y < 0 or x + w > 210.5 or y + h > 297.5:
                errors.append(f"{bid}: se sale de la hoja A4.")
        except (TypeError, ValueError):
            pass
    missing = MANDATORY_BLOCKS - seen
    if missing:
        errors.append("Faltan bloques obligatorios: " + ", ".join(sorted(missing)) + ".")
    # overlap warning as error-light? keep simple: detect overlaps among visible blocks
    visible = [b for b in blocks if isinstance(b, dict) and b.get("visible") is not False]
    for i, a in enumerate(visible):
        for b in visible[i + 1:]:
            try:
                ax, ay, aw, ah = (float(a.get(k, 0)) for k in ("x", "y", "w", "h"))
                bx, by, bw, bh = (float(b.get(k, 0)) for k in ("x", "y", "w", "h"))
            except (TypeError, ValueError):
                continue
            if ax < bx + bw and ax + aw > bx and ay < by + bh and ay + ah > by:
                errors.append(
                    f"Solapamiento: {a.get('id', a.get('type'))} y {b.get('id', b.get('type'))}."
                )
                break
    return errors


def _sanitize_svg(data: bytes) -> bytes:
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode("latin-1", errors="ignore")
    # remove scripts/foreignObject and event handlers / javascript urls
    text = re.sub(r"(?is)<\s*(script|foreignObject)\b.*?<\s*/\s*\1\s*>", "", text)
    text = re.sub(r"(?is)<\s*(script|foreignObject)\b[^>]*/\s*>", "", text)
    text = re.sub(r"(?is)\s+on\w+\s*=\s*(['\"]).*?\1", "", text)
    text = re.sub(r"(?is)\s+on\w+\s*=\s*[^\s>]+", "", text)
    text = re.sub(
        r"(?is)\b(href|xlink:href)\s*=\s*(['\"])\s*(javascript:|https?:)[^'\"]*\2",
        "",
        text,
    )
    if "<svg" not in text.lower():
        raise ValueError("SVG no válido.")
    return text.encode("utf-8")


def _clean_layout(layout: dict[str, Any]) -> dict[str, Any]:
    # keep only known top-level keys + normalize blocks
    out: dict[str, Any] = {
        "version": 1,
        "page": {"width_mm": 210, "height_mm": 297, "margin_mm": 0},
        "background": (
            layout.get("background")
            if isinstance(layout.get("background"), dict)
            else {"image": None, "opacity": 0.35}
        ),
        "blocks": [],
    }
    bg = out["background"]
    bg["image"] = str(bg.get("image")) if bg.get("image") else None
    try:
        bg["opacity"] = max(0.0, min(1.0, float(bg.get("opacity", 0.35))))
    except (TypeError, ValueError):
        bg["opacity"] = 0.35
    allowed = {
        "issuer", "doc_meta", "client", "vehicle", "lines",
        "totals", "notes", "footer", "logo",
    }
    for b in layout.get("blocks", []):
        if not isinstance(b, dict):
            continue
        btype = str(b.get("type") or "")
        if btype not in allowed:
            continue
        clean = {
            "id": str(b.get("id") or btype)[:40],
            "type": btype,
            "x": round(float(b.get("x", 15)), 2),
            "y": round(float(b.get("y", 15)), 2),
            "w": round(float(b.get("w", 50)), 2),
            "h": round(float(b.get("h", 20)), 2),
            "font_size": round(float(b.get("font_size", 11)), 1),
            "align": (
                str(b.get("align") or "left")
                if str(b.get("align") or "left") in {"left", "center", "right"}
                else "left"
            ),
            "bold": bool(b.get("bold", False)),
            "color": str(b.get("color") or "#1a1d22")[:9],
            "visible": True if btype in MANDATORY_BLOCKS else b.get("visible") is not False,
        }
        if btype == "lines":
            for key, default in (
                ("col_qty", 18),
                ("col_price", 28),
                ("col_total", 28),
                ("row_pad", 2),
            ):
                try:
                    clean[key] = round(float(b.get(key, default)), 1)
                except (TypeError, ValueError):
                    clean[key] = default
        if btype == "logo":
            img = b.get("image")
            if not img:
                # preserve existing logo image if client didn't send it
                try:
                    existing = load_layout()
                    for eb in existing.get("blocks", []):
                        if eb.get("type") == "logo" and eb.get("image"):
                            img = eb.get("image")
                            break
                    if not img:
                        img = (existing.get("logo") or {}).get("image")
                except Exception:
                    img = None
            if img:
                clean["image"] = str(img)[:120]
        out["blocks"].append(clean)
    return out


@router.get("/ajustes", response_class=HTMLResponse)
def ajustes_page(request: Request):
    issuer = settings_service.get_issuer()
    backup = settings_service.get_backup_settings()
    backups = backup_service.list_backups()[:5]
    return templates.TemplateResponse(
        request,
        "ajustes.html",
        {
            "active_nav": "ajustes",
            "issuer": issuer,
            "backup": backup,
            "backups": backups,
            "msg": request.query_params.get("msg"),
            "error": request.query_params.get("error"),
        },
    )


@router.post("/ajustes")
async def ajustes_guardar(request: Request):
    form = await request.form()
    settings_service.save_issuer({
        "name": str(form.get("name") or ""),
        "tax_id": str(form.get("tax_id") or ""),
        "address": str(form.get("address") or ""),
        "phone": str(form.get("phone") or ""),
        "email": str(form.get("email") or ""),
    })
    return RedirectResponse("/ajustes?msg=Ajustes+guardados", status_code=303)


@router.post("/ajustes/backup")
async def ajustes_backup_guardar(request: Request):
    form = await request.form()
    settings_service.save_backup_settings(
        directory=str(form.get("backup_directory") or ""),
        keep=str(form.get("backup_keep") or "14"),
    )
    return RedirectResponse("/ajustes?msg=Configuración+de+copias+guardada", status_code=303)


@router.post("/ajustes/backup/run")
def ajustes_backup_run():
    try:
        backup_service.create_backup(auto=False)
    except Exception as exc:
        return RedirectResponse(f"/ajustes?error={exc}", status_code=303)
    return RedirectResponse("/ajustes?msg=Copia+de+seguridad+creada", status_code=303)


@router.get("/ajustes/plantilla", response_class=HTMLResponse)
def plantilla_page(request: Request):
    layout = load_layout()
    return templates.TemplateResponse(
        request,
        "ajustes_plantilla.html",
        {
            "active_nav": "ajustes",
            "layout_json": json.dumps(layout, ensure_ascii=False),
            "msg": request.query_params.get("msg"),
            "error": request.query_params.get("error"),
        },
    )


@router.get("/ajustes/plantilla/layout")
def plantilla_layout():
    return JSONResponse(load_layout())


@router.post("/ajustes/plantilla/layout")
async def plantilla_layout_save(request: Request):
    try:
        payload = await request.json()
    except Exception:
        return JSONResponse({"ok": False, "error": "JSON no válido."}, status_code=400)
    layout = _clean_layout(payload if isinstance(payload, dict) else {})
    errors = _validate_layout(layout)
    if errors:
        return JSONResponse({"ok": False, "error": " ".join(errors)}, status_code=400)
    save_layout(layout)
    return JSONResponse({"ok": True})


@router.post("/ajustes/plantilla/restaurar")
def plantilla_restore():
    settings = get_settings()
    prev = Path(settings.data_dir) / "templates" / "document_layout.previous.json"
    curr = Path(settings.data_dir) / "templates" / "document_layout.json"
    if not prev.is_file():
        return RedirectResponse("/ajustes/plantilla?error=No+hay+versión+anterior", status_code=303)
    curr.write_text(prev.read_text(encoding="utf-8"), encoding="utf-8")
    return RedirectResponse("/ajustes/plantilla?msg=Plantilla+anterior+restaurada", status_code=303)


@router.post("/ajustes/plantilla/guia")
async def plantilla_guia_upload(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_GUIDE_TYPES:
        return JSONResponse(
            {"ok": False, "error": "Usa JPG, PNG o WebP. Si es PDF, expórtalo a imagen."},
            status_code=400,
        )
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        return JSONResponse({"ok": False, "error": "El archivo supera 10 MB."}, status_code=400)
    settings = get_settings()
    settings.ensure_data_dirs()
    ext = ALLOWED_GUIDE_TYPES[file.content_type]
    try:
        img = Image.open(io.BytesIO(data))
        img.load()
    except (UnidentifiedImageError, OSError):
        return JSONResponse({"ok": False, "error": "La imagen no se pudo leer."}, status_code=400)
    img = img.convert("RGB")
    img.thumbnail((2480, 3508), Image.LANCZOS)
    name = f"guide.{ext}"
    out = Path(settings.data_dir) / "templates" / name
    fmt = "JPEG" if ext == "jpg" else ext.upper()
    img.save(out, format=fmt, quality=90 if fmt == "JPEG" else None)
    layout = load_layout()
    bg = layout.setdefault("background", {})
    bg["image"] = name
    layout["background"] = bg
    save_layout(layout)
    return JSONResponse({"ok": True, "image": name})


@router.get("/ajustes/plantilla/guia")
def plantilla_guia():
    layout = load_layout()
    image = (layout.get("background") or {}).get("image")
    if not image:
        return Response(status_code=404)
    import os
    settings = get_settings()
    base = Path(settings.data_dir) / "templates"
    name = str(image)
    if not name or "/" in name or "\\" in name or ".." in name:
        return Response(status_code=404)
    candidate = base / name
    norm = os.path.normcase(os.path.normpath(str(candidate)))
    norm_base = os.path.normcase(os.path.normpath(str(base)))
    if not norm.startswith(norm_base + os.sep):
        return Response(status_code=404)
    img_path = candidate if candidate.is_file() else candidate.resolve()
    if not img_path.is_file():
        return Response(status_code=404)
    suffix = img_path.suffix.lower()
    mime = "image/jpeg" if suffix in {".jpg", ".jpeg"} else f"image/{suffix.lstrip('.')}"
    return Response(content=img_path.read_bytes(), media_type=mime)


@router.get("/ajustes/plantilla/preview", response_class=HTMLResponse)
def plantilla_preview(kind: str = "invoice"):
    allowed = {"invoice", "quote", "no_vat", "invoice_many", "quote_many"}
    kind = kind if kind in allowed else "invoice"
    doc = _sample_doc(kind)
    return HTMLResponse(render_document_html(doc, show_background=True))


@router.post("/ajustes/plantilla/logo")
async def plantilla_logo_upload(file: UploadFile = File(...)):
    if file.content_type not in ALLOWED_LOGO_TYPES:
        return JSONResponse(
            {"ok": False, "error": "Formato no válido. Usa PNG, JPG, WebP o SVG."},
            status_code=400,
        )
    data = await file.read()
    if len(data) > MAX_UPLOAD_BYTES:
        return JSONResponse({"ok": False, "error": "La imagen supera 10 MB."}, status_code=400)
    settings = get_settings()
    settings.ensure_data_dirs()
    ext = ALLOWED_LOGO_TYPES[file.content_type]
    name = f"logo.{ext}"
    out = Path(settings.data_dir) / "templates" / name
    if ext == "svg":
        try:
            safe = _sanitize_svg(data)
        except ValueError:
            return JSONResponse({"ok": False, "error": "SVG no válido."}, status_code=400)
        out.write_bytes(safe)
    else:
        try:
            img = Image.open(io.BytesIO(data))
            img.load()
        except (UnidentifiedImageError, OSError):
            return JSONResponse(
                {"ok": False, "error": "La imagen no se pudo leer."}, status_code=400
            )
        if ext == "jpg":
            img = img.convert("RGB")
        else:
            img = img.convert("RGBA")
        img.thumbnail((1200, 600), Image.LANCZOS)
        fmt = "JPEG" if ext == "jpg" else ext.upper()
        save_kwargs = {"format": fmt}
        if fmt == "JPEG":
            save_kwargs["quality"] = 90
        img.save(out, **save_kwargs)

    layout = load_layout()
    layout["logo"] = {"image": name}
    # ensure logo block exists
    if not any(b.get("type") == "logo" for b in layout.get("blocks", [])):
        layout.setdefault("blocks", []).insert(0, {
            "id": "logo", "type": "logo", "x": 15, "y": 2, "w": 30, "h": 10,
            "font_size": 10, "align": "left", "bold": False, "color": "#1a1d22",
            "visible": True, "image": name,
        })
    else:
        for b in layout["blocks"]:
            if b.get("type") == "logo":
                b["image"] = name
                b["visible"] = True
    save_layout(layout)
    return JSONResponse({"ok": True, "image": name})
