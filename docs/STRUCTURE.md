# Repository Structure

This document describes the clean, organized structure of the AIC-HCM-Chmod repository.

## 📁 Directory Structure

```
AIC-HCM-Chmod/
│
├── .git/                   # Git repository data
├── .gitignore              # Git ignore rules
├── README.md               # Main documentation
│
├── services/               # Backend microservices
│   ├── search-api/        # Main search API (Milvus-based)
│   │   ├── app.py         # FastAPI application
│   │   ├── start.ps1      # Service start script
│   │   ├── transcript/    # Transcript search module
│   │   └── README.md
│   │
│   ├── image-server/      # Static image serving
│   │   ├── server.js
│   │   └── start.ps1
│   │
│   └── frame-extraction/  # Docker-based frame extraction
│       └── Dockerfile
│
├── frontend/              # Next.js web application
│   ├── app/              # Next.js app directory
│   ├── public/           # Static assets
│   ├── package.json
│   └── README.md
│
├── indexing/             # Database indexing and setup
│   ├── docker/           # Milvus database Docker setup
│   │   ├── docker-compose.yml
│   │   ├── start-milvus.ps1
│   │   ├── stop-milvus.ps1
│   │   ├── volumes/      # Data storage (gitignored)
│   │   └── README.md
│   │
│   ├── visual/           # Visual embeddings indexing
│   │   ├── milvus_database_init.py
│   │   ├── milvus_text_search.py
│   │   ├── add_new_embeddings.py
│   │   └── README.md
│   │
│   ├── transcript/       # Transcript embeddings indexing
│   │   ├── milvus_transcript_init.py
│   │   └── app/
│   │
│   └── README.md
│
├── keyframe-server/      # Keyframe extraction API
│   ├── server.js
│   ├── package.json
│   └── README.md
│
├── scripts/              # Utility scripts
│   ├── start-all-services.ps1
│   └── setup-environment.ps1
│
├── docs/                 # Documentation
│   └── MIGRATION.md
│
├── submission_p3/        # Contest submission files
└── test/                 # Test files
```

## 🎯 Key Principles

### 1. Separation of Concerns
- **services/** - Runtime services
- **indexing/** - Database setup and data processing
- **frontend/** - User interface
- **scripts/** - Automation and utilities

### 2. Self-Contained Services
Each service directory contains:
- Source code
- Start script
- README documentation
- Service-specific configuration

### 3. Clean Naming
- No abbreviations (e.g., `frontend/` not `FE/`)
- Descriptive names (e.g., `search-api/` not `backend/`)
- Consistent conventions across all directories

## 📍 Service Locations

| Service          | Directory                    | Port  | Purpose                    |
| ---------------- | ---------------------------- | ----- | -------------------------- |
| Search API       | `services/search-api/`       | 8000  | Visual & transcript search |
| Image Server     | `services/image-server/`     | 8000  | Static image serving       |
| Frame Extraction | `services/frame-extraction/` | 8001  | Video frame extraction     |
| Frontend         | `frontend/`                  | 3000  | Web UI                     |
| Keyframe Server  | `keyframe-server/`           | 3001  | Keyframe extraction        |
| Milvus Database  | `indexing/docker/`           | 19530 | Vector database            |

## 🔧 Configuration Files

All configuration files are gitignored and should be created locally:
- `services/search-api/milvus_config.json`
- `services/search-api/transcript_milvus_config.json`
- `indexing/docker/volumes/` (auto-created by Docker)

## 📝 Documentation Hierarchy

1. **Main README** (`README.md`) - Project overview and quick start
2. **Service READMEs** - Service-specific documentation
3. **Migration Guide** (`docs/MIGRATION.md`) - Restructuring details
4. **This File** (`docs/STRUCTURE.md`) - Repository structure

## 🚀 Quick Navigation

**Start developing:**
```powershell
# Start database
cd indexing\docker
docker-compose up -d

# Start search API
cd services\search-api
.\start.ps1

# Start frontend
cd frontend
npm run dev
```

**View all services:**
```powershell
.\scripts\start-all-services.ps1
```

## 🗑️ Removed Directories

The following old structure has been removed:
- ❌ `backend/` → Moved to `services/search-api/` and `indexing/`
- ❌ `FE/` → Renamed to `frontend/`
- ❌ `ImageServer/` → Moved to `services/image-server/`
- ❌ `frame-server/` → Moved to `services/frame-extraction/`

## 📚 Related Documentation

- [Main README](../README.md) - Getting started
- [Migration Guide](MIGRATION.md) - Restructuring details
- [Search API](../services/search-api/README.md) - Search service docs
- [Milvus Setup](../indexing/docker/README.md) - Database setup
- [Indexing](../indexing/README.md) - Data indexing guide
