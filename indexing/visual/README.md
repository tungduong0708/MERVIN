# Milvus Database Initialization for AIC Challenge 2025

This module provides a standalone script to initialize a Milvus vector database using PE-Core-bigG-14-448 feature embeddings extracted from keyframes. The database is optimized for VBS (Video Browser Showdown) style text search challenges.

## Features

- **Vector Database**: Milvus-powered similarity search
- **Feature Embeddings**: PE-Core-bigG-14-448 (1280-dimensional)
- **Data Organization**: Structured by batches (L21-L30), videos, and keyframes
- **Search Optimization**: Cosine similarity with IVF_FLAT indexing
- **Memory Efficient**: Batch processing for large datasets
- **VBS Ready**: Optimized for text-to-video search challenges

## Prerequisites

1. **Milvus Server**: Ensure Milvus is running
   ```bash
   # Option 1: Docker (Recommended for development)
   docker run -d --name milvus-standalone -p 19530:19530 -p 9091:9091 milvusdb/milvus:latest
   
   # Option 2: Milvus Lite (Lightweight)
   pip install milvus-lite
   ```

2. **Python Dependencies**:
   ```bash
   pip install -r requirements.txt
   ```

3. **Data Structure**: Ensure your data is organized as:
   ```
   data/
   ├── PE-Core-bigG-14-448/          # Feature embeddings (.npy files)
   │   ├── L21/
   │   │   ├── L21_V001/
   │   │   │   ├── 0.npy
   │   │   │   ├── 1131.npy
   │   │   │   └── ...
   │   │   └── ...
   │   └── L22-L30/...
   └── renamed_keyframes/            # Corresponding keyframe images (.jpg files)
       ├── L21/
       │   ├── L21_V001/
       │   │   ├── 0.jpg
       │   │   ├── 1131.jpg
       │   │   └── ...
       │   └── ...
       └── L22-L30/...
   ```

## Usage

### Basic Usage
```bash
python milvus_database_init.py
```

### Configuration
Edit the configuration classes in the script:

```python
class MilvusConfig:
    MILVUS_HOST = "localhost"        # Milvus server host
    MILVUS_PORT = "19530"           # Milvus server port
    DATABASE_NAME = "aic_challenge_2025"
    COLLECTION_NAME = "pe_features"
    FEATURE_DIM = 1280              # PE-Core-bigG-14-448 dimension
    INDEX_TYPE = "IVF_FLAT"         # Index type for search
    METRIC_TYPE = "COSINE"          # Similarity metric
    NLIST = 2048                    # Clustering parameter
    BATCH_SIZE = 1000               # Records per insertion batch

class DataPaths:
    BASE_DIR = Path("f:/Repositories/AIC-HCMC-2025")
    PE_FEATURES_PATH = BASE_DIR / "data" / "PE-Core-bigG-14-448"
    KEYFRAMES_PATH = BASE_DIR / "data" / "renamed_keyframes"
```

## Database Schema

The script creates a collection with the following fields:

| Field Name        | Type         | Description                        |
| ----------------- | ------------ | ---------------------------------- |
| `id`              | INT64        | Primary key (auto-generated)       |
| `keyframe_id`     | VARCHAR(100) | Unique keyframe identifier         |
| `batch`           | VARCHAR(10)  | Batch identifier (L21, L22, etc.)  |
| `video_id`        | VARCHAR(50)  | Video identifier (L21_V001, etc.)  |
| `keyframe_number` | INT64        | Frame number in video              |
| `keyframe_path`   | VARCHAR(500) | Path to original keyframe image    |
| `feature_path`    | VARCHAR(500) | Path to feature embedding file     |
| `pe_features`     | FLOAT_VECTOR | 1280-dimensional PE feature vector |

## Performance Optimization

### Index Configuration
- **Type**: IVF_FLAT for balanced speed and accuracy
- **Metric**: COSINE similarity for semantic search
- **NLIST**: 2048 clusters for optimal partitioning

### Memory Management
- **Batch Processing**: 1000 records per batch (configurable)
- **Float32 Precision**: Optimized for Milvus performance
- **Progressive Loading**: Handles large datasets efficiently

## Output Files

1. **milvus_config.json**: Database configuration for search applications
2. **milvus_init.log**: Detailed initialization log

## Troubleshooting

### Common Issues

1. **Connection Failed**:
   ```
   Error: Failed to connect to Milvus
   Solution: Check if Milvus server is running on localhost:19530
   ```

2. **Out of Memory**:
   ```
   Error: Memory allocation failed
   Solution: Reduce BATCH_SIZE in MilvusConfig class
   ```

3. **Missing Feature Files**:
   ```
   Error: No feature files found
   Solution: Verify PE-Core-bigG-14-448 path contains L21-L30 directories
   ```

4. **Dimension Mismatch**:
   ```
   Error: Feature dimension mismatch
   Solution: Verify PE-Core features are 1280-dimensional
   ```

### Performance Tips

1. **SSD Storage**: Use SSD for faster I/O during insertion
2. **Memory**: Ensure sufficient RAM (8GB+ recommended)
3. **Batch Size**: Adjust based on available memory
4. **GPU**: Use GPU-enabled Milvus for faster indexing (if available)

## Next Steps

After successful initialization:

1. **Create Search Application**: Develop a separate search script using the generated `milvus_config.json`
2. **Text Encoding**: Implement PE-Core text encoding for query processing
3. **VBS Interface**: Build user interface for text search challenges
4. **Performance Tuning**: Optimize search parameters based on use case

## Example Search Integration

```python
# In your search application
import json
from pymilvus import connections, Collection, db

# Load configuration
with open('milvus_config.json', 'r') as f:
    config = json.load(f)

# Connect to database
connections.connect("default", host=config['milvus_host'], port=config['milvus_port'])
db.using_database(config['database_name'])
collection = Collection(config['collection_name'])
collection.load()

# Now ready for text search queries!
```

## License

Part of AIC Challenge 2025 submission. See project LICENSE for details.
