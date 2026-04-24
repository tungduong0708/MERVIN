import asyncio
import json
from pathlib import Path
from typing import Dict, Any

async def _run_cmd(cmd: list, timeout: int = 20) -> (bytes, bytes):
    """
    Run a process asynchronously and return (stdout, stderr).
    Raises RuntimeError on non-zero exit; TimeoutError on timeout.
    """
    proc = await asyncio.create_subprocess_exec(
        *cmd,
        stdout=asyncio.subprocess.PIPE,
        stderr=asyncio.subprocess.PIPE
    )
    try:
        stdout, stderr = await asyncio.wait_for(proc.communicate(), timeout=timeout)
    except asyncio.TimeoutError:
        proc.kill()
        await proc.wait()
        raise TimeoutError("Process timeout")
    if proc.returncode != 0:
        err = stderr.decode("utf-8", errors="ignore")
        raise RuntimeError(f"Command failed (rc={proc.returncode}): {' '.join(cmd)}\nstderr: {err[:2000]}")
    return stdout, stderr

async def ffprobe_metadata(path: Path, timeout: int = 10) -> Dict[str, Any]:
    """
    Get basic metadata (width, height, fps, nb_frames, duration) via ffprobe.
    """
    cmd = [
        "ffprobe", "-v", "error",
        "-select_streams", "v:0",
        "-show_entries", "stream=width,height,r_frame_rate,nb_frames",
        "-show_entries", "format=duration",
        "-of", "json",
        str(path)
    ]
    stdout, _ = await _run_cmd(cmd, timeout=timeout)
    data = json.loads(stdout)
    stream = (data.get("streams") or [{}])[0]
    fmt = data.get("format") or {}

    width = int(stream["width"]) if stream.get("width") else None
    height = int(stream["height"]) if stream.get("height") else None

    fps = None
    r_frame_rate = stream.get("r_frame_rate")
    if r_frame_rate and r_frame_rate != "0/0":
        try:
            num, den = map(int, r_frame_rate.split("/"))
            fps = num / den if den != 0 else None
        except Exception:
            fps = None

    nb_frames = None
    if stream.get("nb_frames"):
        try:
            nb_frames = int(stream["nb_frames"])
        except Exception:
            nb_frames = None

    duration = None
    if fmt.get("duration"):
        try:
            duration = float(fmt["duration"])
        except Exception:
            duration = None

    return {"width": width, "height": height, "fps": fps, "nb_frames": nb_frames, "duration": duration}

async def extract_frame_at_time_bytes(path: Path, timestamp: str, timeout: int = 15) -> bytes:
    """
    Fast seek (ss before -i), return JPEG bytes via pipe:1
    timestamp: seconds (float) or "HH:MM:SS[.xxx]"
    """
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-ss", str(timestamp),
        "-i", str(path),
        "-frames:v", "1",
        "-f", "image2",
        "-vcodec", "mjpeg",
        "pipe:1"
    ]
    stdout, _ = await _run_cmd(cmd, timeout=timeout)
    return stdout

async def extract_frame_by_index_exact_bytes(path: Path, index: int, timeout: int = 60) -> bytes:
    """
    Exact frame by index using select=eq(n\,index). Slower because ffmpeg decodes from start.
    """
    vf = f"select=eq(n\\,{index})"
    cmd = [
        "ffmpeg", "-hide_banner", "-loglevel", "error",
        "-i", str(path),
        "-vf", vf,
        "-vsync", "vfr",
        "-frames:v", "1",
        "-f", "image2",
        "-vcodec", "mjpeg",
        "pipe:1"
    ]
    stdout, _ = await _run_cmd(cmd, timeout=timeout)
    return stdout
