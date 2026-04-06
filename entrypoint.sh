#!/bin/bash

# Запускаем миграции
alembic upgrade head

# Запускаем приложение с несколькими воркерами
# WEB_CONCURRENCY можно задать через environment переменную
if [ -z "$WEB_CONCURRENCY" ]; then
    # Если переменная не задана, используем формулу: количество CPU * 2 + 1
    WEB_CONCURRENCY=$((2 * $(nproc) + 1))
fi

echo "Starting with $WEB_CONCURRENCY workers"

# Для production - используем gunicorn с uvicorn workers
exec gunicorn src.main:app \
    --workers $WEB_CONCURRENCY \
    --worker-class uvicorn.workers.UvicornWorker \
    --log-level debug \
    --capture-output \
    --bind 0.0.0.0:8080 \
    --timeout 120 \
    --keep-alive 5 \
    --max-requests 1000000 \
    --max-requests-jitter 50 \
    --access-logfile - \
    --error-logfile -