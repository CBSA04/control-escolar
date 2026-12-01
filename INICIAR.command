#!/bin/zsh
set -e
cd -- "${0:A:h}"
if [ ! -x .venv/bin/python ]; then
    python3 -m venv .venv
fi
if ! .venv/bin/python -c 'import django,reportlab,openpyxl,defusedxml,pypdf' >/dev/null 2>&1; then
    .venv/bin/python -m pip install -r requirements.txt
fi
.venv/bin/python manage.py migrate
print 'Abre http://127.0.0.1:8000/ en tu navegador. Para detener: Control+C.'
.venv/bin/python manage.py runserver 127.0.0.1:8000
