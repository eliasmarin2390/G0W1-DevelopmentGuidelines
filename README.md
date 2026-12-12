# GOW1 Local Controller

Aplicación local para consultar y controlar recursos de **God of War 1** durante
una sesión de **PCSX2** en Windows. La interfaz Tkinter original se conserva. La
nueva interfaz React usa FastAPI y se sirve desde el mismo backend local.

## Presentaciones disponibles durante la migración

- **Tkinter:** `python -m gow1_local_controller` inicia la interfaz de escritorio
  existente.
- **Aplicación web:** haz doble clic en `start.bat`. Inicia FastAPI en
  `127.0.0.1:8000`, espera el endpoint de salud y abre Chrome en modo aplicación.
  Si Chrome no se encuentra, usa el navegador predeterminado.
- El botón **Salir de la aplicación** solicita al backend un apagado autorizado;
  el worker se detiene y el lanzador termina. Cerrar Chrome deja el backend activo.
- **Backend independiente:** `python -m gow1_local_controller.web_bootstrap`
  inicia FastAPI y WebSocket en `127.0.0.1:8000`, sin abrir navegador.
- **Frontend en desarrollo:** con el backend web activo, ejecuta `npm install` y
  `npm run dev` desde `frontend/`. Vite sirve la interfaz en
  `http://127.0.0.1:5173` y reenvía las solicitudes mediante un proxy local.

La interfaz React muestra valores únicamente cuando los entrega el backend. Las
operaciones de escritura requieren confirmación y usan el resultado verificado del
worker. El diagnóstico es de solo lectura. El escáner general de memoria continúa
pendiente.

## Dependencias y verificaciones

Python 3.11 o posterior:

```powershell
python -m pip install -e ".[test]"
python -m pytest
python -m ruff check .
python -m ruff format --check .
python -m mypy src
```

Frontend (Node.js y npm):

```powershell
cd frontend
npm install
npm run typecheck
npm run build
```

Las dependencias se instalan y el frontend se compila durante la preparación. La
aplicación no usa servicios web externos en ejecución. La conexión con PCSX2
requiere PINE habilitado en `127.0.0.1:28011`.

## Preparación de la aplicación web en Windows

Una vez por instalación, desde la carpeta del proyecto:

```powershell
python -m pip install -e ".[test]"
cd frontend
npm install
npm run build
```

La compilación coloca los archivos estáticos dentro del paquete Python. Después,
`start.bat` no necesita Vite ni conexión a Internet. El backend escucha solo en
loopback. El puerto fijo `8000` debe estar libre; el lanzador informa si otro
servicio lo ocupa. El mutex de Windows evita que Tkinter y la versión web creen
workers simultáneos.

## Estructura

```text
.
├── frontend/
│   ├── index.html
│   ├── package.json
│   ├── package-lock.json
│   └── src/
├── src/gow1_local_controller/
│   ├── application/
│   │   ├── models/
│   │   ├── ports/
│   │   ├── services/refresh_worker.py
│   │   └── use_cases/
│   ├── domain/
│   ├── infrastructure/
│   │   ├── local_instance_lock.py
│   │   └── pcsx2/
│   ├── presentation/
│   │   ├── desktop/
│   │   └── web/
│   ├── bootstrap.py
│   ├── composition.py
│   ├── launcher.py
│   └── web_bootstrap.py
├── start.bat
├── tests/unit/
├── pyproject.toml
└── README.md
```
