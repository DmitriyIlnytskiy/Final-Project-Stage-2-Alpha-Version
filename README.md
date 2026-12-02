# Vehicle Fleet & Service Hub

## Team Members & Contributions
- **Dmytro Ilnytskyi** — Database schema design (PostgreSQL & SQLAlchemy), FastAPI backend & RBAC/JWT authentication, frontend SPA (`templates/index.html`), presentation & architecture diagrams, and documentation.

## Overview
Vehicle Fleet & Service Hub is a full-stack web application built with **FastAPI**, **SQLAlchemy**, **PostgreSQL 17**, and a **HTML/CSS/JS SPA** for managing vehicle registrations, service work orders, mechanic assignments, spare parts inventory, and repair cost totals across **Client**, **Mechanic**, and **Administrator** roles.

## Local Setup (Clean Machine)

### 1. Prerequisites
- **Python 3.11+** (or Python 3.12+)
- **PostgreSQL 17** running locally

### 2. Clone & Create Virtual Environment
```bash
git clone <your-public-repo-url>
cd <repository-folder>
python -m venv .venv
# Windows (PowerShell):
.venv\Scripts\Activate.ps1
# macOS / Linux:
source .venv/bin/activate
pip install -r requirements.txt