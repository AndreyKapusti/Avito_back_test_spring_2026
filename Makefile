.PHONY: help up down seed generate-slots load-test-prep

help:
	@echo "Available commands:"
	@echo "  make up              - Start all services with Docker Compose"
	@echo "  make down            - Stop all services"
	@echo "  make seed            - Seed database with test data"
	@echo "  make generate-slots  - Manually generate slots for next 7 days"
	@echo "  make load-test-web   - Run load test with web interface (Locust)"
	@echo "  make lint            - Check code style with ruff"
	@echo "  make format          - Format code with ruff"
	@echo "  coverage-test        - Run unit test with coverage"
	@echo "  e2e                  - Run end to end test"
up:
	docker-compose up --build

down:
	docker-compose down

generate-slots:
	python src/utils/slot_generator.py

seed:
	@echo "📦 Preparing test data for load testing..."
	python tests/load/test_data.py

load-test-web:
	@echo "🚀 Starting Locust web interface..."
	locust -f tests/load/locustfile.py --host=http://localhost:8080

lint:
	ruff check .
	ruff format --check .

format:
	ruff format .

coverage-test:
	pytest --cov=src --cov-report=term-missing tests/

e2e:
	python tests\e2e\create_booking_flow.py
	python tests\e2e\cancel_booking.py