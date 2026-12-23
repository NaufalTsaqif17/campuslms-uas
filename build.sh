#!/usr/bin/env bash
set -o errexit

pip install -r requirements.txt
cd code
python manage.py collectstatic --noinput
python manage.py migrate --noinput
python manage.py seed_campus
