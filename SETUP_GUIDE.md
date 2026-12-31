# Smart Tourism Management System — New Device Setup Guide

A step-by-step guide to set up and run the project on a fresh Windows, macOS, or Linux machine.

---

## 1. Prerequisites

Install the following on the new device:
- **Git**
- **Python 3.10+** (on Windows, check **"Add Python to PATH"** during installation)
- **MySQL 8.0+** — choose **either**:
  - **Option A (Easiest):** **Docker Desktop** (runs MySQL 8 in a container without installing MySQL locally)
  - **Option B:** **MySQL 8.0 Server** (e.g., MySQL Installer on Windows, which also includes MySQL Workbench)

---

## 2. Clone the Repository

```bash
git clone https://github.com/ShreyasPlays/smart-tourism-management.git
cd smart-tourism-management
```

---

## 3. Start MySQL 8

### Option A: Using Docker (Recommended)
1. Open **Docker Desktop** and wait until the engine is running.
2. Start a MySQL 8 container on port `3306`:
   ```bash
   docker run -d --name smart-tourism-mysql -e MYSQL_ROOT_PASSWORD=rootpass -p 3306:3306 mysql:8.0
   ```
   *(Wait ~15–20 seconds on first launch for MySQL to finish initializing.)*

### Option B: Using Local MySQL 8
- Make sure the MySQL 8 service is running on `localhost:3306` and note your `root` password.

---

## 4. Set Up Python Environment

**Windows (PowerShell / CMD):**
```powershell
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
```

**macOS / Linux:**
```bash
cd backend
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
```

---

## 5. Configure Environment Variables

Copy `backend/.env.example` to `backend/.env`:

- **Windows:**
  ```powershell
  copy .env.example .env
  ```
- **macOS / Linux:**
  ```bash
  cp .env.example .env
  ```

Open `backend/.env` and set your MySQL password and secret key:

```ini
DB_HOST=localhost
DB_PORT=3306
DB_NAME=smart_tourism
DB_USER=root
DB_PASSWORD=rootpass          # your MySQL root password

DB_ADMIN_USER=root
DB_ADMIN_PASSWORD=rootpass    # your MySQL root password

SECRET_KEY=replace-with-a-long-random-string
TOKEN_HOURS=12

FLASK_DEBUG=1
PORT=5000
```

---

## 6. Initialize the Database

From inside `backend/` (with `venv` activated):

```bash
python init_db.py
```

This creates the `smart_tourism` database and runs `schema.sql`, `indexes.sql`, `triggers.sql`, `procedures.sql`, `views.sql`, and `sample_data.sql`.

> *(Optional)* Run `database/security.sql` in MySQL if you want to create the least-privilege accounts (`st_admin`, `st_app`, `st_report`).

---

## 7. Run the Application

From inside `backend/` (with `venv` activated):

```bash
python app.py
```

Open **`http://localhost:5000`** in your browser.

### Demo Logins
| Role | Email | Password |
|---|---|---|
| Tourist | `tourist@smarttourism.com` | `Tourist@123` |
| Admin | `admin@smarttourism.com` | `Admin@123` |

---

## 8. (Optional) Tests, ML Models & SQLite Snapshot

From inside `backend/`:

```bash
python -m pytest -v                        # 24 API, DB & chatbot integration tests
python -m data.generate_synthetic_data     # regenerate 4 synthetic CSVs (2,400 rows each)
python -m model.train_recommender          # retrain LR weights -> backend/model/recommender_model.joblib
python -m model.train_chatbot              # retrain chatbot intent classifier & RAG index
python -m data.export_mysql_to_sqlite      # export live MySQL -> backend/data/smart_tourism.db
python ../database/scripts/concurrency_test.py
python ../database/scripts/index_benchmark.py
```

---

## Quick Troubleshooting

- **`Could not connect to MySQL`:** Ensure Docker Desktop + `smart-tourism-mysql` (or your local MySQL service) is running and `DB_PASSWORD` in `backend/.env` matches.
- **Port `3306` already in use by another MySQL service:** Run the Docker container on port `3307` (`docker run -d --name smart-tourism-mysql -e MYSQL_ROOT_PASSWORD=rootpass -p 3307:3306 mysql:8.0`) and set `DB_PORT=3307` in `backend/.env`.
- **Restarting later on the same device:**
  ```powershell
  docker start smart-tourism-mysql   # only if using Docker
  cd backend
  venv\Scripts\activate
  python app.py
  ```
