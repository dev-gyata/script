.PHONY: help build run stop logs clean setup

help: ## Show this help message
	@echo 'Usage: make [target]'
	@echo ''
	@echo 'Available targets:'
	@grep -E '^[a-zA-Z_-]+:.*?## .*$$' $(MAKEFILE_LIST) | sort | awk 'BEGIN {FS = ":.*?## "}; {printf "  \033[36m%-15s\033[0m %s\n", $$1, $$2}'

setup: ## Initial setup - create directories and .env file
	@echo "Creating directory structure..."
	@mkdir -p data/ArcGIS_Online/Backups/Text_Logs
	@mkdir -p data/ArcGIS_Online/Backups/Backup_Error_Log
	@if [ ! -f .env ]; then \
		echo "Creating .env file from template..."; \
		cp .env.example .env; \
		echo "⚠️  Please edit .env file with your credentials!"; \
	else \
		echo ".env file already exists"; \
	fi
	@echo "✅ Setup complete!"

build: ## Build the Docker image
	docker-compose build

run: ## Run the backup once
	docker-compose up

run-detached: ## Run the backup in background
	docker-compose up -d

run-scheduled: ## Run the scheduled backup service
	docker-compose --profile scheduled up -d gis-backup-scheduled

stop: ## Stop all running containers
	docker-compose down

stop-scheduled: ## Stop the scheduled backup service
	docker-compose --profile scheduled down

logs: ## Show logs from the container
	docker-compose logs -f

logs-scheduled: ## Show logs from scheduled backup
	docker-compose --profile scheduled logs -f gis-backup-scheduled

shell: ## Open a shell in the container
	docker-compose run --rm gis-backup /bin/bash

test: ## Test the container setup (dry run)
	docker-compose run --rm gis-backup python -c "import geopandas; import requests; print('✅ All dependencies OK')"

clean: ## Remove containers and images
	docker-compose down --rmi all --volumes

clean-data: ## Remove backup data (WARNING: destructive!)
	@echo "⚠️  This will delete all backup data!"
	@read -p "Are you sure? [y/N] " confirm && [ "$$confirm" = "y" ] || exit 1
	rm -rf data/ArcGIS_Online/*/

rebuild: clean build ## Clean and rebuild everything

status: ## Show container status
	docker-compose ps

# Custom backup with specific Excel file
run-custom: ## Run with custom Excel file (Usage: make run-custom FILE=path/to/file.xlsx)
	docker-compose run --rm gis-backup python backup_script.py $(FILE)