# 🎬 Frame Extraction Server

Một dịch vụ **FastAPI** đơn giản chạy trong Docker, cho phép bạn trích xuất **frame cụ thể từ video** thông qua HTTP API.  
Phù hợp để chạy như backend service cho frontend app.

---

## 📂 Cấu trúc dự án

```

frame-server/
├─ Dockerfile
├─ requirements.txt
└─ app/
├─ **init**.py
├─ main.py
└─ utils.py

````

---

## 🚀 Build Docker Image

Từ thư mục gốc (`frame-server/`):

```powershell
docker build -t frame-server:latest .
````

---

## 🖥️ Run Container

Giả sử video được lưu trong `D:\Videos`, bạn có thể mount vào container:

```powershell
docker run -d --name frame-server `
  -p 8000:8000 `
  -v D:\Videos:/videos:ro `
  frame-server:latest
```

* `-p 8000:8000` → publish API trên `http://localhost:8000`
* `-v D:\Videos:/videos:ro` → mount thư mục video vào container tại `/videos` (read-only)

---

## 🔍 API Endpoints

### Health check

```http
GET /health
```

👉 Trả về `{ "status": "ok" }`

---

### Metadata video

```http
GET /metadata?path=<filename>
```

Ví dụ:

```http
GET http://localhost:8000/metadata?path=myvideo.mp4
```

Response:

```json
{"width":1280,"height":720,"fps":30.0,"nb_frames":901,"duration":30.526667}
```

---

### Trích xuất frame

```http
GET /frame?path=<filename>&t=<seconds>
```

Ví dụ:

```powershell
curl "http://localhost:8000/frame?path=myvideo.mp4&t=10" --output frame.jpg
```

👉 Lưu frame tại giây thứ 10 ra file `frame.jpg`.

Ví dụ lấy frame index 100:
```powershell
curl "http://localhost:8000/frame?path=myvideo.mp4&index=100" --output frame100.jpg
```

Lưu ý trong powershell, đổi --output thành -OutFile để có thể test.

---

## 🧹 Quản lý container

* Dừng container:

  ```powershell
  docker stop frame-server
  ```
* Xóa container:

  ```powershell
  docker rm frame-server
  ```

---

## 📌 Lưu ý

* Chỉ cần mount thư mục video (`D:\Videos`) khi run container, không cần copy video vào trong image.
* API backend này có thể được host trên máy bất kỳ và dùng frontend gọi qua HTTP.
