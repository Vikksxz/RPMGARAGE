# D2 - Spike motor PDF en Windows

Fecha: 2026-11-30
Rama: `spike/pdf-engine`

## Objetivo

Validar el motor para generar PDF desde HTML con posicionamiento absoluto en mm y fotos, en Windows.

## Pruebas realizadas

| Opción | Resultado | Notas |
|---|---|---|
| Playwright + Edge (`channel=msedge`) | No probado: Edge browser no encontrado | En este entorno solo existe WebView2 runtime (`msedgewebview2.exe`), que no sirve como browser para Playwright. |
| Playwright + Chromium (gestionado por Playwright) | **OK** | Generó PDF A4 con `@page{size:A4;margin:0}`, caja absoluta en mm e imagen embebida. PDF de prueba ~40 KB. |
| WeasyPrint | No probado en este entorno | Requiere dependencias GTK en Windows; históricamente frágil para despliegue de escritorio. |

## Recomendación

- **Motor principal**: Playwright (`page.pdf()`), HTML/CSS con mm absolutos.
- **Ejecución preferida**: `channel="msedge"` si Edge está instalado; fallback a Chromium gestionado por Playwright (`playwright install chromium`) en desarrollo/entornos sin Edge.
- **Empaquetado**: decidir en D1/PyInstaller si se empaqueta Chromium o se exige Edge. Chromium aumenta tamaño; Edge reduce tamaño pero añade dependencia del sistema.

## Implicaciones

- Añadir dependencia `playwright` (aprobación requerida antes de incorporarla a `pyproject.toml`).
- El renderizador de plantilla (HTML mm → PDF) puede ser un servicio único usado por diagnóstico, presupuesto y factura.
- Para paridad visual editor/PDF, usar el mismo HTML/CSS y la misma configuración de página.

## No verificado

- Impresión con fuentes WOFF2 locales reales del proyecto.
- Comportamiento en máquina limpia solo con WebView2/Edge estándar.
- Tamaño/tiempo de arranque con Chromium empaquetado en PyInstaller.
