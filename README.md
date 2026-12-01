# Sistema de Control Escolar

Aplicación web desarrollada en **Django** para la gestión integral de procesos escolares: catálogos académicos, alumnos e inscripciones, calificaciones, horarios, tutorías, asistencia, reportes CSV, documentos PDF, importación masiva, control de acceso por roles, bitácora de auditoría y respaldos con restauración.

---

## Tecnologías y requisitos

* **Lenguaje:** Python 3.10 o superior
* **Framework web:** Django (`>=5.2,<5.3`)
* **Generación de PDF:** `reportlab` (`>=4.4,<5`) y `pypdf` (`>=5,<7`)
* **Procesamiento de hojas de cálculo:** `openpyxl` (`>=3.1,<4`) y `defusedxml` (`>=0.7,<1`)
* **Base de datos:** SQLite (`dbsdycn.sqlite3`) por defecto; soporte opcional para PostgreSQL mediante variables de entorno
* **Configuración regional:** Idioma `es`, zona horaria `America/Mexico_City`
* **Compatibilidad de sistema operativo:** macOS y Linux (en Windows se recomienda ejecutar dentro de **WSL**, ya que el bloqueo de escritura utiliza `fcntl`)

---

## Estructura del proyecto

```text
control-escolar/
├── manage.py                  # Punto de entrada CLI de Django
├── requirements.txt           # Dependencias del proyecto
├── dbsdycn.sqlite3            # Base de datos SQLite local con migraciones aplicadas
├── INICIAR.command            # Script de arranque automático (crea .venv, instala deps, migra y levanta servidor)
├── RESPALDAR.command          # Script de respaldo manual desde escritorio/terminal
├── respaldar.py               # Lógica de respaldo consistente de SQLite + código con manifiesto SHA-256
├── proy1/                     # Configuración principal del proyecto Django
│   ├── settings.py            # Apps, middleware, BD, zona horaria y umbral aprobatorio
│   ├── urls.py                # Enrutamiento raíz de todas las aplicaciones
│   ├── asgi.py / wsgi.py      # Puntos de entrada ASGI/WSGI
├── catalogos/                 # 7 catálogos base (Carreras, Planes, Materias, Docentes, Aulas, Periodos, Grupos)
├── usuarios/                  # Autenticación, perfiles por rol, middleware de permisos y bitácora de auditoría
├── inscripcion/               # Gestión de alumnos, inscripciones a grupos e historial de movimientos
├── calificaciones/            # Captura de 3 parciales, promedio, situación académica e historial de cambios
├── horarios/                  # Bloques semanales de clase y detección de cruces de agenda
├── tutorias/                  # Asignación de tutores, programación/seguimiento de sesiones e historial
├── asistencia/                # Pase de lista diario por grupo, estados de asistencia e historial de versiones
├── reportes/                  # Consultas filtradas y exportación CSV UTF-8 (alumnos, inscripciones, notas, asistencia)
├── operaciones/               # Cierre/reapertura de periodos, pendientes, autorizaciones de corrección y respaldos web
├── importaciones/             # Plantillas e importación masiva CSV/XLSX con vista previa y confirmación atómica
├── documentos/                # Generación de boletas, constancias de inscripción y listas de grupo en PDF
├── generales/                 # Vistas iniciales y procesador de contexto de navegación
├── templates/                 # Plantilla base (base.html), página 403 y personalización del admin
├── static/                    # CSS (Bootstrap, tema.css, tema-admin.css) y scripts JS
└── respaldos/                 # Carpeta local de archivos ZIP de respaldo
```

---

## Cómo funciona el sistema

### 1. Control de acceso, roles y concurrencia (`usuarios`)
* Cada cuenta de Django se vincula a un `Perfil` con uno de **cinco roles operativos** (las cuentas nuevas deben cambiar su contraseña inicial en su primer ingreso):
  * **Administrador:** acceso total, gestión de cuentas y roles, bitácora, reapertura de periodos, autorizaciones de corrección y administración de respaldos/restauración.
  * **Control escolar:** gestión de catálogos, alumnos, inscripciones, calificaciones, asistencia, horarios, tutorías, reportes, importación y cierre de periodos.
  * **Docente:** consulta de sus grupos asignados, captura de calificaciones y asistencia en sus grupos, descarga de listas PDF y atención a sus tutorías.
  * **Tutor:** consulta de alumnos tutorados asignados y registro/seguimiento de sesiones de tutoría.
  * **Alumno:** portal de consulta de su propia información académica, horario, asistencia, tutorías, boleta y constancia en PDF.
* **Middleware (`AccesoEscolarMiddleware`):** verifica autenticación y permisos por ruta/objeto en cada petición y serializa las operaciones de escritura (`POST`, `PUT`, `PATCH`, `DELETE`) mediante un bloqueo exclusivo (`fcntl` sobre `.escritura.lock`) para evitar condiciones de carrera sobre SQLite.
* **Bitácora (`EventoAuditoria`):** registra actor, fecha, acción, modelo, objeto y diccionario de cambios (incluyendo inicios/fallos de sesión, cierres, autorizaciones, importaciones, emisiones PDF y restauraciones).

### 2. Catálogos académicos (`catalogos`)
* Implementa CRUD completo con validaciones de integridad referencial (`on_delete=PROTECT`) y confirmación de bajas mediante `POST` + CSRF.
* **Orden lógico de captura:** `Carrera` $\rightarrow$ `Plan` $\rightarrow$ `Materia`, además de `Docente`, `Aula` y `Periodo`, antes de crear un `Grupo` (que vincula materia, docente, aula, periodo y cupo).

### 3. Alumnos e inscripciones (`inscripcion`)
* Registra `Alumno` con matrícula única, plan de estudio, semestre (validado contra la duración de la carrera) y estado (`activo`, `baja`, `egresado`).
* Al inscribir (`Inscripcion`) se valida que el alumno esté activo, que la materia corresponda a su plan, que exista cupo disponible en el grupo y que no exista duplicidad.
* Las cancelaciones liberan el cupo pero conservan el registro y dejan traza en `MovimientoInscripcion` (`alta`, `cancelacion`, `reactivacion`), permitiendo reinscribir posteriormente sin perder el historial.

### 4. Calificaciones e historial académico (`calificaciones`)
* Cada inscripción cuenta con una evaluación (`Calificacion`) de **tres parciales** (`0` a `100`). Un parcial en blanco permanece pendiente y no equivale a `0`.
* El promedio simple se calcula y redondea a dos decimales únicamente cuando los tres parciales están capturados, determinando la situación (`Aprobada` / `No aprobada` / `Pendiente`) según `CALIFICACION_MINIMA_APROBATORIA = 70` en `proy1/settings.py`.
* Utiliza control de versión optimista (`version`) y exige motivo al modificar notas registradas, conservando cada versión previa en `CambioCalificacion`.

### 5. Horarios y tutorías (`horarios` y `tutorias`)
* **Horarios (`Horario`):** bloques semanales por grupo dentro de las fechas del periodo escolar. Valida automáticamente que no existan cruces de aula, docente, grupo ni alumnos inscritos, coordinando escrituras mediante `BloqueoAgenda`.
* **Tutorías (`AsignacionTutoria` y `SesionTutoria`):** permite asignar un tutor por alumno y periodo, programar sesiones (`15` a `180` minutos, presenciales o virtuales), registrar acuerdos, dar seguimiento y detectar choques con clases u otras tutorías. Conserva historial versionado en `CambioSesion`.

### 6. Asistencia por grupo y fecha (`asistencia`)
* Registra una `JornadaAsistencia` diaria por grupo (validando que la fecha no sea futura, pertenezca al periodo y coincida con un día de clase si el grupo tiene horario).
* Estados disponibles en `RegistroAsistencia`: `presente`, `falta`, `retardo`, `justificada` (requiere observación) y `pendiente`.
* El porcentaje de presencia se calcula como $(\text{presentes} + \text{retardos}) / \text{registros capturados}$, excluyendo pendientes. Las correcciones posteriores requieren motivo y generan respaldo en `CambioAsistencia`.

### 7. Reportes y documentos PDF (`reportes` y `documentos`)
* **Reportes:** vista filtrable y descarga completa en **CSV UTF-8** de alumnos, inscripciones, calificaciones y asistencia (con rango de fechas), neutralizando caracteres que pudieran interpretarse como fórmulas en hojas de cálculo.
* **Documentos PDF:** generación institucional con ReportLab de **boletas de calificaciones**, **constancias de inscripción activa** y **listas de grupo**, respetando el alcance de permisos del usuario y dejando registro en auditoría.

### 8. Cierre de periodos, pendientes y autorizaciones (`operaciones`)
* **Panel de pendientes:** muestra por periodo calificaciones incompletas, jornadas pendientes, alumnos sin lista del día, sesiones vencidas y seguimientos sin atender.
* **Cierre de periodo:** valida que no existan evaluaciones incompletas en inscripciones activas ni jornadas/sesiones pendientes antes de bloquear modificaciones académicas del periodo.
* **Correcciones excepcionales (`AutorizacionCorreccion`):** el administrador puede habilitar a un usuario específico para corregir una calificación o jornada puntual en un periodo cerrado durante una ventana de **1 a 72 horas**; la autorización se consume al aplicarse.

### 9. Importación masiva (`importaciones`)
* Permite descargar plantillas CSV y cargar archivos **CSV UTF-8** o **Excel `.xlsx`** de una hoja (máximo **5 MB** y **1,000 filas**, sin fórmulas) para alumnos y los siete catálogos.
* Cada carga crea un `LoteImportacion` con huella SHA-256 que valida formatos, claves foráneas y duplicados en **vista previa** sin escribir en la base de datos; solo al confirmar su propietario se aplica el lote completo de forma atómica si no tiene errores.

### 10. Respaldos y restauración (`respaldar.py` y `operaciones`)
* Crea paquetes ZIP en `respaldos/` con el código fuente, migraciones, copia consistente de SQLite (`sqlite3.backup()` + `PRAGMA integrity_check`) y un `manifest.json` con huella SHA-256.
* Desde **Administrador > Respaldos** se pueden generar, descargar, inspeccionar y restaurar copias (validando compatibilidad de migraciones, creando copia previa automática y exigiendo confirmación explícita con la palabra `RESTAURAR`).

---

## Rutas principales del sistema

| Prefijo URL | Aplicación | Función principal |
| :--- | :--- | :--- |
| `/` | `generales` | Inicio y redirección al portal según rol |
| `/cuenta/` | `usuarios` | Ingreso, salida, cambio de clave, portal, gestión de cuentas y bitácora |
| `/catalogos/` | `catalogos` | Listado, alta, edición y baja de los 7 catálogos escolares |
| `/inscripcion/` | `inscripcion` | Gestión de alumnos, fichas, inscripciones y cancelaciones |
| `/calificaciones/` | `calificaciones` | Captura de parciales, tablas por grupo e historial académico |
| `/horarios/` | `horarios` | Consulta y registro de bloques semanales de clase |
| `/tutoria/` | `tutorias` | Asignación de tutores, sesiones y seguimiento |
| `/asistencia/` | `asistencia` | Pase de lista diario, correcciones y resumen por alumno |
| `/reportes/` | `reportes` | Generación y descarga CSV de reportes filtrados |
| `/documentos/` | `documentos` | Descarga de boleta, constancia y lista de grupo en PDF |
| `/importaciones/` | `importaciones` | Descarga de plantillas, carga, vista previa y aplicación de lotes |
| `/operaciones/` | `operaciones` | Pendientes, cierre/reapertura de periodos, autorizaciones y respaldos |
| `/admin/` | `django.contrib.admin` | Panel administrativo nativo de Django (solo administradores) |

---

## Instalación y ejecución local

### Opción A: Arranque rápido en macOS / Linux
1. Ejecuta `./INICIAR.command` (o haz doble clic en macOS).
2. El script crea `.venv`, instala `requirements.txt`, ejecuta `python manage.py migrate` e inicia el servidor en `http://127.0.0.1:8000/`.

### Opción B: Ejecución manual (Linux / macOS / WSL)
1. Clona el repositorio y entra a la carpeta:
   ```bash
   git clone [https://github.com/CBSA04/control-escolar.git](https://github.com/CBSA04/control-escolar.git)
   cd control-escolar
   ```
2. Crea y activa el entorno virtual e instala dependencias:
   ```bash
   python3 -m venv .venv
   source .venv/bin/activate
   pip install -r requirements.txt
   ```
3. Aplica migraciones (si usas una base nueva) y crea un superusuario:
   ```bash
   python manage.py migrate
   python manage.py createsuperuser
   ```
4. *(Opcional)* Carga registros ficticios de demostración (`DEMO-*`) sin sobrescribir datos existentes:
   ```bash
   python manage.py cargar_ejemplos
   python manage.py cargar_alumnos_ejemplo
   python manage.py cargar_calificaciones_ejemplo
   python manage.py cargar_agenda_ejemplo
   python manage.py cargar_asistencia_ejemplo
   ```
5. Inicia el servidor de desarrollo:
   ```bash
   python manage.py runserver 8000
   ```

### Uso opcional con PostgreSQL
Por defecto el proyecto trabaja con `dbsdycn.sqlite3`. Para usar PostgreSQL, instala `psycopg` y define las variables de entorno antes de ejecutar `manage.py`:
```bash
export DB_ENGINE=postgresql
export PGDATABASE=mibase
export PGUSER=miusuario
export PGPASSWORD=tu_password
export PGHOST=localhost
export PGPORT=5432
python manage.py migrate
```

---

## Verificación y pruebas automatizadas

Ejecuta las comprobaciones de integridad y la suite de pruebas unitarias e integración de los 11 módulos funcionales:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test catalogos inscripcion calificaciones horarios tutorias asistencia reportes usuarios operaciones importaciones documentos
```

---

## Organización del equipo y flujo en GitHub

El desarrollo colaborativo se organiza mediante ramas individuales creadas desde la rama principal (`principal` / `main`) e integradas mediante **Pull Requests** revisados:

| Integrante | Módulo / Responsabilidad | Rama asignada |
| :--- | :--- | :--- |
| **Carlos Aguilar** | Catálogos (`catalogos/`), búsqueda/paginación e integración | `aporte/catalogos` |
| **Juan Pablo** | Alumnos, inscripciones e importación (`inscripcion/`, `importaciones/`) | `aporte/inscripciones` |
| **Uriel** | Calificaciones y asistencia (`calificaciones/`, `asistencia/`) | `aporte/evaluacion` |
| **Pepe** | Horarios y tutorías (`horarios/`, `tutorias/`) | `aporte/agenda` |
| **Ángel** | Administración, bitácora, reportes y documentos (`usuarios/`, `operaciones/`, `reportes/`, `documentos/`) | `aporte/administracion` |

### Buenas prácticas del repositorio
* No subir cambios directamente a `main` / `principal` ni usar `git push --force`.
* No versionar archivos locales o sensibles (`.venv/`, `.env`, `*.sqlite3`, respaldos `.zip`, credenciales).
* Incluir las migraciones de Django cuando se modifiquen modelos y coordinar cambios en archivos compartidos (`proy1/settings.py`, `templates/base.html`, `static/css/tema.css`, `requirements.txt`).
