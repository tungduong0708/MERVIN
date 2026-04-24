import os
from pathlib import Path
from fastapi import FastAPI, Query, HTTPException
from fastapi.responses import Response, JSONResponse, FileResponse
from .utils import ffprobe_metadata, extract_frame_at_time_bytes, extract_frame_by_index_exact_bytes
import uvicorn

app = FastAPI(title="Frame Extractor")

# Root folder inside container where host's video dir is mounted
VIDEO_ROOT = Path(os.environ.get("VIDEO_ROOT", "/videos")).resolve()

def _secure_resolve_rel(rel_path: str) -> Path:
    """
    Resolve a user-provided relative path under VIDEO_ROOT.
    Prevent path traversal and absolute paths.
    """
    if not rel_path or os.path.isabs(rel_path):
        raise HTTPException(status_code=400, detail="path must be a relative path under video root")
    candidate = (VIDEO_ROOT / rel_path).resolve()
    try:
        # will raise ValueError if not subpath
        candidate.relative_to(VIDEO_ROOT)
    except Exception:
        raise HTTPException(status_code=400, detail="Invalid path (path traversal attempt or outside VIDEO_ROOT)")
    if not candidate.exists():
        raise HTTPException(status_code=404, detail="File not found")
    if not candidate.is_file():
        raise HTTPException(status_code=400, detail="Path is not a file")
    return candidate


@app.get("/image")
async def get_image(
    path: str = Query(..., description="Relative path under video root (image file: jpg/png/...)")
):
    image_path = _secure_resolve_rel(path)

    # Chỉ cho phép jpg/png
    if image_path.suffix.lower() not in [".jpg", ".jpeg", ".png"]:
        raise HTTPException(status_code=400, detail="Only jpg/jpeg/png images are supported")

    if not image_path.exists():
        raise HTTPException(status_code=404, detail="Image not found")

    # Trả ảnh trực tiếp
    return FileResponse(image_path, media_type="image/jpeg" if image_path.suffix.lower() in [".jpg", ".jpeg"] else "image/png")


@app.get("/health")
def health():
    return {"status": "ok"}

@app.get("/metadata")
async def metadata(path: str = Query(..., description="Relative path under video root (e.g. 'movie.mp4' or 'subdir/clip.mkv')")):
    video = _secure_resolve_rel(path)
    try:
        meta = await ffprobe_metadata(video)
    except TimeoutError:
        raise HTTPException(status_code=504, detail="ffprobe timeout")
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=f"ffprobe error: {str(e)}")
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ffprobe unknown error: {str(e)}")
    return JSONResponse(content=meta)

@app.get("/frame")
async def get_frame(
    path: str = Query(..., description="Relative path under video root"),
    t: str | None = Query(None, description="Timestamp in seconds or HH:MM:SS[.xxx] (e.g. '12.5' or '00:01:12.345')"),
    index: int | None = Query(None, description="Frame index (0-based)"),
    method: str = Query("fast", description="If index is used: 'fast' (timestamp via fps) or 'exact' (select by frame index)")
):
    """
    Return a single JPEG frame as image/jpeg.
    - Provide t OR index.
    - If index is provided:
        - method=fast: compute t = index / fps (fast, keyframe seek).
        - method=exact: use select=eq(n\,index) (exact but slower).
    """
    if t is None and index is None:
        raise HTTPException(status_code=400, detail="Provide either 't' (timestamp) or 'index' (frame index).")

    video = _secure_resolve_rel(path)

    # If index provided, handle according to method
    if index is not None:
        if method not in ("fast", "exact"):
            raise HTTPException(status_code=400, detail="method must be 'fast' or 'exact'")

        if method == "fast":
            # get fps
            try:
                meta = await ffprobe_metadata(video)
            except TimeoutError:
                raise HTTPException(status_code=504, detail="ffprobe timeout")
            except Exception as e:
                raise HTTPException(status_code=500, detail=f"ffprobe error: {str(e)}")

            fps = meta.get("fps")
            if not fps:
                raise HTTPException(status_code=500, detail="FPS not available; cannot use fast method")
            timestamp = index / fps
            try:
                img_bytes = await extract_frame_at_time_bytes(video, timestamp)
            except TimeoutError:
                raise HTTPException(status_code=504, detail="ffmpeg timeout")
            except RuntimeError as e:
                raise HTTPException(status_code=500, detail=f"ffmpeg error: {str(e)}")
            return Response(content=img_bytes, media_type="image/jpeg")

        else:  # exact
            try:
                img_bytes = await extract_frame_by_index_exact_bytes(video, index)
            except TimeoutError:
                raise HTTPException(status_code=504, detail="ffmpeg timeout (exact method may be slow)")
            except RuntimeError as e:
                raise HTTPException(status_code=500, detail=f"ffmpeg error: {str(e)}")
            return Response(content=img_bytes, media_type="image/jpeg")

    # Otherwise use timestamp t
    try:
        img_bytes = await extract_frame_at_time_bytes(video, t)
    except TimeoutError:
        raise HTTPException(status_code=504, detail="ffmpeg timeout")
    except RuntimeError as e:
        raise HTTPException(status_code=500, detail=f"ffmpeg error: {str(e)}")
    return Response(content=img_bytes, media_type="image/jpeg")
