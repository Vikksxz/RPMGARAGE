# Plan de modelos y fallbacks - RPMGARAGE

Configuración operativa para `opencode.json`. Los modelos listados son **gratuitos** (`cost = 0`) según el catálogo consultado al crear la configuración.

> Nota: el esquema actual de OpenCode no define un campo nativo de fallback automático en `opencode.json`. Esta tabla es un plan de contingencia: si un modelo llega a límite o no está disponible, cambiar el campo `model` del agente por el siguiente fallback.

## Asignación principal

| Agente | Modelo principal | Rol | Motivo |
|---|---|---|---|
| `build` | `opencode/deepseek-v4.1-flash-free#high` | Implementación principal | Código backend/servicios/migraciones/tests. |
| `plan` | `opencode/seaglass-alpha-free#high` | Planificación y análisis | Arquitectura, desglose técnico, riesgos y decisiones abiertas. |
| `explore` | `opencode/mimo-v2.6-flash-free` | Exploración rápida | Localización rápida de archivos, patrones y referencias. |
| `general` | `opencode/flint-40b-free#high` | Soporte multi-paso | Investigación transversal y tareas generales. |
| `domain-reviewer` | `opencode/beam-free#high` | Revisión de dominio (subagente) | Reglas críticas: dinero/IVA/numeración/inmutabilidad/matrículas/fotos/fechas/plantilla. Solo lectura. |
| `ui-reviewer` | `opencode/nemotron-3.5-super-vl-free#high` | Revisión visual/UI (subagente) | Mockups, capturas, plantilla/PDF y paridad preview/PDF. Solo lectura. |
| `docs-writer` | `openrouter/google/gemma-4-31b-it:free` | Documentación (subagente) | Redacción técnica y manuales en español. |
| `security-reviewer` | `opencode/deepseek-v4.1-flash-free#high` | Revisión de ciberseguridad (subagente) | Revisa superficie local, validación de entradas, subidas, secretos, consultas seguras y controles de sesión/Host. Solo lectura. |

## Fallbacks

| Agente | Fallback 1 | Fallback 2 | Fallback 3 |
|---|---|---|---|
| `build` | `nvidia/minimaxai/minimax-m3.1-flash` | `openrouter/nvidia/nemotron-3.5-lightning:free` | `opencode/big-pickle` |
| `plan` | `opencode/tidepool-alpha-free#high` | `opencode/flint-40b-free#high` | `opencode/beam-free#high` |
| `explore` | `nvidia/nvidia/nemotron-3.5-lightning-30b-a3b` | `openrouter/nvidia/nemotron-3.5-lightning:free` | `opencode/iceman-free` |
| `general` | `opencode/big-pickle` | `opencode/beam-free#high` | `nvidia/stepfun-ai/step-5-preview` |
| `domain-reviewer` | `opencode/big-pickle` | `openrouter/google/gemma-4-31b-it:free` | `opencode/iceman-free` |
| `ui-reviewer` | `nvidia/nvidia/nemotron-3.5-super-vl-120b-a12b` | `openrouter/nvidia/nemotron-3.5-super-vl:free` | `openrouter/google/gemma-4-26b-a4b-it:free` |
| `docs-writer` | `openrouter/google/gemma-4-26b-a4b-it:free` | `opencode/big-pickle` | `nvidia/z-ai/glm-5.3-flash` |
| `security-reviewer` | `opencode/big-pickle` | `nvidia/minimaxai/minimax-m3.1-flash` | `openrouter/nvidia/nemotron-3.5-lightning:free` |

## Cómo aplicar un fallback

1. Identificar el agente afectado en `opencode.json`.
2. Sustituir su campo `model` por el siguiente fallback disponible.
3. Guardar el archivo; OpenCode recarga la configuración en caliente.
4. Cuando el modelo principal vuelva a estar disponible, restaurarlo si se desea.

## Medidas base de seguridad (incorporar desde el esqueleto)

Checklist alineada con `AGENTS.md` y `RPMGARAGE.md`:

- **Red local únicamente**: servidor ligado a `127.0.0.1`; puerto local; comprobar cabecera `Host` y usar cookie de sesión aleatoria.
- **Sin dependencias externas en ejecución**: fuentes, iconos, JS/CSS y assets servidos desde `static/`; sin CDN, sin telemetría.
- **Secretos y datos reales**: nunca en el repo; usar `.env.example` sin valores sensibles; datos de cliente/fotos solo en carpeta de datos del usuario.
- **Validación de entrada**: Pydantic estricto en API/esquemas; sanear nombres de archivo y rutas; limitar tamaños y tipos permitidos.
- **Consultas seguras**: SQLAlchemy/consultas parametrizadas; sin concatenación SQL con entrada de usuario.
- **Subidas seguras**: validar tipo real y tamaño antes de procesar; reprocesar imágenes con Pillow; SVG saneado o convertido a PNG; nunca ejecutar contenido subido.
- **Datos y documentos**: BD/fotos/PDFs/plantillas fuera del ejecutable (`%LOCALAPPDATA%\RPMGARAGE\` por defecto); copias de seguridad locales.
- **Tests de seguridad mínimos**: path traversal, tipos/tamaños inválidos, límite de 20 fotos, acceso a recursos fuera de la carpeta de datos, validación de Host/sesión cuando aplique.

## Revisión periódica

- Comprobar disponibilidad con `/models` o con `tools.opencode.models`.
- Priorizar modelos gratuitos (`cost = 0`) y confirmar que el proveedor esté conectado en el proyecto.
- Actualizar esta tabla cuando cambien IDs, disponibilidad o límites de los proveedores.
