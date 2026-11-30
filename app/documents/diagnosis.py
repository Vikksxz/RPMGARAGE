from __future__ import annotations

import base64
import html
from functools import lru_cache
from pathlib import Path

from app.documents.renderer import render_pdf_to_file
from app.models.diagnostic_report import DiagnosticReport
from app.utils.plates import format_plate


def _esc(value: str | None) -> str:
    return html.escape(value or "", quote=True)


def _photo_data_uri(path_str: str) -> str | None:
    path = Path(path_str)
    if not path.is_file():
        return None
    data = base64.b64encode(path.read_bytes()).decode("ascii")
    return f"data:image/jpeg;base64,{data}"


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


def build_diagnosis_html(report: DiagnosticReport) -> str:
    vehicle = report.vehicle
    client = vehicle.client if vehicle else None
    plate = format_plate(vehicle.plate) if vehicle else ""
    created = report.created_at.strftime("%d/%m/%Y %H:%M")
    photos_html = []
    for photo in report.photos:
        uri = _photo_data_uri(photo.file_path)
        if not uri:
            continue
        caption = _esc(photo.caption) or f"Foto {photo.position}"
        photos_html.append(
            '<div class="photo">'
            f'<img src="{uri}" alt="{caption}">'
            f'<div class="cap">{caption}</div></div>'
        )
    photos_block = (
        '<div class="photos">' + "".join(photos_html) + "</div>"
        if photos_html
        else '<p class="muted">Sin fotos adjuntas.</p>'
    )

    fonts_css = _embedded_fonts_css()
    return f"""<!doctype html>
<html lang="es"><head><meta charset="utf-8">
<style>
{fonts_css}
  @page {{ size: A4; margin: 0; }}
  body {{ margin:0; font-family: Inter, Arial, sans-serif; color:#1a1d22; font-size:12px; }}
  .page {{ padding: 15mm; }}
  .header {{ display:flex; justify-content:space-between; border-bottom:2px solid #E8640A;
    padding-bottom:8mm; margin-bottom:8mm; }}
  h1 {{ margin:0; font-size:24px; letter-spacing:.03em;
    font-family:"Barlow Condensed",sans-serif; }}
  .muted {{ color:#666; }}
  .plate {{ display:inline-block; border:2px solid #1a1d22; border-radius:4px;
    padding:2px 8px; font-weight:700; font-size:14px; font-family:"Barlow Condensed",sans-serif; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:4mm; margin-bottom:8mm; }}
  .box {{ border:1px solid #ddd; border-radius:4px; padding:4mm; }}
  .label {{ font-size:10px; color:#666; text-transform:uppercase; margin-bottom:1mm;
    font-family:"Barlow Condensed",sans-serif; font-weight:600; letter-spacing:.04em; }}
  .section {{ margin-bottom:6mm; }}
  .section h2 {{ font-size:13px; margin:0 0 2mm 0; text-transform:uppercase; color:#333;
    font-family:"Barlow Condensed",sans-serif; letter-spacing:.04em; }}
  .text {{ white-space:pre-wrap; border:1px solid #eee; padding:3mm; border-radius:4px;
    min-height:10mm; }}
  .photos {{ display:grid; grid-template-columns:repeat(3, 1fr); gap:4mm; }}
  .photo {{ border:1px solid #ddd; border-radius:4px; overflow:hidden; }}
  .photo img {{ width:100%; height:45mm; object-fit:cover; display:block; }}
  .cap {{ font-size:10px; padding:2mm; color:#444; }}
  .footer {{ margin-top:10mm; border-top:1px solid #ddd; padding-top:4mm; font-size:10px;
    color:#666; display:flex; justify-content:space-between; }}
</style></head>
<body><div class="page">
  <div class="header">
    <div><h1>RPMGARAGE</h1><div class="muted">Reporte de diagnóstico inicial</div></div>
    <div style="text-align:right"><div class="muted">Fecha</div><div>{_esc(created)}</div></div>
  </div>
  <div class="grid">
    <div class="box"><div class="label">Cliente</div>
      <div>{_esc(client.full_name if client else "")}</div>
      <div class="muted">{_esc(client.phone if client else "")}</div></div>
    <div class="box"><div class="label">Vehículo</div>
      <div><span class="plate">{_esc(plate)}</span></div>
      <div>{_esc(vehicle.make_model if vehicle else "")}</div></div>
  </div>
  <div class="section"><h2>Motivo de entrada</h2>
    <div class="text">{_esc(report.entry_reason)}</div></div>
  <div class="section"><h2>Diagnóstico del técnico</h2>
    <div class="text">{_esc(report.findings)}</div></div>
  <div class="section"><h2>Trabajos recomendados</h2>
    <div class="text">{_esc(report.recommended_work)}</div></div>
  <div class="section"><h2>Observaciones para el cliente</h2>
    <div class="text">{_esc(report.customer_notes)}</div></div>
  <div class="section"><h2>Fotos</h2>{photos_block}</div>
  <div class="footer">
    <div>RPMGARAGE · Diagnóstico #{report.id}</div><div>{_esc(plate)}</div>
  </div>
</div></body></html>"""


async def generate_diagnosis_pdf(report: DiagnosticReport, output_path: Path) -> Path:
    html_content = build_diagnosis_html(report)
    return await render_pdf_to_file(html_content, output_path)
