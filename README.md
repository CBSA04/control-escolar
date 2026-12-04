[README.md](https://github.com/user-attachments/files/35887488/README.md)
# Sistema de Control Escolar

![Python](https://img.shields.io/badge/Python-3-blue?logo=python&logoColor=white)
![Django](https://img.shields.io/badge/Django-5.2-092E20?logo=django)
![SQLite](https://img.shields.io/badge/SQLite-3-003B57?logo=sqlite)
![GitHub](https://img.shields.io/badge/GitHub-Control%20Escolar-181717?logo=github)

## Descripción

Sistema web de gestión escolar desarrollado con Django como proyecto académico del Instituto Tecnológico de Apizaco (TecNM), en la carrera de Ingeniería en Tecnologías de la Información y Comunicaciones.

Su propósito es centralizar la información académica y administrativa, facilitar la gestión de alumnos y reducir el trabajo manual mediante herramientas de consulta, registro y seguimiento escolar.

## Objetivos

- Centralizar la información escolar en una aplicación web.
- Facilitar la administración de alumnos, horarios, tutorías y evaluaciones.
- Organizar el acceso a la información mediante usuarios y permisos.
- Facilitar la generación de reportes y documentos.
- Aplicar buenas prácticas de desarrollo colaborativo y control de versiones.

## Módulos del sistema

| Módulo | Descripción |
| --- | --- |
| Catálogos | Gestión de información de referencia escolar. |
| Inscripciones | Registro y gestión de alumnos e importación de información. |
| Horarios | Consulta y administración de horarios escolares. |
| Tutorías | Registro y seguimiento de actividades de tutoría. |
| Calificaciones | Gestión y consulta de evaluaciones académicas. |
| Asistencia | Registro y seguimiento de asistencia. |
| Usuarios y administración | Autenticación, permisos y bitácora de actividades. |
| Reportes y documentos | Generación y consulta de información administrativa y académica. |
| Respaldos y operaciones | Herramientas de apoyo para la administración de datos. |

## Tecnologías utilizadas

| Tecnología | Uso |
| --- | --- |
| Python 3 | Lenguaje de programación del backend. |
| Django 5.2 | Framework de desarrollo web. |
| SQLite 3 | Base de datos local. |
| HTML, CSS y JavaScript | Interfaz de usuario. |
| Django Templates | Renderizado de páginas dinámicas. |
| Django ORM | Acceso y administración de datos. |
| ReportLab y pypdf | Procesamiento y generación de documentos PDF. |
| openpyxl | Manejo de archivos de Excel. |
| Git y GitHub | Control de versiones y colaboración. |

## Arquitectura

El proyecto utiliza el patrón MVT (Modelo, Vista y Plantilla) de Django y una organización modular por aplicaciones.

- **Modelo:** representa los datos y sus relaciones.
- **Vista:** procesa las solicitudes y aplica la lógica del sistema.
- **Plantilla:** presenta la información al usuario.

```mermaid
flowchart LR
    U[Usuario] --> N[Navegador web]
    N --> D[Django - URLs y vistas]
    D --> M[Modelos y ORM]
    M --> B[(SQLite)]
    D --> T[Plantillas HTML]
    T --> N
```

## Estructura general

Estructura representativa de las principales aplicaciones:

```text
control-escolar/
├── config/
├── usuarios/
├── horarios/
├── tutorias/
├── calificaciones/
├── inscripcion/
├── static/
├── templates/
├── manage.py
├── requirements.txt
└── .gitignore
```

## Instalación y ejecución local

### Requisitos previos

- Python 3.10 o superior.
- Git.
- pip.
- Navegador web.

### 1. Clonar el repositorio

```bash
git clone https://github.com/CBSA04/control-escolar.git
cd control-escolar
```

Si el repositorio es privado, se necesita acceso autorizado en GitHub.

### 2. Crear un entorno virtual

```bash
python -m venv venv
```

Activar en Windows (PowerShell):

```powershell
.\venv\Scripts\Activate.ps1
```

En Git Bash para Windows:

```bash
source venv/Scripts/activate
```

En Linux, macOS o WSL (crear con `python3 -m venv venv` si corresponde):

```bash
source venv/bin/activate
```

### 3. Instalar dependencias

```bash
python -m pip install -r requirements.txt
```

### 4. Preparar la base de datos

```bash
python manage.py migrate
```

SQLite no requiere instalar un servidor de base de datos independiente. Si se utiliza una configuración distinta, revisar los ajustes del proyecto antes de ejecutar las migraciones.

### 5. Crear un administrador (opcional)

```bash
python manage.py createsuperuser
```

Seguir las instrucciones de la terminal para establecer las credenciales.

### 6. Ejecutar el sistema

```bash
python manage.py runserver
```

Abrir en el navegador: <http://127.0.0.1:8000/>

## Verificación y pruebas

Para comprobar la configuración, las migraciones y ejecutar las pruebas disponibles:

```bash
python manage.py check
python manage.py makemigrations --check --dry-run
python manage.py test
```

## Equipo de desarrollo

| Integrante | Área de aportación asignada | Rama |
| --- | --- | --- |
| Carlos Brayan Salvador Aguilar | Catálogos | `aporte/catalogos` |
| Juan Pablo Tlilayatzi Hernández | Alumnos e inscripciones | `aporte/inscripciones` |
| Uriel Enrique Pérez López | Calificaciones y asistencia | `aporte/evaluacion` |
| José Antonio Meléndez Cuatianquiz | Horarios y tutorías | `aporte/agenda` |
| José Ángel Hernández Rodríguez | Administración, reportes y documentos | `aporte/administracion` |

La distribución corresponde al plan de trabajo del equipo; el estado de integración de cada aportación se consulta en los commits y Pull Requests del repositorio.

## Flujo de colaboración

La rama principal es `main`. Las aportaciones se realizan en ramas independientes y se proponen mediante Pull Requests para su revisión e integración.

```bash
git switch main
git pull origin main
git switch -c aporte/nombre-del-modulo
# Realizar y revisar los cambios
git status
git add ruta/del/archivo
git commit -m "Mejoras en el modulo asignado"
git push -u origin aporte/nombre-del-modulo
```

Después, crear un Pull Request en GitHub hacia `main`.

## Seguridad y buenas prácticas

- Utilizar cuentas individuales y permisos acordes con las funciones de cada usuario.
- No publicar contraseñas, claves secretas ni archivos `.env`.
- No publicar bases de datos que contengan información personal de alumnos.
- Revisar los cambios y ejecutar las pruebas antes de integrarlos.
- Utilizar una configuración segura específica para cualquier despliegue en producción.

## Contexto académico

**Institución:** Instituto Tecnológico de Apizaco — Tecnológico Nacional de México.  
**Carrera:** Ingeniería en Tecnologías de la Información y Comunicaciones.  
**Materia:** Sistemas Distribuidos y Cómputo en la Nube.  
**Periodo:** Agosto–diciembre de 2026.

## Repositorio

[CBSA04/control-escolar](https://github.com/CBSA04/control-escolar)

---

Proyecto académico desarrollado colaborativamente para aplicar conocimientos de desarrollo web, gestión de bases de datos, arquitectura modular y control de versiones.
