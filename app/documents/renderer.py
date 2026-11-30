from __future__ import annotations

from pathlib import Path

from playwright.async_api import async_playwright


async def render_pdf_bytes(html: str) -> bytes:
    async with async_playwright() as p:
        browser = await _launch_browser(p)
        try:
            page = await browser.new_page()
            await page.set_content(html, wait_until="load")
            return await page.pdf(
                format="A4",
                print_background=True,
                margin={"top": "0", "right": "0", "bottom": "0", "left": "0"},
            )
        finally:
            await browser.close()


async def render_pdf_to_file(html: str, output_path: Path) -> Path:
    output_path.parent.mkdir(parents=True, exist_ok=True)
    pdf_bytes = await render_pdf_bytes(html)
    output_path.write_bytes(pdf_bytes)
    return output_path


async def _launch_browser(p):
    try:
        return await p.chromium.launch(channel="msedge")
    except Exception:
        return await p.chromium.launch()
