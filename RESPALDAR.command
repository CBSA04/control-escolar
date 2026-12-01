#!/bin/zsh
set -e
cd -- "${0:A:h}"
python3 respaldar.py
print 'Respaldo terminado. Puedes cerrar esta ventana.'
