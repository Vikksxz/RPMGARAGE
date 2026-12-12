from __future__ import annotations

import base64
import html
from functools import lru_cache
from pathlib import Path

from app.documents.renderer import render_pdf_to_file
from app.models.quote import Quote
from app.utils.money import cents_to_euros
from app.utils.plates import format_plate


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


def build_quote_html(quote: Quote) -> str:
    vehicle = quote.vehicle
    client = quote.client
    plate = format_plate(vehicle.plate) if vehicle else ""
    issue = quote.issue_date.strftime("%d/%m/%Y") if quote.issue_date else "—"
    valid = quote.valid_until.strftime("%d/%m/%Y") if quote.valid_until else "—"
    number = quote.number or f"Borrador #{quote.id}"

    rows = []
    for line in sorted(quote.lines, key=lambda item: item.position):
        rows.append(
            "<tr>"
            f"<td>{_esc(line.concept)}</td>"
            f'<td class="num">{line.quantity}</td>'
            f'<td class="num">{_esc(cents_to_euros(line.unit_price_cents))}</td>'
            f'<td class="num">{_esc(cents_to_euros(line.line_total_cents))}</td>'
            "</tr>"
        )
    rows_html = "".join(rows) or '<tr><td colspan="4" class="muted">Sin líneas.</td></tr>'

    vat_label = f"Sí ({quote.vat_rate}%)" if quote.with_vat else "No"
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
    padding:2px 8px; font-weight:700; font-size:14px;
    font-family:"Barlow Condensed",sans-serif; }}
  .grid {{ display:grid; grid-template-columns:1fr 1fr; gap:4mm; margin-bottom:8mm; }}
  .box {{ border:1px solid #ddd; border-radius:4px; padding:4mm; }}
  .label {{ font-size:10px; color:#666; text-transform:uppercase; margin-bottom:1mm;
    font-family:"Barlow Condensed",sans-serif; font-weight:600; letter-spacing:.04em; }}
  table {{ width:100%; border-collapse:collapse; margin-bottom:6mm; }}
  th, td {{ border-bottom:1px solid #ddd; padding:2.5mm 2mm; text-align:left;
    vertical-align:top; }}
  th {{ font-size:10px; text-transform:uppercase; color:#555;
    font-family:"Barlow Condensed",sans-serif; letter-spacing:.04em; }}
  .num {{ text-align:right; font-variant-numeric: tabular-nums; white-space:nowrap; }}
  .totals {{ width:70mm; margin-left:auto; }}
  .totals td {{ border:none; padding:1.5mm 0; }}
  .totals .grand td {{ border-top:2px solid #1a1d22; padding-top:2mm; font-size:14px;
    font-weight:700; }}
  .notes {{ margin-top:6mm; border:1px solid #eee; padding:3mm; border-radius:4px;
    white-space:pre-wrap; min-height:8mm; }}
  .footer {{ margin-top:10mm; border-top:1px solid #ddd; padding-top:4mm; font-size:10px;
    color:#666; display:flex; justify-content:space-between; }}
</style></head>
<body><div class="page">
  <div class="header">
    <div><h1>RPMGARAGE</h1><div class="muted">Presupuesto</div></div>
    <div style="text-align:right">
      <div style="font-size:16px; font-weight:700; font-family:'Barlow Condensed',sans-serif;">
        {_esc(number)}
      </div>
      <div class="muted">Fecha: {_esc(issue)}</div>
      <div class="muted">Válido hasta: {_esc(valid)}</div>
    </div>
  </div>
  <div class="grid">
    <div class="box"><div class="label">Cliente</div>
      <div>{_esc(client.full_name if client else "")}</div>
      <div class="muted">{_esc(client.phone if client else "")}</div></div>
    <div class="box"><div class="label">Vehículo</div>
      <div><span class="plate">{_esc(plate)}</span></div>
      <div>{_esc(vehicle.make_model if vehicle else "")}</div></div>
  </div>
  <table>
    <thead><tr>
      <th>Concepto</th><th class="num">Cant.</th>
      <th class="num">Precio unit.</th><th class="num">Total</th>
    </tr></thead>
    <tbody>{rows_html}</tbody>
  </table>
  <table class="totals">
    <tr><td>Base imponible</td>
      <td class="num">{_esc(cents_to_euros(quote.subtotal_cents))}</td></tr>
    <tr><td>IVA ({_esc(vat_label)})</td>
      <td class="num">{_esc(cents_to_euros(quote.vat_cents))}</td></tr>
    <tr class="grand"><td>Total</td>
      <td class="num">{_esc(cents_to_euros(quote.total_cents))}</td></tr>
  </table>
  <div class="label">Notas</div>
  <div class="notes">{_esc(quote.notes) or "&nbsp;"}</div>
  <div class="footer">
    <div>RPMGARAGE · {_esc(number)}</div><div>{_esc(plate)}</div>
  </div>
</div></body></html>"""


async def generate_quote_pdf(quote: Quote, output_path: Path) -> Path:
    return await render_pdf_to_file(build_quote_html(quote), output_path)
