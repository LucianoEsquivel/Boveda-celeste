# Bóveda Celeste — Simulador Astronómico Interactivo

Aplicación web desarrollada en Python para calcular y visualizar en tiempo real la bóveda celeste —estrellas, constelaciones, planetas, Sol, Luna y objetos de cielo profundo— para cualquier fecha (entre 1900 y 2050), hora y ubicación geográfica.

Trabajo Final de **Programación 1** — Tecnicatura Superior en Ciencia de Datos e Inteligencia Artificial (ISTEA, 2026).

---

## Funcionalidades principales

- **Cálculo astronómico real:** posiciones horizontales (Altitud y Azimut) y ecuatoriales (Ascensión Recta y Declinación) calculadas con efemérides de NASA/JPL (`de421.bsp`) y el catálogo estelar Hipparcos (~8.874 estrellas visibles hasta magnitud 6.5).
- **Mapa celeste interactivo 360°:** proyección estereográfica en HTML5 Canvas con arrastre libre, zoom, vistas rápidas (Domo, Norte, Este, Sur, Oeste) y coloración atmosférica según la altura del Sol.
- **88 constelaciones oficiales:** trazado de segmentos y nombres en español según la Unión Astronómica Internacional (IAU).
- **Cielo profundo y sistema solar:** posición y distancia de planetas, Sol, Luna y objetos destacados (Messier, NGC y Gran Nube de Magallanes).
- **Inspector, buscador y simulación temporal:** ficha técnica al hacer clic sobre cualquier astro, búsqueda en vivo y avance automático del tiempo.
- **Exportación de reportes:** generación y descarga de observaciones visibles en formato **CSV** y **JSON**.

---

## Arquitectura del proyecto

El proyecto separa responsabilidades en módulos propios dentro de `app/`, catálogos locales en `data/` e interfaz desacoplada en `static/`:

```text
boveda-celeste/
├── app/
│   ├── __init__.py          # Inicialización del paquete principal
│   ├── config.py            # Constantes, rutas, URLs y parámetros por defecto
│   ├── modelos.py           # Esquemas Pydantic y excepciones propias
│   ├── utilidades.py        # Funciones puras de formato, color B-V y ángulos
│   ├── catalogos.py         # Lectura JSON, descarga y caché local de catálogos
│   ├── astronomia.py        # Motor de cálculos vectorizados (Skyfield, NumPy, Pandas)
│   ├── exportador.py        # Escritura de reportes de observación en CSV y JSON
│   └── main.py              # API REST en FastAPI y servidor de archivos estáticos
├── tests/
│   └── test_utilidades.py   # Pruebas unitarias con pytest
├── data/
│   ├── ciudades.json                # Ciudades predefinidas con coordenadas y UTC
│   ├── constelaciones.json          # Mapeo de códigos IAU a nombres en español
│   ├── objetos_cielo_profundo.json  # Catálogo local de nebulosas, galaxias y cúmulos
│   └── cache/                       # Efemérides y caché local (ignorado en Git)
├── static/
│   ├── index.html           # Interfaz web adaptable (escritorio y móvil)
│   ├── styles.css           # Hoja de estilos con estética de carta celeste
│   └── app.js               # Proyección estereográfica y renderizado en Canvas
├── exports/                 # Reportes CSV/JSON generados (ignorado en Git)
├── pyproject.toml           # Configuración de calidad de código (Ruff / PEP 8 / PEP 257)
├── requirements.txt         # Dependencias de ejecución
├── requirements-dev.txt     # Dependencias de desarrollo (Ruff y pytest)
└── README.md                # Documentación del proyecto
```

---

## Tecnologías y librerías externas

- **FastAPI** y **Uvicorn**: exposición de la API REST, validación automática de parámetros y documentación interactiva (`/docs`).
- **Skyfield**: cálculo astronómico de precisión sobre efemérides NASA/JPL (`de421.bsp`) y parseo de constelaciones.
- **Pandas** y **NumPy**: filtrado del catálogo estelar Hipparcos y cálculo vectorizado de coordenadas horizontales.
- **Pydantic**: validación estricta de modelos de entrada/salida y datos JSON.
- **Ruff**: verificación automatizada de estilo **PEP 8** (límite de 79 caracteres) y docstrings **PEP 257**.

---

## Instalación y ejecución

### 1. Clonar el repositorio

```bash
git clone https://github.com/LucianoEsquivel/Boveda-celeste.git
cd Boveda-celeste
```

### 2. Crear y activar el entorno virtual (`venv`)

En Windows (PowerShell):

```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

En Linux / macOS:

```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
pip install -r requirements.txt
```

### 4. Iniciar el servidor

```bash
uvicorn app.main:app --reload
```

> **Nota sobre la primera ejecución:** al iniciar por primera vez, el sistema descarga automáticamente las efemérides `de421.bsp`, el catálogo estelar visible y las constelaciones de Stellarium dentro de `data/cache/`. Las ejecuciones posteriores cargan directamente desde disco local.

Una vez iniciado el servidor:
- **Interfaz web:** `[http://127.0.0.1:8000](http://127.0.0.1:8000)`
- **Documentación interactiva (Swagger UI):** `[http://127.0.0.1:8000/docs](http://127.0.0.1:8000/docs)`

---

## Endpoints de la API

| Método | Ruta | Descripción |
| :--- | :--- | :--- |
| `GET` | `/api/salud` | Verifica el estado del servidor y los catálogos cargados en memoria. |
| `GET` | `/api/ciudades` | Devuelve la lista de ubicaciones predefinidas. |
| `GET` | `/api/cielo` | Calcula estrellas, constelaciones, planetas y cielo profundo (`fecha`, `lat``lon``mag_max`). |
| `GET` | `/api/exportar` | Genera y descarga el reporte de observación visible (`formato=csv` o `formato=json`). |

---

## Calidad de código y estándares

El proyecto sigue **PEP 8**, **PEP 257** y principios del **Zen de Python** (modularidad, manejo explícito de errores mediante jerarquía propia `BovedaCelesteError`, y separación entre configuración, datos, cálculos y presentación).

Para verificar el cumplimiento de estándares con Ruff:

```bash
pip install ruff
ruff check .
```

---

## Fuentes de datos astronómicos

- **NASA / JPL DE421 (`de421.bsp`):** efemérides planetarias y solares utilizadas mediante Skyfield.
- **Catálogo Hipparcos (ESA) vía `d3-celestial`:** posiciones ecuatoriales, magnitudes aparentes e índices de color B-V.
- **Stellarium (Western Sky Culture v0.21.3):** trazado de aristas de las 88 constelaciones y nombres propios de estrellas.

---

## Autor

**Luciano Esquivel** — Programación 1, Ciencia de Datos (ISTEA, 2026).