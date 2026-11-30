# D1 - Spike empaquetado PyInstaller + pywebview (Windows)

Fecha: 2026-11-30
Rama: `spike/packaging-pyinstaller`

## Objetivo

Validar empaquetado mínimo en Windows con PyInstaller + pywebview.

## Pruebas realizadas

| Área | Resultado | Notas |
|---|---|---|
| PyInstaller 6.22.3 (estable PyPI) | **OK** | Build onedir completado con `app/desktop.py`. |
| Datas incluidos | **OK** | `app/templates`, `app/static`, `migrations`, `alembic.ini`. |
| Tamaño onedir | **~195 MB** | Incluye Python, deps, Playwright paquete Python; pesado. |
| Arranque GUI | **No verificado** | No se lanzó la ventana pywebview en este entorno de agente; build completado sin error. |
| Datos usuario | **OK por diseño** | `config.py` usa `%LOCALAPPDATA%\RPMGARAGE` por defecto; fuera del ejecutable. |
| Playwright/Chromium | **Riesgo** | Playwright instalado como paquete, pero los binarios de navegador están en `%LOCALAPPDATA%\ms-playwright` y no se empaquetan. Para PDF en app instalada hay que definir `PLAYWRIGHT_BROWSERS_PATH` o estrategia de instalación de Chromium/Edge. |

## Artefactos

- Spec base: `packaging/RPMGARAGE.spec`.

## Recomendaciones

- Mantener **onedir** para depuración inicial; evaluar onefile después.
- `console=False` para release; `console=True` para depurar.
- Añadir hook/runtime para Playwright browsers o usar Edge del sistema (`channel="msedge"`) cuando esté disponible.
- Incluir test de humo del ejecutable empaquetado en máquina limpia/VM Windows.
- Añadir PyInstaller a dependencias de desarrollo cuando se cierre el flujo de empaquetado.

## No verificado

- Ejecución real de la ventana pywebview en máquina Windows limpia.
- Impresión/PDF desde ejecutable empaquetado.
- Instalador (MSI/NSIS/Inno Setup).
- Firma de código/SmartScreen.
