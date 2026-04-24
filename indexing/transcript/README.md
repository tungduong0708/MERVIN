## 📄 README.md

````markdown
# 🎬 Video Transcript Search Service (Milvus + FastAPI)

Dự án này cung cấp một dịch vụ API cho phép tìm kiếm các câu trong transcript video dựa trên **semantic search**.  
Hệ thống sử dụng:
- [SentenceTransformers](https://www.sbert.net/) (`dangvantuan/vietnamese-embedding`) để encode query.
- [Milvus](https://milvus.io/) để lưu trữ & tìm kiếm vector.
- [FastAPI](https://fastapi.tiangolo.com/) để cung cấp API.

---

## ⚙️ Yêu cầu hệ thống

- Python 3.9+ (đã test với 3.11)
- Milvus (chạy bằng `docker-compose` hoặc Milvus Lite)

---

## 📦 Cài đặt

Clone project và cài thư viện:

```bash
cd transcript_filter
pip install -r requirements.txt
````

---

## 🚀 Chuẩn bị Milvus

### Cách 1: Dùng Docker Compose (khuyến nghị)

Vào `setup-db` chứa `docker-compose.yml` (ở thư mục gốc project):

Chạy Milvus:

```bash
docker-compose up -d
```

Kiểm tra container:

```bash
docker ps
```

---

## 📂 Chuẩn bị dữ liệu

Đặt file transcript embedding vào thư mục gốc project (`transcript_filter`):

```
transcript_sent_embeddings_semantic_chunking.json
```

---

## 📥 Nạp dữ liệu vào Milvus

Chạy script ingest:

```bash
python app/ingest.py
```

Script sẽ:

* Tạo collection `video_embeddings` nếu chưa có.
* Đọc file JSON, chia nhỏ batch để insert.
* Tạo index và load dữ liệu.

---

## 🌐 Chạy API service

```bash
uvicorn app.main:app --host 0.0.0.0 --port 8000 --reload
```

Mở Swagger UI để test:

👉 [http://localhost:8000/docs](http://localhost:8000/docs)

---

## 🔍 Ví dụ query

API endpoint:

```
POST /search/transcript
```

Ví dụ với `curl`:

```bash
curl -X POST "http://localhost:8000/search/transcript" \
  -H "Content-Type: application/json" \
  -d '{
    "query_text": "thời tiết hôm nay tại Hà Nội",
    "filter_text": "",
    "top_k": 5
  }'
```

Kết quả:

```json
{
  "query": "thời tiết hôm nay tại Hà Nội",
  "filter": "",
  "top_k": 5,
  "results": [
    {
      "video_id": "L01_V001",
      "text": "Dự báo thời tiết Hà Nội hôm nay...",
      "frame_ids": [1234, 1235, 1236],
      "start_time": 45.2,
      "end_time": 48.7,
      "score": 0.89
    }
  ],
  "total_results": 5,
  "search_time_ms": 52.3
}
```

---

## 📌 Ghi chú

* Nếu muốn nạp lại dữ liệu, bạn có thể **drop collection** cũ trong Milvus rồi chạy lại `ingest.py`.
* Nếu gặp lỗi `grpc: received message larger than max`, hãy giảm `BATCH_SIZE` trong `app/ingest.py`.
