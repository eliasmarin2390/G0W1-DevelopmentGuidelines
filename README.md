# GOW1 Interactive Live Controller

Proyecto en desarrollo para explorar el control interactivo de **God of War (PS2)** durante una sesión de emulación en **PCSX2 Qt**. La meta es recibir eventos en tiempo real, inicialmente con una futura integración con TikTok LIVE, y traducirlos en acciones dentro del juego mediante la interfaz **PINE** de PCSX2.

> **Estado:** etapa inicial de configuración. Este repositorio todavía no contiene una aplicación ejecutable ni integraciones funcionales con PCSX2, PINE o TikTok LIVE.

## Propósito

El proyecto busca construir una herramienta modular que conecte eventos externos con acciones controladas en una partida emulada de God of War 1. Entre los objetivos previstos están invocar enemigos y jefes, y modificar valores del jugador como salud, magia, orbes y armas.

El desarrollo será incremental, archivo por archivo. Las acciones sobre el juego dependerán de validar primero la comunicación con PCSX2 y el comportamiento de cada modificación.

## Estado del proyecto

### Configuración existente

- Metadatos y configuración inicial de herramientas Python en `pyproject.toml`.
- Reglas de exclusión de archivos generados y locales en `.gitignore`.

### Funcionalidades planificadas, aún no implementadas

- Comunicación con PCSX2 Qt mediante PINE.
- Recepción e interpretación de eventos de TikTok LIVE.
- Enrutamiento de eventos en tiempo real hacia acciones del juego.
- Invocación de enemigos y jefes.
- Modificación de salud, magia, orbes y armas.
- Interfaz de control, validaciones y manejo de errores.

La lista anterior describe objetivos, no capacidades disponibles actualmente. No hay todavía comandos para iniciar el controlador ni dependencias de ejecución declaradas.

## Requisitos previos

Para el desarrollo inicial se prevé utilizar:

- Python 3.11 o posterior.
- PCSX2 Qt y una copia del juego obtenida y utilizada de acuerdo con la legislación aplicable.
- Un entorno donde PCSX2 pueda ejecutarse y donde se pueda habilitar PINE cuando se implemente esa integración.
- Windows PowerShell para los comandos preliminares de esta guía. La compatibilidad con otros sistemas operativos todavía no está definida.

TikTok LIVE será una integración futura; no es necesario configurarla para preparar el entorno Python en esta etapa.

## Instalación preliminar

Estos pasos preparan un entorno virtual. Todavía no instalan ni ejecutan el controlador, porque el código de la aplicación y sus dependencias de ejecución aún no existen.

Desde la raíz del repositorio, en PowerShell:

```powershell
py -3.11 --version
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
```

Desde la raíz del repositorio, en Git Bash:

```bash
py -3.11 --version
py -3.11 -m venv .venv
source .venv/Scripts/activate
python -m pip install --upgrade pip
```

La configuración actual no declara dependencias de ejecución. Cuando se incorporen módulos de aplicación y dependencias, se documentará el procedimiento para instalarlos y ejecutar el proyecto.

## Tecnologías previstas

| Tecnología | Uso previsto | Estado |
| --- | --- | --- |
| Python 3.11+ | Lenguaje y entorno de desarrollo | Versión mínima configurada; aplicación pendiente |
| PCSX2 Qt | Emulación de God of War 1 | Uso previsto; integración pendiente |
| PINE | Comunicación entre el controlador y PCSX2 | Pendiente |
| TikTok LIVE | Fuente futura de eventos en directo | Pendiente |
| pytest y pytest-cov | Pruebas y medición de cobertura | Configuración inicial en `pyproject.toml` |
| Ruff | Linting y formato | Configuración inicial en `pyproject.toml` |
| Mypy | Comprobación estática de tipos | Configuración inicial en `pyproject.toml` |

pytest, pytest-cov, Ruff y Mypy todavía no están instalados ni declarados como dependencias de desarrollo.

## Estructura propuesta

El siguiente árbol es una propuesta para organizar el desarrollo futuro; estos directorios y módulos todavía no existen:

```text
.
├── pyproject.toml
├── README.md
├── src/
│   └── gow1_live_controller/
│       ├── app.py
│       ├── controls/
│       ├── events/
│       ├── game/
│       └── integrations/
│           ├── pcsx2/
│           └── tiktok_live/
└── tests/
    ├── unit/
    └── integration/
```

La separación propuesta permitiría mantener independientes el procesamiento de eventos, las acciones del juego y las integraciones externas. La estructura concreta se ajustará conforme se implementen y validen los primeros componentes.

## Advertencias

Las modificaciones de memoria y las acciones automatizadas son experimentales y pueden provocar errores, bloqueos o estados inesperados del juego o del emulador. No se garantiza la compatibilidad con todas las versiones, configuraciones o partidas.

- Haz una copia de seguridad de las partidas guardadas antes de probar futuras funciones.
- Siempre que sea posible, prueba con una copia de la partida y no con tu archivo principal.
- Guarda el progreso manualmente antes de cada prueba y detén la prueba si el juego presenta un comportamiento inesperado.
- No se debe asumir que una acción experimental pueda deshacerse ni que una partida afectada pueda recuperarse.
