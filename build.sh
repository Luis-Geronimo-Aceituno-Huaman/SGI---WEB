#!/usr/bin/env bash
# Script de construcción para Render (también sirve en cualquier servidor Linux).
set -o errexit

pip install --upgrade pip
pip install -r requirements.txt

python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py crear_roles
python manage.py crear_admin

# Datos ficticios para la demostración (solo si DEMO_DATA=1 y la base está vacía).
if [ "${DEMO_DATA:-0}" = "1" ]; then
  python manage.py cargar_demo
fi
