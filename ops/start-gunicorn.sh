#!/bin/sh
set -eu

exec gunicorn \
  --config ops/gunicorn.conf.py \
  centlewood.wsgi:application
