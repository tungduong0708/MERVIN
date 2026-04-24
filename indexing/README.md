# 🗄️ Database Indexing Guide# 🗄️ Database Indexing Guide - AIC Challenge 2025# Indexing Directory



Complete guide for indexing visual and transcript data into Milvus for the AIC Challenge 2025.



## 📊 What You'll Index## OverviewThis directory contains all database indexing scripts and Docker setup for the AIC search system.



| Database | Records | Model | Dimension | Time | Storage |

|----------|---------|-------|-----------|------|---------|

| **Visual** | 855,633 keyframes | PE-Core-bigG-14-448 | 1280 | ~2 hours | ~4GB |This guide explains how to index your visual and transcript data into Milvus for optimal VBS challenge performance.## 📁 Structure

| **Transcript** | 92,819 segments | Vietnamese embedding | 768 | ~30 sec | ~250MB |



## ✅ Prerequisites

## 📊 What You'll Index```

**1. Milvus Running:**

```bashindexing/

cd indexing\docker

docker-compose up -d### Visual Database (pe_features)├── docker/              # Milvus database Docker setup

```

- **Total**: ~855,633 keyframes│   ├── docker-compose.yml

**2. Data Available:**

- Visual: `f:\Repositories\AIC-HCMC-2025\data\PE-Core-bigG-14-448\`- **Model**: PE-Core-bigG-14-448│   ├── start-milvus.ps1

- Transcript: `services\search-api\transcript\embeddings.json`

- **Dimension**: 1280│   ├── stop-milvus.ps1

**3. Python Dependencies:**

```bash- **Time**: ~2 hours│   └── README.md

pip install pymilvus numpy tqdm

```- **Storage**: Significant disk space needed├── visual/              # Visual embeddings indexing



## 🚀 Indexing Instructions│   ├── milvus_database_init.py



### Step 1: Index Visual Embeddings (~2 hours)### Transcript Database (transcript_embeddings)│   ├── milvus_text_search.py



```bash- **Total**: 92,819 transcript segments│   ├── add_new_embeddings.py

cd indexing\visual

python milvus_database_init.py- **Model**: Vietnamese embedding (dangvantuan/vietnamese-embedding)│   └── ...

```

- **Dimension**: 768└── transcript/          # Transcript embeddings indexing

**What happens:**

- Scans all L* and K* batch directories (30 batches)- **Time**: ~30 seconds    ├── milvus_transcript_init.py

- Loads 855,633 .npy feature files

- Creates `pe_features` collection in `aic_challenge_2025` database- **Storage**: Minimal    └── app/

- Creates IVF_FLAT index with COSINE similarity

- Processing rate: ~120 features/second```



### Step 2: Index Transcript Embeddings (~30 seconds)## ✅ Prerequisites



```bash## 🚀 Quick Start

cd indexing\transcript

python milvus_transcript_init.pyBefore indexing, ensure:

```

### 1. Start Milvus Database

**What happens:**

- Loads from `services\search-api\transcript\embeddings.json`1. **Milvus is running**:

- Creates `transcript_embeddings` collection

- Creates IVF_FLAT index for semantic search   ```powershell```powershell

- Processing rate: ~3,000 entries/second

   cd indexing\dockercd docker

### Step 3: Verify Indexing

   docker-compose up -d etcd minio standalonedocker-compose up -d etcd minio standalone

```bash

cd indexing   ``````

python scripts\check_milvus.py

```



**Expected output:**2. **Data paths are correct** (in `indexing/visual/milvus_database_init.py`):### 2. Initialize Visual Database

```

📋 Available databases: ['default', 'aic_challenge_2025']   - `PE_FEATURES_PATH`: `f:/Repositories/AIC-HCMC-2025/data/PE-Core-bigG-14-448`

🗄️  Database: aic_challenge_2025

   - pe_features: 855,632 entities   - `KEYFRAMES_PATH`: `f:/Repositories/AIC-HCMC-2025/data/Keyframes````powershell

   - transcript_embeddings: 92,819 entities

```cd visual



## 🎯 VBS Challenge Optimizations3. **Embeddings file exists**:python milvus_database_init.py



### Index Configuration   - Visual embeddings: Pre-extracted .npy files in PE-Core directory```

- **Type**: IVF_FLAT (best speed/accuracy balance)

- **Visual nlist**: 2048 clusters (optimal for ~850K vectors)   - Transcript embeddings: `services/search-api/transcript/embeddings.json`

- **Transcript nlist**: 1024 clusters (optimal for ~90K vectors)

- **Metric**: COSINE similarityThis creates the `pe_features` collection with:

- **Batch Size**: 1000 records (memory efficient)

## 🚀 Quick Start- **Dimension**: 1280 (PE-Core-bigG-14-448)

### Expected Performance

- **Visual search**: 50-200ms per query (top-100)- **Metric**: COSINE similarity

- **Transcript search**: 20-100ms per query (top-100)

```powershell- **Total**: ~855K keyframes

## 🔧 Advanced Options

# 1. Start Milvus

### Incremental Indexing

cd indexing\docker### 3. Initialize Transcript Database

Add new batches without recreating:

```bashdocker-compose up -d

cd indexing\visual

python add_new_embeddings.py --batch-filter K01,K02```powershell

```

# 2. Index visual embeddings (~2 hours)cd transcript

### Re-indexing

cd ..\visualpython milvus_transcript_init.py

Scripts automatically drop and recreate collections:

```bashpython milvus_database_init.py```

cd indexing\visual

python milvus_database_init.py

```

# 3. Index transcript embeddings (~30 seconds)This creates the `transcript_embeddings` collection with:

## 🐛 Troubleshooting

cd ..\transcript- **Dimension**: 768 (Vietnamese embeddings)

### Milvus Connection Failed

```bashpython milvus_transcript_init.py- **Metric**: COSINE similarity

docker ps | findstr milvus  # Check status

cd indexing\docker- **Total**: ~93K transcript segments

docker-compose up -d  # Start if needed

```# 4. Verify indexing



### Path Not Foundcd ..## 📊 Database Collections

```bash

# Verify paths existpython scripts\check_milvus.py

dir f:\Repositories\AIC-HCMC-2025\data\PE-Core-bigG-14-448

dir services\search-api\transcript\embeddings.json```### Visual Collection (`pe_features`)

```

- **Purpose**: Store visual embeddings for keyframe search

### Out of Memory

Edit batch size in `milvus_database_init.py`:## 🎯 VBS Challenge Optimizations- **Model**: PE-Core-bigG-14-448

```python

BATCH_SIZE = 500  # Reduced from 1000- **Indexing Script**: `visual/milvus_database_init.py`

```

### Visual Search (IVF_FLAT)- **Search Module**: `visual/milvus_text_search.py`

## 📁 Generated Configs

- **nlist**: 2048 clusters (optimal for ~850K vectors)

**Visual**: `indexing/visual/milvus_config.json`

**Transcript**: `services/search-api/transcript/milvus_config.json`- **Metric**: COSINE similarity### Transcript Collection (`transcript_embeddings`)



---- **Processing**: 1000 records/batch- **Purpose**: Store transcript text embeddings



**Quick Reference:**- **Model**: dangvantuan/vietnamese-embedding

```bash

cd indexing\docker && docker-compose up -d### Transcript Search (IVF_FLAT)- **Indexing Script**: `transcript/milvus_transcript_init.py`

cd indexing\visual && python milvus_database_init.py

cd indexing\transcript && python milvus_transcript_init.py- **nlist**: 1024 clusters (optimal for ~90K vectors)  - **Search Module**: Used by `services/search-api/transcript/`

cd indexing && python scripts\check_milvus.py

```- **Metric**: COSINE similarity


- **Processing**: 1000 records/batch## 🔧 Maintenance



## 📈 Expected Performance### Add New Embeddings



- **Visual search**: 50-200ms per query (top-100)```powershell

- **Transcript search**: 20-100ms per query (top-100)cd visual

- **Indexing time**: Visual ~2hrs, Transcript ~30secpython add_new_embeddings.py

```

## 🛠️ Troubleshooting

### Check Database Status

**Milvus not running**: `docker-compose up -d` in `indexing/docker`

**Path errors**: Update `DataPaths` in `milvus_database_init.py````powershell

**Out of memory**: Reduce `BATCH_SIZE` from 1000 to 500cd docker

docker-compose ps

See full documentation in this directory for detailed troubleshooting.```


### View Logs

```powershell
cd docker
docker-compose logs standalone
```

### Stop Database

```powershell
cd docker
docker-compose down
```

## 📝 Notes

- All database data is stored in `docker/volumes/` (gitignored)
- Embeddings files (`.npy`) should be available before indexing
- Connection details: `localhost:19530`

## 🔗 Related

- **Search API**: `../services/search-api/` - Uses these databases for search
- **Docker Setup**: `docker/` - Database infrastructure
- **Visual Search**: `visual/` - Visual embeddings management
- **Transcript Search**: `transcript/` - Transcript embeddings management
