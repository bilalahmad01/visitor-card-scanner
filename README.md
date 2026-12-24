# Visitor Card Scanner

Simple web application to scan visitor/business cards (via file upload or camera), extract contact details offline, and save records directly into MySQL.

## Stack
- Backend: Python, FastAPI, PyMySQL, RapidOCR
- Frontend: HTML, CSS, JavaScript
- Database: MySQL 8
- Deployment: Docker & Docker Compose

## Quick Start (Docker)

### Option 1 — Run Pre-Built Docker Image (Fastest, No Build Required)
With `docker-compose.yml` in a folder, run:
```bash
docker compose up -d
```
This automatically pulls `ghcr.io/bilalahmad01/visitor-card-scanner:latest` and `mysql:8.0` and starts both containers.

### Option 2 — Clone Repository & Build Locally
```bash
git clone https://github.com/bilalahmad01/visitor-card-scanner.git
cd visitor-card-scanner
docker compose up -d --build
```

Open in browser:
- Web App: `http://localhost:8000`
- API Docs: `http://localhost:8000/docs`

## Test on Mobile (Same Wi-Fi)
1. Find your PC's local IP address (`ipconfig` on Windows, `ifconfig` on Mac/Linux — e.g., `192.168.10.9`).
2. Connect your phone to the same Wi-Fi network.
3. Open `http://<YOUR_PC_IP>:8000` in your phone browser and tap **Open Camera** or **Choose Photo**.

## Check Saved Records Directly in MySQL

Option 1 — Command line:
```bash
docker exec -it visitor-mysql mysql -u root -prootpass visitor_db -e "SELECT id, full_name, job_title, company, phone, email, created_at FROM visitor_cards;"
```

Option 2 — MySQL Workbench / DBeaver:
- Host: `127.0.0.1`
- Port: `3307`
- User: `root`
- Password: `rootpass`
- Database: `visitor_db`
- Table: `visitor_cards`

## Stop Containers

```bash
docker compose down
```
