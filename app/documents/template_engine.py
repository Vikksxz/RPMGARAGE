from __future__ import annotations

import base64
import html
import json
from functools import lru_cache
from pathlib import Path
from typing import Any

from app.config import get_settings
from app.services import settings_service

DEFAULT_LAYOUT_PATH = Path(__file__).with_name("default_layout.json")


def _esc(value: str | None) -> str:
    return html.escape(value or "", quote=True)


@lru_cache(maxsize=1)
def _embedded_fonts_css() -> str:
    fonts_dir = Path(__file__).resolve().parents[1] / "static" / "fonts"
    css_path = fonts_dir / "fonts.css"
    if not css_path.is_file():
        return ""
    css = css_path.read_text(encoding="utf-8")
    for p in fonts_dir.glob("*.woff2"):
        b64 = base64.b64encode(p.read_bytes()).decode("ascii")
        css = css.replace(f"/static/fonts/{p.name}", f"data:font/woff2;base64,{b64}")
    return css


def layout_path() -> Path:
    settings = get_settings()
    settings.ensure_data_dirs()
    return Path(settings.data_dir) / "templates" / "document_layout.json"


def load_layout() -> dict[str, Any]:
    candidate = layout_path()
    path = candidate if candidate.is_file() else DEFAULT_LAYOUT_PATH
    return json.loads(path.read_text(encoding="utf-8"))


def save_layout(layout: dict[str, Any]) -> Path:
    path = layout_path()
    previous = path.with_name("document_layout.previous.json")
    if path.is_file():
        previous.write_text(path.read_text(encoding="utf-8"), encoding="utf-8")
    path.write_text(json.dumps(layout, ensure_ascii=False, indent=2), encoding="utf-8")
    return path


def _safe_template_path(name: str) -> Path | None:
    import os

    name = str(name).strip()
    if not name or "/" in name or "\\" in name or ".." in name:
        return None
    settings = get_settings()
    base = Path(settings.data_dir) / "templates"
    candidate = base / name
    norm = os.path.normcase(os.path.normpath(str(candidate)))
    norm_base = os.path.normcase(os.path.normpath(str(base)))
    if not norm.startswith(norm_base + os.sep):
        return None
    if candidate.is_file():
        return candidate
    resolved = candidate.resolve()
    return resolved if resolved.is_file() else None


def _background(layout: dict[str, Any], *, show_background: bool) -> tuple[str, str]:
    if not show_background:
        return "", ""
    bg = layout.get("background") or {}
    image = bg.get("image")
    if not image:
        return "", ""
    img_path = _safe_template_path(str(image))
    if not img_path:
        return "", ""
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    suffix = img_path.suffix.lower().lstrip(".") or "png"
    mime = "jpeg" if suffix in {"jpg", "jpeg"} else suffix
    opacity = float(bg.get("opacity", 0.35))
    css = (
        ".bg-guide{position:absolute;inset:0;width:210mm;height:297mm;object-fit:fill;"
        f"opacity:{opacity};z-index:0;pointer-events:none;" + "}"
    )
    tag = f'<img class="bg-guide" src="data:image/{mime};base64,{b64}" alt="">'
    return css, tag


def _block_style(block: dict[str, Any]) -> str:
    x = float(block.get("x", 15))
    y = float(block.get("y", 15))
    w = float(block.get("w", 180))
    h = float(block.get("h", 20))
    fs = float(block.get("font_size", 11))
    align = block.get("align", "left")
    color = str(block.get("color") or "#1a1d22")
    weight = "700" if block.get("bold") else "400"
    color = "".join(ch for ch in color if ch in "#0123456789abcdefABCDEF") or "#1a1d22"
    return (
        f"position:absolute;left:{x}mm;top:{y}mm;width:{w}mm;min-height:{h}mm;"
        f"font-size:{fs}px;text-align:{align};color:{color};font-weight:{weight};"
    )


def _render_issuer(block: dict[str, Any], doc: dict[str, Any]) -> str:
    issuer = settings_service.get_issuer()
    name = doc.get("issuer_name") or issuer.get("name") or "RPMGARAGE"
    tax_id = issuer.get("tax_id") or ""
    address = issuer.get("address") or ""
    contact = " · ".join([p for p in [issuer.get("phone"), issuer.get("email")] if p])
    lines = [f'<div class="issuer-name">{_esc(name)}</div>']
    lines.append(f'<div class="muted">{_esc(doc.get("doc_title", ""))}</div>')
    if tax_id:
        lines.append(f'<div class="muted">{_esc(tax_id)}</div>')
    if address:
        lines.append(f'<div class="muted">{_esc(address)}</div>')
    if contact:
        lines.append(f'<div class="muted">{_esc(contact)}</div>')
    return f'<div class="block" style="{_block_style(block)}">{"".join(lines)}</div>'


def _render_doc_meta(block: dict[str, Any], doc: dict[str, Any]) -> str:
    extra = ""
    if doc.get("valid_until"):
        extra += f'<div class="muted">Válido hasta: {_esc(doc["valid_until"])}</div>'
    if doc.get("rectifies"):
        extra += f'<div class="muted">Rectifica: {_esc(doc["rectifies"])}</div>'
    return (
        f'<div class="block" style="{_block_style(block)}">'
        f'<div class="doc-number">{_esc(doc.get("number", ""))}</div>'
        f'<div class="muted">Fecha: {_esc(doc.get("date", "—"))}</div>'
        f"{extra}</div>"
    )


def _render_client(block: dict[str, Any], doc: dict[str, Any]) -> str:
    return (
        f'<div class="block box" style="{_block_style(block)}">'
        f'<div class="label">Cliente</div>'
        f'<div>{_esc(doc.get("client_name", ""))}</div>'
        f'<div class="muted">{_esc(doc.get("client_phone", ""))}</div>'
        "</div>"
    )


def _render_vehicle(block: dict[str, Any], doc: dict[str, Any]) -> str:
    return (
        f'<div class="block box" style="{_block_style(block)}">'
        f'<div class="label">Vehículo</div>'
        f'<div><span class="plate">{_esc(doc.get("vehicle_plate", ""))}</span></div>'
        f'<div>{_esc(doc.get("vehicle_model", ""))}</div>'
        "</div>"
    )


def _lines_rows_html(doc: dict[str, Any]) -> list[str]:
    rows = []
    for line in doc.get("lines", []):
        rows.append(
            "<tr>"
            f"<td>{_esc(line.get('concept'))}</td>"
            f'<td class="num">{line.get("quantity", "")}</td>'
            f'<td class="num">{_esc(line.get("unit_price"))}</td>'
            f'<td class="num">{_esc(line.get("total"))}</td>'
            "</tr>"
        )
    return rows


def _render_lines_table(block: dict[str, Any], rows_html: str) -> str:
    body = rows_html or '<tr><td colspan="4" class="muted">Sin líneas.</td></tr>'
    qty = float(block.get("col_qty", 18))
    price = float(block.get("col_price", 28))
    total = float(block.get("col_total", 28))
    row_pad = max(1.0, float(block.get("row_pad", 2)))
    cols = (
        f'<col style="width:auto"><col style="width:{qty}mm">'
        f'<col style="width:{price}mm"><col style="width:{total}mm">'
    )
    return (
        f'<div class="block" style="{_block_style(block)}">'
        f'<table class="lines" style="--row-pad:{row_pad}mm"><colgroup>{cols}</colgroup><thead><tr>'
        '<th>Concepto</th><th class="num">Cant.</th>'
        '<th class="num">Precio unit.</th><th class="num">Total</th>'
        f"</tr></thead><tbody>{body}</tbody></table></div>"
    )


def _split_line_rows(block: dict[str, Any], rows: list[str]) -> list[list[str]]:
    # conservative estimate: header + row heights in mm (heuristic; long concepts may wrap)
    h = max(20.0, float(block.get("h", 100)))
    row_pad = max(1.0, float(block.get("row_pad", 2)))
    row_h = max(7.0, float(block.get("font_size", 10)) * 0.45 + (row_pad * 2) + 2.0)
    first_capacity = max(1, int((h - 10.0) // row_h))
    cont_capacity = max(1, int((270.0 - float(block.get("y", 15)) - 10.0) // row_h))
    if len(rows) <= first_capacity:
        return [rows]
    chunks = [rows[:first_capacity]]
    rest = rows[first_capacity:]
    while rest:
        chunks.append(rest[:cont_capacity])
        rest = rest[cont_capacity:]
    return chunks


def _render_totals(block: dict[str, Any], doc: dict[str, Any]) -> str:
    reason = ""
    if doc.get("vat_reason"):
        reason = (
            f'<div class="reason"><span class="label">Motivo exención IVA</span>'
            f'<div>{_esc(doc["vat_reason"])}</div></div>'
        )
    return (
        f'<div class="block" style="{_block_style(block)}">'
        '<table class="totals">'
        f'<tr><td>Base imponible</td><td class="num">{_esc(doc.get("subtotal", ""))}</td></tr>'
        f'<tr><td>IVA ({_esc(doc.get("vat_label", ""))})</td>'
        f'<td class="num">{_esc(doc.get("vat", ""))}</td></tr>'
        f'<tr class="grand"><td>Total</td><td class="num">{_esc(doc.get("total", ""))}</td></tr>'
        f"</table>{reason}</div>"
    )


def _render_notes(block: dict[str, Any], doc: dict[str, Any]) -> str:
    notes = _esc(doc.get("notes") or "") or "&nbsp;"
    return (
        f'<div class="block" style="{_block_style(block)}">'
        f'<div class="label">Notas</div><div class="notes">{notes}</div></div>'
    )


def _render_footer(block: dict[str, Any], doc: dict[str, Any]) -> str:
    return (
        f'<div class="block footer" style="{_block_style(block)}">'
        f'<div>RPMGARAGE · {_esc(doc.get("number", ""))}</div>'
        f'<div>{_esc(doc.get("vehicle_plate", ""))}</div></div>'
    )


def _render_logo(block: dict[str, Any], doc: dict[str, Any]) -> str:
    logo = str(block.get("image") or (load_layout().get("logo") or {}).get("image") or "").strip()
    if not logo:
        return ""
    img_path = _safe_template_path(logo)
    if not img_path:
        return ""
    b64 = base64.b64encode(img_path.read_bytes()).decode("ascii")
    suffix = img_path.suffix.lower().lstrip(".") or "png"
    mime = "svg+xml" if suffix == "svg" else ("jpeg" if suffix in {"jpg", "jpeg"} else suffix)
    return (
        f'<div class="block" style="{_block_style(block)}">'
        f'<img src="data:image/{mime};base64,{b64}" alt="Logo" '
        'style="max-width:100%;max-height:100%;object-fit:contain;"></div>'
    )


_RENDERERS = {
    "issuer": _render_issuer,
    "header": _render_issuer,
    "doc_meta": _render_doc_meta,
    "client": _render_client,
    "vehicle": _render_vehicle,
    "totals": _render_totals,
    "notes": _render_notes,
    "footer": _render_footer,
    "logo": _render_logo,
}


def render_document_html(
    doc: dict[str, Any], layout: dict[str, Any] | None = None, *, show_background: bool = False
) -> str:
    layout = layout or load_layout()
    bg_css, bg_tag = _background(layout, show_background=show_background)
    blocks = [b for b in layout.get("blocks", []) if b.get("visible") is not False]
    lines_block = next((b for b in blocks if b.get("type") == "lines"), None)
    chunks = _split_line_rows(lines_block, _lines_rows_html(doc)) if lines_block else [[]]
    last = len(chunks) - 1
    pages: list[str] = []
    for i, chunk in enumerate(chunks):
        parts: list[str] = []
        for block in blocks:
            btype = str(block.get("type"))
            if btype == "lines":
                parts.append(_render_lines_table(block, "".join(chunk)))
                continue
            if btype in {"totals", "notes", "footer"}:
                if i == last:
                    renderer = _RENDERERS.get(btype)
                    if renderer:
                        parts.append(renderer(block, doc))
                continue
            if i == 0:
                renderer = _RENDERERS.get(btype)
                if renderer:
                    parts.append(renderer(block, doc))
        pages.append(f'<div class="page">{bg_tag}{"".join(parts)}</div>')
    fonts_css = _embedded_fonts_css()
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<style>
{fonts_css}
  @page {{ size: A4; margin: 0; }}
  * {{ box-sizing: border-box; }}
  body {{ margin:0; font-family: Inter, Arial, sans-serif; color:#1a1d22; font-size:12px; }}
  .page {{ position:relative; width:210mm; height:297mm; overflow:hidden;
    page-break-after: always; }}
  .page:last-child {{ page-break-after: auto; }}
  .block {{ z-index:1; }}
  {bg_css}
  .issuer-name {{ font-family:"Barlow Condensed",sans-serif; font-size:24px; font-weight:700;
    letter-spacing:.03em; }}
  .doc-number {{ font-family:"Barlow Condensed",sans-serif; font-size:16px; font-weight:700; }}
  .muted {{ color:#666; }}
  .label {{ font-size:10px; color:#666; text-transform:uppercase; margin-bottom:1mm;
    font-family:"Barlow Condensed",sans-serif; font-weight:600; letter-spacing:.04em; }}
  .box {{ border:1px solid #ddd; border-radius:4px; padding:3mm;
    background:rgba(255,255,255,0.85); }}
  .plate {{ display:inline-block; border:2px solid #1a1d22; border-radius:4px; padding:2px 8px;
    font-weight:700; font-size:14px; font-family:"Barlow Condensed",sans-serif; }}
  table.lines {{ width:100%; border-collapse:collapse; }}
  table.lines th, table.lines td {{ border-bottom:1px solid #ddd; padding:var(--row-pad,2mm) 2mm;
    text-align:left; vertical-align:top; }}
  table.lines th {{ font-size:10px; text-transform:uppercase; color:#555;
    font-family:"Barlow Condensed",sans-serif; letter-spacing:.04em; }}
  .num {{ text-align:right; font-variant-numeric: tabular-nums; white-space:nowrap; }}
  table.totals {{ width:100%; border-collapse:collapse; }}
  table.totals td {{ border:none; padding:1mm 0; }}
  table.totals .grand td {{ border-top:2px solid #1a1d22; padding-top:2mm; font-size:14px;
    font-weight:700; }}
  .notes {{ white-space:pre-wrap; min-height:8mm; border:1px solid #eee; padding:2mm;
    border-radius:4px; background:rgba(255,255,255,0.85); }}
  .reason {{ margin-top:2mm; border:1px solid #f0d9c8; background:#fff8f3; padding:2mm;
    border-radius:4px; font-size:10px; }}
  .footer {{ display:flex; justify-content:space-between; border-top:1px solid #ddd;
    padding-top:2mm; font-size:10px; color:#666; }}
</style></head>
<body>{''.join(pages)}</body></html>"""
