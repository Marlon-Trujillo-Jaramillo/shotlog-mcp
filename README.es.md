# shotlog-mcp

**Que tu asistente de IA tome las capturas de tu informe.**

Es un servidor [MCP](https://modelcontextprotocol.io) para macOS y Windows. Captura una ventana concreta, la guarda con un número consecutivo y una ficha (actividad, comando, resultado), y junta todo en un informe Markdown que puedes convertir a PDF.

Nació en un laboratorio de Sistemas Operativos donde cada paso tenía que respaldarse con una captura, trabajando a la vez en un Mac y en un portátil Windows. También sirve para evidencias de QA, tutoriales, runbooks y reportes de bugs.

[Read in English](README.md)

**Estado de versiones:** [0.1.1 está en PyPI](https://pypi.org/project/shotlog-mcp/) (captura en macOS). Este repositorio está en **0.2.0, todavía sin publicar en PyPI**: agrega la captura de ventanas en Windows (aún sin probar en un equipo Windows real), el escape de Markdown en los informes y más pruebas (38 tests). Mientras no se publique, instálalo desde el repositorio (ver [Instalación](#instalación)).

![demo](docs/demo.gif)

## Herramientas

| Herramienta | Qué hace |
|---|---|
| `list_windows` | Lista las ventanas visibles. |
| `save_screenshot` | Captura **una** ventana, elegida por app o título (si no indicas nada, la que está al frente), y la guarda como `001_nombre.png` con su ficha. |
| `update_caption` | Completa o corrige la ficha después. |
| `list_screenshots` | Muestra el registro en orden. |
| `pull_remote_screenshots` | Trae por SCP las capturas nuevas de otro equipo (por ejemplo `Imágenes\Capturas` en Windows) y las numera en la misma serie. |
| `export_report` | Genera `report.md` con todas las capturas y sus fichas, en orden. |

Luego solo pides: *"Ejecuta `ssh -V` en la terminal, toma una captura y ponle como ficha el paso 3."*

## Instalación

Necesitas macOS o Windows 10/11, Python 3.11+ y [uv](https://docs.astral.sh/uv/).

```bash
claude mcp add shotlog -- uvx shotlog-mcp
```

Para usar lo último del repositorio (0.2.0, sin publicar):

```bash
claude mcp add shotlog -- uvx --from git+https://github.com/Marlon-Trujillo-Jaramillo/shotlog-mcp shotlog-mcp
```

El soporte de Windows es de la 0.2.0 y solo se ha probado con un backend simulado en CI, no en un equipo Windows real.

Para la primera captura hay que dar el permiso de **Grabación de pantalla** a la app que ejecuta el servidor: *Ajustes del Sistema → Privacidad y seguridad → Grabación de pantalla*.

La carpeta de destino se cambia con `SHOTLOG_DIR` (por defecto es `~/shotlog`).

Para pasar el informe a PDF: `pandoc report.md -o report.pdf`

## Licencia

MIT
