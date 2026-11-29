# Developer commands. Run from the repository root.
# No make on Windows? README.md lists the raw command behind each target.

ifeq ($(OS),Windows_NT)
SYSTEM_PYTHON ?= py -3.12
VENV_PYTHON := .venv/Scripts/python.exe
else
SYSTEM_PYTHON ?= python3.12
VENV_PYTHON := .venv/bin/python
endif

COMPOSE := docker compose

.DEFAULT_GOAL := help
.PHONY: help install up down ps logs test migrate seed api

help:
	@echo Targets: install up down ps logs test migrate seed api

install:
	$(SYSTEM_PYTHON) -m venv .venv
	$(VENV_PYTHON) -m pip install -r requirements-dev.txt

up:
	$(COMPOSE) up -d --wait

# Keeps the data volumes.
down:
	$(COMPOSE) down

ps:
	$(COMPOSE) ps

logs:
	$(COMPOSE) logs -f --tail=100

# "make test REQUIRE_DB=1" fails instead of skipping the database tests.
test:
	$(VENV_PYTHON) -m pytest

migrate:
	$(VENV_PYTHON) -m lguitou_api.db.migrate

seed:
	$(VENV_PYTHON) -m lguitou_api.db.seed

api:
	$(VENV_PYTHON) -m uvicorn lguitou_api.main:app --reload --host 127.0.0.1 --port 8000
