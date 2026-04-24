# MERVIN

Official repository for the paper **MERVIN: A Unified Framework for Multimodal Event Retrieval in Vietnamese News Videos** (SOICT 2025, Springer CCIS), and a course project repository for **CS419 - Introduction to Information Retrieval**.

AI-powered multimodal search system for video content, combining visual and transcript-based search using Milvus vector database.

## 🏗️ Architecture

```
├── services/
│   ├── search-api/         # Main FastAPI search service (port 8000)
│   ├── keyframe-server/    # Node.js keyframe server (port 3001)
│   ├── image-server/       # Node.js image server
│   └── frame-extraction/   # Docker frame extraction service
├── frontend/               # Next.js web interface (port 3000)
├── indexing/
│   ├── visual/            # Visual embeddings indexing (855K keyframes)
│   ├── transcript/        # Transcript indexing (92K segments)
│   ├── summerization/     # Summarization indexing (48K segments)
│   └── docker/            # Milvus database setup
└── docs/                  # Documentation
```

## � Prerequisites

- **Python 3.8+** with pip
- **Node.js 18+** with npm
- **Docker** and Docker Compose
- **Windows** (PowerShell/CMD)

## 🚀 Quick Start

### Step 1: Start Milvus Database

```bash
cd indexing\docker
docker-compose up -d
```

Wait ~30 seconds for services to start. Verify:
```bash
docker ps  # Should show 3 containers: etcd, minio, milvus-standalone
```

### Step 2: Index Your Data (First Time Only)

**Visual embeddings** (~2 hours):
```bash
cd indexing\visual
python milvus_database_init.py
```

**Transcript embeddings** (~30 seconds):
```bash
cd indexing\transcript
python milvus_transcript_init.py
```

**Summarization embeddings** (~25 seconds):
```bash
cd indexing\summerization
python milvus_summerization_init.py
```

**Verify indexing**:
```bash
cd indexing
python scripts\check_milvus.py
# Should show:
# - pe_features (855,632)
# - transcript_embeddings (92,819)
# - summerization_embeddings (48,039)
```

### Step 3: Start Services

**Terminal 1 - Search API**:
```bash
cd services\search-api
python app.py
# Runs on http://localhost:8000
# API docs: http://localhost:8000/docs
```

**Terminal 2 - Frontend** (optional):
```bash
cd frontend
npm install  # First time only
npm run dev
# Runs on http://localhost:3000
```

**Terminal 3 - Keyframe Server** (optional):
```bash
cd services\keyframe-server
npm install  # First time only
node server.js
# Runs on http://localhost:3001
```

## 📍 Service Endpoints

| Service         | URL                        | Purpose                       |
| --------------- | -------------------------- | ----------------------------- |
| **Search API**  | http://localhost:8000      | Main search service           |
| API Docs        | http://localhost:8000/docs | Interactive API documentation |
| Frontend        | http://localhost:3000      | Web interface                 |
| Keyframe Server | http://localhost:3001      | Keyframe extraction           |

## 🔧 Development

### Milvus Database

Start/stop Milvus:
```bash
# Start
cd indexing\docker
docker-compose up -d

# Stop
docker-compose down

# Check status
docker ps | findstr milvus
```

### Search API

Main search service combining visual and transcript search:
```bash
cd services\search-api
python app.py

# With custom port
python app.py --port 8080
```

### Frontend

Next.js application:
```bash
cd frontend
npm run dev       # Development mode
npm run build     # Production build
npm start         # Production server
```

### Re-indexing Data

Only needed if data changes or database is corrupted:
```bash
# Visual database
cd indexing\visual
python milvus_database_init.py

# Transcript database
cd indexing\transcript
python milvus_transcript_init.py
```

## 📚 Documentation

- [Repository Structure](docs/STRUCTURE.md) - Detailed folder structure
- [Migration Guide](docs/MIGRATION.md) - Changes from old structure
- [Indexing Guide](indexing/README.md) - Database indexing
- [Search API](services/search-api/README.md) - API documentation
- [Milvus Setup](indexing/docker/README.md) - Database setup

## 🛠️ Common Tasks

### Check Database Status
```bash
cd indexing
python scripts\check_milvus.py
```

### View API Documentation
```bash
# Start search API, then visit:
# http://localhost:8000/docs
```

### Test Visual Search
```bash
curl -X POST "http://localhost:8000/search/visual" ^
  -H "Content-Type: application/json" ^
  -d "{\"query\": \"a person walking\", \"top_k\": 10}"
```

### Test Transcript Search
```bash
curl -X POST "http://localhost:8000/search/transcript" ^
  -H "Content-Type: application/json" ^
  -d "{\"query_text\": \"hello\", \"top_k\": 10}"
```

## ⚙️ Configuration

### Environment Setup

Python environment:
```bash
# Create virtual environment
python -m venv venv

# Activate (Windows)
venv\Scripts\activate

# Install dependencies
cd services\search-api
pip install -r requirements.txt
```

### Database Configuration

Edit `indexing/visual/milvus_config.json`:
```json
{
  "milvus_host": "localhost",
  "milvus_port": "19530",
  "database_name": "aic_challenge_2025",
  "collection_name": "pe_features"
}
```

## � Troubleshooting

### Milvus Connection Failed
```bash
# Check if Milvus is running
docker ps | findstr milvus

# Restart if needed
cd indexing\docker
docker-compose restart
```

### Search API Won't Start
```bash
# Verify Python dependencies
pip install -r services\search-api\requirements.txt

# Check if port 8000 is in use
netstat -ano | findstr :8000
```

### No Search Results
```bash
# Verify database has data
python indexing\scripts\check_milvus.py

# Should show:
# - pe_features: 855,632 entities
# - transcript_embeddings: 92,819 entities
```

## 📖 Citation

If you use this repository or the MERVIN framework in your research, please cite:

```bibtex
@inproceedings{AIChallenge2025,
  author       = {Anh-Tai Pham-Nguyen and Tung-Duong Le-Duc and Anh-Duy Le and Trung-Hieu Truong-Le},
  title        = {MERVIN: A Unified Framework for Multimodal Event Retrieval in Vietnamese News Videos},
  booktitle    = {Proceedings of the 14th International Symposium on Information and Communication Technology (SOICT 2025)},
  series       = {CCIS},
  year         = {2025},
  publisher    = {Springer},
  address      = {Nha Trang, Vietnam},
  date         = {12--14 December 2025}
}
```

---

**Quick Reference:**

1. Start Milvus: `cd indexing\docker && docker-compose up -d`
2. Start Search API: `cd services\search-api && python app.py`
3. Start Frontend: `cd frontend && npm run dev`
4. View API: http://localhost:8000/docs
