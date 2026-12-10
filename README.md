# GOW1 Local Controller

Aplicación de escritorio local en desarrollo para consultar y controlar recursos de **God of War 1 (PS2)** durante una sesión de emulación en **PCSX2**. El proyecto organiza el acceso al emulador y al estado del juego en componentes independientes para evolucionar de forma gradual.

## Estado actual

El repositorio contiene:

- `PineClient`, un cliente TCP para consultas documentadas de PCSX2 PINE y lecturas de memoria de solo lectura.
- `MemoryReader`, una interfaz para lecturas de 8, 16, 32 y 64 bits delegadas al cliente PINE.
- `ActionRequest`, un modelo genérico de dominio para solicitudes de acción.
- Pruebas unitarias para el cliente PINE y el lector de memoria.

Todavía no hay interfaz gráfica ni operaciones de escritura de memoria. La comunicación PINE y cualquier futuro acceso directo a memoria deben mantenerse separados; este proyecto no presupone que PINE permita escribir memoria.

## Requisitos

- Python 3.11 o posterior.
- PCSX2 para ejecutar God of War 1. Las funciones de integración requieren habilitar PINE en PCSX2.

## Estructura actual

```text
.
├── pyproject.toml
├── README.md
├── src/
│   └── gow1_local_controller/
│       ├── __init__.py
│       ├── py.typed
│       ├── domain/
│       │   ├── __init__.py
│       │   └── action.py
│       └── infrastructure/
│           ├── __init__.py
│           └── pcsx2/
│               ├── __init__.py
│               ├── memory_reader.py
│               └── pine_client.py
└── tests/
    └── unit/
        └── infrastructure/
            ├── test_memory_reader.py
            └── test_pine_client.py
```