# 📡 Seismic Monitor

An end-to-end data pipeline that ingests real-time earthquake data from the
USGS feed, stores it in PostgreSQL, and visualizes it through an interactive
Streamlit dashboard.

![Dashboard screenshot](docs/dashboard.png)

## Overview

Every run, the pipeline pulls the last 24 hours of global seismic activity
from the USGS GeoJSON feed, cleans and reshapes it, and upserts it into a
PostgreSQL table. Because records are keyed by their unique event ID, the
pipeline is **idempotent** — running it repeatedly never creates duplicates,
and it keeps existing records up to date as the USGS revises them.

## Tech stack

- **Python** — requests, pandas, SQLAlchemy
- **PostgreSQL** (running in Docker) for storage
- **Streamlit + Plotly** for the interactive dashboard
- **python-dotenv** for configuration and secrets

## Features

- Idempotent upsert loading (`INSERT ... ON CONFLICT`)
- Interactive dashboard: world map of epicenters colored and sized by
  magnitude, magnitude distribution, events-per-hour timeline, regional
  breakdown, and a filterable event log
- Sidebar filters: magnitude range, time window, and continent
- Conditional tsunami-alert banner
- Secrets kept out of the codebase via a `.env` file

## Setup

### 1. Clone and install

```bash
git clone https://github.com/<your-username>/seismic-monitor.git
cd seismic-monitor
python -m venv .venv
.venv\Scripts\activate        # Windows
pip install -r requirements.txt
```

### 2. Start PostgreSQL with Docker

```bash
docker run --name earthquake-db \
  -e POSTGRES_USER=etl \
  -e POSTGRES_PASSWORD=your_password \
  -e POSTGRES_DB=earthquakes \
  -p 5433:5432 \
  -v earthquake_pgdata:/var/lib/postgresql/data \
  -d postgres:16
```

### 3. Configure environment

Copy the example file and fill in your own values:

```bash
cp .env.example .env
```

### 4. Run the pipeline

```bash
python etl.py
```

### 5. Launch the dashboard

```bash
streamlit run dashboard.py
```

## Project structure
seismic-monitor/

├── etl.py            # extract, transform, load

├── dashboard.py      # Streamlit dashboard

├── config.py         # loads settings from .env

├── requirements.txt

├── .env.example      # template for your own .env

└── .gitignore

## Data source

Earthquake data comes from the
[USGS Earthquake Hazards Program](https://earthquake.usgs.gov/earthquakes/feed/v1.0/geojson.php)
GeoJSON summary feed. Magnitudes are on a logarithmic scale; negative values
are real and simply denote events below the scale's zero reference.

## Notes

This is a learning project. The pipeline runs on demand (or via a scheduler
while the machine is on), so the dataset grows over time rather than
streaming continuously.