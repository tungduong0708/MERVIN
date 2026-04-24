# 🎬 Video Summarization Search Service (Milvus + FastAPI)

Dự án này cung cấp dịch vụ API cho phép tìm kiếm các đoạn tóm tắt (summarization) của video dựa trên **semantic search**.

Hệ thống sử dụng:
- [SentenceTransformers](https://www.sbert.net/) (`dangvantuan/vietnamese-embedding`) để encode query.
- [Milvus](https://milvus.io/) để lưu trữ & tìm kiếm vector.
- [FastAPI](https://fastapi.tiangolo.com/) để cung cấp API.

---

## ⚙️ Yêu cầu hệ thống

- Python 3.9+ (đã test với 3.11)
- Milvus (chạy bằng `docker-compose`)
- Database: `aic_challenge_2025` (dùng chung với visual và transcript)

---

## 📦 Cài đặt

Clone project và cài thư viện:

```bash
cd indexing/summerization
pip install -r requirements.txt
```

---

## 🚀 Chuẩn bị Milvus

### Sử dụng Docker Compose (đã setup sẵn)

Vào thư mục `indexing/docker`:

```bash
cd ../docker
docker-compose up -d
```

Kiểm tra container:

```bash
docker ps
```

---

## 📂 Chuẩn bị dữ liệu

Dữ liệu tóm tắt đã được đặt sẵn tại:

```
services/search-api/summerization/summerization_embeddings.json
```

**Cấu trúc dữ liệu:**
```json
[
  {
    "video_id": "L21_V008",
    "sentence_id": 0,
    "text": "60 Giây_Sáng - Ngày 08082024...",
    "embedding": [0.123, 0.456, ...]  // 768 dimensions
  }
]
```

**Thống kê:**
- Tổng số: 48,039 summarization segments
- Embedding dimension: 768 (Vietnamese embedding model)
- Video coverage: L21-L30 batches

---

## 📥 Nạp dữ liệu vào Milvus

Chạy script initialization:

```bash
python milvus_summerization_init.py
```

Script sẽ:
- Kết nối tới Milvus database `aic_challenge_2025`
- Tạo collection `summerization_embeddings` nếu chưa có
- Đọc file JSON và nạp dữ liệu theo batch (1000 records/batch)
- Tạo index IVF_FLAT với COSINE similarity
- Load collection vào memory

**Output:**
```
============================================================
DATABASE STATISTICS
============================================================
Collection name: summerization_embeddings
Total entries: 48,039
Insertion time: ~25s
Average insertion speed: ~1900 entries/s
============================================================
```

---

## 🗄️ Milvus Schema

```python
Collection: "summerization_embeddings"

Fields:
  - id: INT64 (primary_key, auto_id=True)
  - video_id: VARCHAR(50)           # "L21_V008"
  - sentence_id: INT64              # 0, 1, 2, ...
  - text: VARCHAR(5000)             # Summarization text
  - embedding: FLOAT_VECTOR(768)   # Vietnamese embedding

Index: IVF_FLAT
  - metric_type: COSINE
  - nlist: 1024
```

---

## 🌐 Sử dụng API

API được tích hợp vào search service chính tại `services/search-api/app.py`

### Chạy API Service

```bash
cd ../../services/search-api
python app.py --port 8000
```

### API Endpoint

```
POST http://localhost:8000/search/summerization
```

**Request Body:**
```json
{
  "query_text": "thời tiết hôm nay",
  "filter_text": "",
  "top_k": 10
}
```

**Response:**
```json
{
  "query": "thời tiết hôm nay",
  "filter": "",
  "results": [
    {
      "video_id": "L21_V008",
      "sentence_id": 5,
      "text": "Dự báo thời tiết ngày 08/08/2024...",
      "score": 0.89
    }
  ],
  "total_results": 10,
  "search_time_ms": 45.2
}
```

---

## 🔍 Ví dụ Query

### 1. Semantic Search

```bash
curl -X POST "http://localhost:8000/search/summerization" \
  -H "Content-Type: application/json" \
  -d '{
    "query_text": "tin tức kinh tế việt nam",
    "top_k": 5
  }'
```

### 2. Filter Search

```bash
curl -X POST "http://localhost:8000/search/summerization" \
  -H "Content-Type: application/json" \
  -d '{
    "query_text": "",
    "filter_text": "chương trình 60 giây",
    "top_k": 10
  }'
```

### 3. Combined Search (Semantic + Filter)

```bash
curl -X POST "http://localhost:8000/search/summerization" \
  -H "Content-Type: application/json" \
  -d '{
    "query_text": "thời tiết",
    "filter_text": "hà nội",
    "top_k": 5
  }'
```

---

## 📊 So sánh với Transcript Search

| Feature | Summarization | Transcript |
|---------|---------------|------------|
| **Nội dung** | Tóm tắt video (brief summary) | Chi tiết từng câu nói |
| **Độ dài** | Ngắn gọn, súc tích | Đầy đủ, dài |
| **Số lượng** | 48,039 segments | 92,819 segments |
| **Use case** | Overview, quick search | Detailed search |
| **Frame info** | ❌ Không có | ✅ Có frame_ids |

---

## 🔧 Workflow

```
1. Data Preparation
   summerization_embeddings.json (48,039 segments)
   ↓
2. Indexing (chạy 1 lần)
   python milvus_summerization_init.py
   ↓
3. Milvus Collection
   Collection: summerization_embeddings
   Database: aic_challenge_2025
   ↓
4. Search API
   POST /search/summerization
   ↓
5. Results
   video_id + sentence_id + text + score
```

---

## 📝 Files Structure

```
indexing/summerization/
├── README.md                          # This file
├── requirements.txt                   # Dependencies
├── milvus_summerization_init.py      # Indexing script
└── milvus_summerization_init.log     # Log file (auto-generated)

services/search-api/summerization/
├── summerization_embeddings.json     # Data file (~1GB)
├── milvus_summerization_query.py     # Search helper
└── milvus_config.json                # Config (auto-generated)
```

---

## 📌 Ghi chú

### Nạp lại dữ liệu

Nếu muốn nạp lại dữ liệu:

```bash
python milvus_summerization_init.py
# Script sẽ hỏi có muốn drop collection cũ không
# Trả lời: yes
```

### Kiểm tra Collection

```python
from pymilvus import connections, Collection, db

connections.connect(host="localhost", port="19530")
db.using_database("aic_challenge_2025")

collection = Collection("summerization_embeddings")
print(f"Total entities: {collection.num_entities}")
# Output: Total entities: 48039
```

### Performance Tips

- **Batch size**: 1000 (đã tối ưu cho file ~1GB)
- **Index type**: IVF_FLAT (balance giữa speed và accuracy)
- **Metric**: COSINE (tốt cho Vietnamese embeddings)
- **Search time**: ~50ms cho top_k=10

---

## ❓ Troubleshooting

### Lỗi kết nối Milvus

```bash
# Kiểm tra Milvus đang chạy
docker ps | grep milvus

# Restart Milvus
cd indexing/docker
docker-compose restart
```

### Lỗi "Collection already exists"

```bash
# Drop collection cũ
python -c "
from pymilvus import connections, utility, db
connections.connect(host='localhost', port='19530')
db.using_database('aic_challenge_2025')
utility.drop_collection('summerization_embeddings')
print('Collection dropped')
"
```

### Lỗi memory khi insert

Giảm `BATCH_SIZE` trong `milvus_summerization_init.py`:

```python
BATCH_SIZE = 500  # Thay vì 1000
```

---

## ✅ Checklist

- [ ] Milvus đang chạy (`docker ps`)
- [ ] File data tồn tại (`services/search-api/summerization/summerization_embeddings.json`)
- [ ] Database `aic_challenge_2025` đã được tạo
- [ ] Collection `summerization_embeddings` có 48,039 entities
- [ ] API service đang chạy (`http://localhost:8000/health`)
- [ ] Test search endpoint (`curl` hoặc Swagger UI)

---

## 🎯 Next Steps

1. ✅ Hoàn thành indexing
2. ✅ Test search API
3. 🔄 Tích hợp vào frontend
4. 🔄 Kết hợp với visual search
5. 🔄 Optimize performance

---

**Author:** AIC Challenge 2025 Team  
**Date:** November 2025  
**Database:** `aic_challenge_2025` (shared with visual & transcript)
