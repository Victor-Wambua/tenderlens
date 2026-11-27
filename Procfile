release: alembic upgrade head
web: uvicorn tenderlens.app:app --host 0.0.0.0 --port ${PORT:-8000} --proxy-headers
