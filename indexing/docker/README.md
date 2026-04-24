# Milvus Database Setup

This directory contains the Docker Compose configuration to run Milvus vector database with its dependencies.

## 🚀 Quick Start

### Start Milvus Database

```powershell
# Start all Milvus services (etcd, minio, standalone)
docker-compose up -d

# Or start specific services only
docker-compose up -d etcd minio standalone
```

### Stop Milvus Database

```powershell
docker-compose down
```

### Check Status

```powershell
docker-compose ps
```

## 📦 Services

This Docker Compose file includes:

1. **etcd** (port: 2379) - Metadata storage
2. **minio** (port: 9000) - Object storage for vectors
3. **standalone** (port: 19530, 9091) - Milvus standalone server

## 📁 Data Storage

All data is stored in the `volumes/` directory:
- `volumes/etcd/` - etcd metadata
- `volumes/minio/` - MinIO object storage
- `volumes/milvus/` - Milvus data files

⚠️ **Important**: The `volumes/` directory is gitignored and should not be committed.

## 🔧 Configuration

### Milvus Connection

- **Host**: `localhost`
- **Port**: `19530`

### MinIO Credentials

- **Access Key**: `minioadmin`
- **Secret Key**: `minioadmin`

## 📊 Database Initialization

After starting Milvus, you need to initialize the databases:

### Visual Embeddings Database

```powershell
# Navigate to visual indexing directory
cd ..\visual

# Run initialization script
python milvus_database_init.py
```

This creates the `pe_features` collection for visual search.

### Transcript Embeddings Database

```powershell
# Navigate to transcript indexing directory
cd ..\transcript

# Run initialization script
python milvus_transcript_init.py
```

This creates the `transcript_embeddings` collection for transcript search.

## 🔍 Verify Installation

```powershell
# Check if Milvus is accessible
Test-NetConnection -ComputerName localhost -Port 19530

# Or use Python
python -c "from pymilvus import connections; connections.connect('default', host='localhost', port='19530'); print('✅ Connected!')"
```

## 🐛 Troubleshooting

### Port Already in Use

If port 19530 is already in use, stop the existing Milvus instance:

```powershell
docker ps | Select-String milvus
docker stop milvus-standalone
```

### Reset Database

To completely reset the database:

```powershell
# Stop all services
docker-compose down

# Remove all data
Remove-Item volumes -Recurse -Force

# Start fresh
docker-compose up -d
```

### Check Logs

```powershell
# View logs for all services
docker-compose logs

# View logs for specific service
docker-compose logs standalone
docker-compose logs etcd
docker-compose logs minio
```

## 📚 Additional Resources

- [Milvus Documentation](https://milvus.io/docs)
- [Docker Compose Documentation](https://docs.docker.com/compose/)

## 🔗 Related Files

- **Visual Indexing**: `../visual/`
- **Transcript Indexing**: `../transcript/`
- **Search API**: `../../services/search-api/`
