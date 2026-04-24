# Search API Service# AIC Challenge 2025 - Milvus-Based Search Service Setup



FastAPI-based search service combining visual and transcript search using Milvus vector database.This guide explains how to set up and run the Milvus-based search service that combines both visual and transcript search capabilities.



## 🚀 Quick Start## Prerequisites



```bash### 1. Install Docker Desktop

cd services\search-api

python app.py1. Download Docker Desktop from [https://www.docker.com/products/docker-desktop/](https://www.docker.com/products/docker-desktop/)

```2. Install Docker Desktop following the setup wizard

3. Restart your computer if prompted

- Service: http://localhost:80004. Verify installation:

- API Docs: http://localhost:8000/docs   ```powershell

   docker --version

## 📡 API Endpoints   docker-compose --version

   ```

| Endpoint | Method | Purpose |

|----------|--------|---------|### 2. Install Python Dependencies

| `/health` | GET | Service status |

| `/search/visual` | POST | Visual keyframe search |```powershell

| `/search/transcript` | POST | Transcript text search |pip install pymilvus sentence-transformers transformers torch faiss-cpu pandas tqdm fastapi uvicorn

| `/search/temporal` | POST | Sequential event search |```

| `/search/rerank` | POST | Rerank by specific frame |

## Setup Process

## 🧪 Example Usage

### Step 1: Start Milvus Database Services

### Visual Search

```bashNavigate to the database setup directory and start the required services:

curl -X POST "http://localhost:8000/search/visual" ^

  -H "Content-Type: application/json" ^```powershell

  -d "{\"query\": \"a person walking\", \"top_k\": 10}"cd backend\database_setup

```docker-compose up -d etcd minio standalone

```

### Transcript Search

```bashWait for all services to start (you can check with `docker ps`).

curl -X POST "http://localhost:8000/search/transcript" ^

  -H "Content-Type: application/json" ^### Step 2: Prepare Your Data

  -d "{\"query_text\": \"hello\", \"top_k\": 10}"

```Ensure you have the following data structure:



## ⚙️ Configuration#### For Visual Search:



Auto-configured from indexing. Manual config in:- PE-Core feature embeddings in: `data/PE-Core-bigG-14-448/`

- `milvus_config.json` - Visual search- Keyframe images in: `data/renamed_keyframes/`

- `transcript_milvus_config.json` - Transcript search

#### For Transcript Search:

## 🐛 Troubleshooting

- `backend/transcript_query/embeddings.json` - Contains transcript embeddings

**Milvus connection failed:**- `backend/transcript_query/data/timestamp_mappings/` - Contains CSV files mapping timestamps to frame IDs

```bash

docker ps | findstr milvus  # Check if running### Step 3: Initialize Databases

cd indexing\docker && docker-compose up -d

```#### Initialize Visual Search Database (if needed):



**Collection not found:**```powershell

```bashcd backend\database_setup

# Run indexing firstpython milvus_database_init.py

cd indexing\visual && python milvus_database_init.py```

```

#### Initialize Transcript Search Database:

See [API documentation](http://localhost:8000/docs) for detailed endpoint specs.

```powershell
cd backend\database_setup
python milvus_transcript_init.py
```

### Step 4: Start the Combined Search Service

```powershell
cd backend
python combined_search_service_milvus.py
```

Or with custom options:

```powershell
# Custom port
python combined_search_service_milvus.py --port 8080

# CPU-only mode
python combined_search_service_milvus.py --cpu-only
```

## API Endpoints

Once the service is running, you can access:

- **Health Check**: `GET http://localhost:8000/health`
- **Service Info**: `GET http://localhost:8000/info`
- **Visual Search**: `POST http://localhost:8000/search/visual`
- **Transcript Search**: `POST http://localhost:8000/search/transcript`
- **API Documentation**: `http://localhost:8000/docs`

### Transcript Search Response Example

```json
{
  "query": "người đi bộ trong công viên",
  "filter": "hoàng văn cường",
  "results": [
    {
      "video_id": "K01_V001",
      "text": "người đi bộ trong công viên với hoàng văn cường",
      "frame_ids": [1234, 1235, 1236],
      "start_time": 45.2,
      "end_time": 48.7,
      "score": 0.95
    }
  ],
  "total_results": 1,
  "search_time_ms": 145.2
}
```

### Example API Usage

#### Visual Search:

```json
POST /search/visual
{
    "query": "a person walking in the park",
    "top_k": 10
}
```

#### Transcript Search:

```json
POST /search/transcript
{
    "query_text": "người đi bộ trong công viên",
    "filter_text": "hoàng văn cường",
    "top_k": 10
}
```

**Note:**

- `query_text` is for semantic search (can be empty)
- `filter_text` is for text filtering (can be empty)
- Both fields are case-insensitive (all text is lowercased before search)

## Key Differences from FAISS Version

### Advantages of Milvus:

1. **Scalability**: Better performance with large datasets
2. **Concurrent Access**: Multiple clients can search simultaneously
3. **Memory Management**: More efficient memory usage
4. **Index Options**: Multiple index types for different use cases
5. **Persistence**: Data survives service restarts
6. **Metadata Support**: Rich metadata filtering capabilities

### Migration Benefits:

- **Faster Search**: Optimized vector similarity search
- **Better Reliability**: Database-backed persistence
- **Easier Scaling**: Can handle larger datasets
- **Concurrent Users**: Multiple search requests simultaneously

## Troubleshooting

### Common Issues:

1. **Docker not running**: Ensure Docker Desktop is started
2. **Port conflicts**: Use `--port` to specify different port
3. **Memory issues**: Use `--cpu-only` flag for lower memory usage
4. **Milvus connection failed**: Check if `docker-compose up -d` completed successfully
5. **Missing data files**: Verify `embeddings.json` and keyframe mapping files exist

### Check Service Status:

```powershell
# Check if Milvus is running
docker ps

# Check service health
curl http://localhost:8000/health

# View logs
docker-compose logs
```

## Performance Notes

- First startup may take 60-90 seconds to load models
- Milvus provides better performance than FAISS for concurrent searches
- Use GPU mode for faster text encoding (remove `--cpu-only`)
- Index creation improves search speed after initial data load

## Files Created

This setup creates the following new files:

- `backend/database_setup/milvus_transcript_init.py` - Transcript database initialization
- `backend/transcript_query/milvus_transcript_query.py` - Milvus-based transcript search
- `backend/combined_search_service_milvus.py` - Updated combined service
- `backend/transcript_milvus_config.json` - Transcript database configuration

The original FAISS-based files remain unchanged for backward compatibility.
