# AIC-HCM Backend API Documentation

This document provides comprehensive API documentation for frontend development.

## Table of Contents

1. [Search API Service](#search-api-service)
2. [Keyframe Server](#keyframe-server)
3. [Frame Extraction Service](#frame-extraction-service)
4. [Image Server](#image-server)

---

## Search API Service

**Base URL:** `http://27.64.24.96:8000`

The main search service providing visual search, transcript search, and summarization search capabilities using Milvus as the backend.

### Health Check

#### `GET /health`

Check the health status of all search services.

**Response:**

```json
{
  "status": "healthy" | "partial" | "unhealthy",
  "visual_search": true | false,
  "transcript_search": true | false,
  "summerization_search": true | false,
  "message": "All services operational"
}
```

---

### Service Information

#### `GET /info`

Get service information and available features.

**Response:**

```json
{
  "service": "Combined AIC Search API (Milvus)",
  "version": "2.0.0",
  "features": {
    "visual_search": true,
    "transcript_search": true,
    "summerization_search": true,
    "backend": "Milvus"
  },
  "endpoints": [
    "/health",
    "/info",
    "/search/visual",
    "/search/transcript",
    "/search/summerization",
    "/search"
  ]
}
```

---

### Visual Search

#### `POST /search/visual`

Perform semantic visual search using text query.

**Request Body:**

```json
{
  "query": "string (required, 1-500 chars)",
  "top_k": 100 // optional, 1-10000, default: 100
}
```

**Response:**

```json
{
  "query": "search query text",
  "results": [
    {
      "video_id": "K01_V001",
      "frame_id": "000123"
    }
  ],
  "total_results": 100,
  "search_time_ms": 150.5
}
```

**Example:**

```javascript
fetch("http://27.64.24.96:8000/search/visual", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    query: "person walking in the park",
    top_k: 50,
  }),
});
```

---

### Legacy Search

#### `POST /search`

Legacy search endpoint (defaults to visual search). Same as `/search/visual`.

---

### Rerank Search

#### `POST /search/rerank`

Rerank search results based on a specific frame's visual embedding.

**Request Body:**

```json
{
  "video_id": "K01_V001", // required
  "frame_id": "000123", // required
  "top_k": 100 // optional, 1-10000, default: 100
}
```

**Response:**

```json
{
  "query": "Rerank by K01_V001:000123",
  "results": [
    {
      "video_id": "K01_V002",
      "frame_id": "000456"
    }
  ],
  "total_results": 100,
  "search_time_ms": 200.5
}
```

---

### Temporal Search

#### `POST /search/temporal`

Find videos where event 1 appears before event 2 (temporal sequence search).

**Request Body:**

```json
{
  "query1": "string (required, 1-500 chars)", // Text query for first scene (event 1)
  "query2": "string (required, 1-500 chars)", // Text query for second scene (event 2)
  "top_k": 100, // optional, 1-1000, default: 100
  "max_frame_distance": 9000 // optional, 1-50000, default: 9000 (~5 mins at 30fps)
}
```

**Response:**

```json
{
  "query": "event 1 query → event 2 query",
  "results": [
    {
      "video_id": "K01_V001",
      "frame_id": "000123"
    }
  ],
  "total_results": 100,
  "search_time_ms": 500.5
}
```

**Example:**

```javascript
fetch("http://27.64.24.96:8000/search/temporal", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    query1: "person entering a building",
    query2: "person sitting at a desk",
    top_k: 50,
    max_frame_distance: 9000,
  }),
});
```

---

### Transcript Search

#### `POST /search/transcript`

Search video transcripts with semantic search and optional text filtering.

**Request Body:**

```json
{
  "query_text": "string (0-500 chars)", // Semantic query (optional)
  "filter_text": "string (0-500 chars)", // Text filter (optional)
  "top_k": 100 // optional, 1-1000, default: 100
}
```

> **Note:** At least one of `query_text` or `filter_text` must be provided.

**Response:**

```json
{
  "query": "search query",
  "filter": "filter text",
  "results": [
    {
      "video_id": "K01_V001",
      "text": "transcript text content",
      "frame_ids": [1234, 1256, 1278],
      "start_time": 41.2,
      "end_time": 45.8,
      "score": 0.85
    }
  ],
  "total_results": 50,
  "search_time_ms": 100.5
}
```

**Usage Examples:**

```javascript
// Semantic search only
fetch("http://27.64.24.96:8000/search/transcript", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    query_text: "người đi bộ trong công viên",
    filter_text: "",
    top_k: 10,
  }),
});

// Text filter only
fetch("http://27.64.24.96:8000/search/transcript", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    query_text: "",
    filter_text: "xe hơi",
    top_k: 10,
  }),
});

// Combined semantic + filter
fetch("http://27.64.24.96:8000/search/transcript", {
  method: "POST",
  headers: { "Content-Type": "application/json" },
  body: JSON.stringify({
    query_text: "người đi bộ",
    filter_text: "công viên",
    top_k: 10,
  }),
});
```

---

### Summarization Search

#### `POST /search/summerization`

Search video summarizations with semantic search and optional text filtering.

**Request Body:**

```json
{
  "query_text": "string (0-500 chars)", // Semantic query (optional)
  "filter_text": "string (0-500 chars)", // Text filter (optional)
  "top_k": 100 // optional, 1-1000, default: 100
}
```

> **Note:** At least one of `query_text` or `filter_text` must be provided.

**Response:**

```json
{
  "query": "search query",
  "filter": "filter text",
  "results": [
    {
      "video_id": "K01_V001",
      "sentence_id": 5,
      "text": "summarization text content",
      "score": 0.92
    }
  ],
  "total_results": 30,
  "search_time_ms": 80.5
}
```

---

## Keyframe Server

**Base URL:** `http://27.64.24.96:3001`

Serves keyframe images and video content with frame extraction capabilities.

### Health Check

#### `GET /health`

**Response:**

```json
{
  "status": "ok",
  "message": "Keyframe server is running"
}
```

---

### Get Keyframe Image (Static)

#### `GET /keyframes/:type`

Serve cached keyframe images from the keyframes directory.

**Parameters:**

| Parameter | Type   | Location | Description                                                 |
| --------- | ------ | -------- | ----------------------------------------------------------- |
| `type`    | string | path     | Type identifier (e.g., "k")                                 |
| `path`    | string | query    | Relative path to keyframe (e.g., `K01/K01_V001/000123.jpg`) |

**Example:**

```
GET http://27.64.24.96:3001/keyframes/k?path=K01/K01_V001/000123.jpg
```

**Response:** Image file (JPEG)

---

### Get Frame (With Extraction Fallback)

#### `GET /frame`

Get a frame image. First checks cached keyframes, then extracts from video if not cached.

**Query Parameters:**

| Parameter | Type    | Required | Default | Description                                                             |
| --------- | ------- | -------- | ------- | ----------------------------------------------------------------------- |
| `path`    | string  | Yes      | -       | Video filename (e.g., `K02_V005.mp4`)                                   |
| `index`   | integer | Yes      | -       | Frame index (0-based)                                                   |
| `method`  | string  | No       | `fast`  | Extraction method: `fast` (timestamp-based) or `exact` (frame-accurate) |

**Example:**

```
GET http://27.64.24.96:3001/frame?path=K02_V005.mp4&index=10147&method=fast
```

**Response:** Image file (JPEG)

**Notes:**

- `fast` method: Computes timestamp via FPS, uses keyframe seek (faster)
- `exact` method: Uses frame index selection filter (slower but accurate)

---

### Video Streaming

#### `GET /video`

Stream video content with range request support for seeking.

**Query Parameters:**

| Parameter | Type   | Required     | Description                                           |
| --------- | ------ | ------------ | ----------------------------------------------------- |
| `path`    | string | One required | Relative path (e.g., `Videos_K01/video/K01_V001.mp4`) |
| `video`   | string | One required | Video ID (e.g., `K01_V001`)                           |

**Examples:**

```
GET http://27.64.24.96:3001/video?video=K01_V001
GET http://27.64.24.96:3001/video?path=Videos_K01/video/K01_V001.mp4
```

**Response:** Video stream (MP4) with range request support

**Headers Supported:**

- `Range`: For partial content requests (video seeking)

---

### Video Information

#### `GET /video/info`

Get metadata about a video file.

**Query Parameters:**

| Parameter | Type   | Required     | Description                 |
| --------- | ------ | ------------ | --------------------------- |
| `path`    | string | One required | Relative path to video      |
| `video`   | string | One required | Video ID (e.g., `K01_V001`) |

**Response:**

```json
{
  "path": "Videos_K01/video/K01_V001.mp4",
  "size": 123456789,
  "created": "2024-01-15T10:30:00.000Z",
  "modified": "2024-01-15T10:30:00.000Z",
  "url": "http://27.64.24.96:3001/video?video=K01_V001"
}
```

---

### Video Metadata (Alternative)

#### `GET /metadata`

Get video metadata in a simplified format (used by FrameServerVideoPlayer component).

**Query Parameters:**

| Parameter | Type   | Required | Description            |
| --------- | ------ | -------- | ---------------------- |
| `path`    | string | Yes      | Relative path to video |

**Response:**

```json
{
  "path": "Videos_K01/video/K01_V001.mp4",
  "size": 123456789,
  "duration": null,
  "fps": 30,
  "exists": true
}
```

---

## Frame Extraction Service

**Base URL:** `http://27.64.24.96:8001` (configurable)

Extracts frames from videos using FFmpeg.

### Health Check

#### `GET /health`

**Response:**

```json
{
  "status": "ok"
}
```

---

### Get Image

#### `GET /image`

Serve static image files (jpg/png).

**Query Parameters:**

| Parameter | Type   | Required | Description                    |
| --------- | ------ | -------- | ------------------------------ |
| `path`    | string | Yes      | Relative path under video root |

**Example:**

```
GET http://27.64.24.96:8001/image?path=thumbnails/thumb001.jpg
```

**Response:** Image file (JPEG/PNG)

---

### Get Video Metadata

#### `GET /metadata`

Get video file metadata using FFprobe.

**Query Parameters:**

| Parameter | Type   | Required | Description                                                     |
| --------- | ------ | -------- | --------------------------------------------------------------- |
| `path`    | string | Yes      | Relative path to video (e.g., `movie.mp4` or `subdir/clip.mkv`) |

**Response:**

```json
{
  "fps": 30.0,
  "duration": 125.5,
  "width": 1920,
  "height": 1080,
  "codec": "h264"
}
```

---

### Extract Frame

#### `GET /frame`

Extract a single frame from a video as JPEG.

**Query Parameters:**

| Parameter | Type    | Required     | Description                                     |
| --------- | ------- | ------------ | ----------------------------------------------- |
| `path`    | string  | Yes          | Relative path to video                          |
| `t`       | string  | One required | Timestamp in seconds or `HH:MM:SS[.xxx]` format |
| `index`   | integer | One required | Frame index (0-based)                           |
| `method`  | string  | No           | `fast` (default) or `exact` when using `index`  |

> **Note:** Provide either `t` OR `index`, not both.

**Examples:**

```
# By timestamp
GET http://27.64.24.96:8001/frame?path=video.mp4&t=12.5
GET http://27.64.24.96:8001/frame?path=video.mp4&t=00:01:12.345

# By frame index (fast method - timestamp-based)
GET http://27.64.24.96:8001/frame?path=video.mp4&index=300&method=fast

# By frame index (exact method - frame-accurate but slower)
GET http://27.64.24.96:8001/frame?path=video.mp4&index=300&method=exact
```

**Response:** Image file (JPEG)

---

## Image Server

**Base URL:** `http://27.64.24.96:8000`

Simple static image server.

### Serve Images

#### `GET /images/:filename`

Serve static image files from the images directory.

**Example:**

```
GET http://27.64.24.96:8000/images/example.jpg
```

**Response:** Image file

---

### List Images

#### `GET /list`

List all available images in the images directory.

**Response:**

```json
["image1.jpg", "image2.png", "image3.gif"]
```

---

## Error Responses

All services return consistent error responses:

### 400 Bad Request

```json
{
  "detail": "Error description"
}
```

### 404 Not Found

```json
{
  "error": "Resource not found",
  "detail": "Additional information"
}
```

### 500 Internal Server Error

```json
{
  "detail": "Internal server error description"
}
```

### 503 Service Unavailable

```json
{
  "detail": "Service not available"
}
```

---

## Common Data Types

### Video ID Format

- Format: `K{batch}_{video_number}` (e.g., `K01_V001`, `K02_V015`)
- Batch: `K01`, `K02`, `K03`, etc.
- Video number: `V001` - `V031` (varies by batch)

### Frame ID Format

- Format: 6-digit zero-padded number (e.g., `000123`, `010147`)
- Represents frame index in the video (0-based)

### Keyframe Path Format

- Format: `{batch}/{video_id}/{frame_id}.jpg`
- Example: `K01/K01_V001/000123.jpg`

---

## CORS Configuration

All services are configured with CORS enabled:

```javascript
{
  "Access-Control-Allow-Origin": "*",
  "Access-Control-Allow-Methods": "*",
  "Access-Control-Allow-Headers": "*"
}
```

---

## Frontend Integration Examples

### Search and Display Results

```typescript
interface SearchResult {
  video_id: string;
  frame_id: string;
}

interface SearchResponse {
  query: string;
  results: SearchResult[];
  total_results: number;
  search_time_ms: number;
}

async function searchVisual(
  query: string,
  topK: number = 100
): Promise<SearchResponse> {
  const response = await fetch("http://27.64.24.96:8000/search/visual", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ query, top_k: topK }),
  });
  return response.json();
}

// Get keyframe URL
function getKeyframeUrl(videoId: string, frameId: string): string {
  const batch = videoId.split("_")[0]; // K01_V001 -> K01
  return `http://27.64.24.96:3001/keyframes/k?path=${batch}/${videoId}/${frameId}.jpg`;
}

// Get video stream URL
function getVideoUrl(videoId: string): string {
  return `http://27.64.24.96:3001/video?video=${videoId}`;
}
```

### Transcript Search with Filtering

```typescript
interface TranscriptResult {
  video_id: string;
  text: string;
  frame_ids: number[];
  start_time: number;
  end_time: number;
  score: number;
}

async function searchTranscript(
  queryText: string,
  filterText: string = "",
  topK: number = 100
): Promise<TranscriptResult[]> {
  const response = await fetch("http://27.64.24.96:8000/search/transcript", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({
      query_text: queryText,
      filter_text: filterText,
      top_k: topK,
    }),
  });
  const data = await response.json();
  return data.results;
}
```

---

## Service Ports Summary

| Service          | Port | Description                                             |
| ---------------- | ---- | ------------------------------------------------------- |
| Search API       | 8000 | Main search service (visual, transcript, summarization) |
| Keyframe Server  | 3001 | Keyframes, videos, and frame extraction                 |
| Frame Extraction | 8001 | FFmpeg-based frame extraction (Docker)                  |
| Image Server     | 8000 | Static image serving                                    |

---

## Quick Start for Frontend Development

1. **Start the Search API:**

   ```bash
   cd services/search-api
   python app.py --port 8000
   ```

2. **Start the Keyframe Server:**

   ```bash
   cd services/keyframe-server
   npm start
   # or use: start-keyframe-server.bat
   ```

3. **Test connectivity:**
   ```bash
   curl http://27.64.24.96:8000/health
   curl http://27.64.24.96:3001/health
   ```
