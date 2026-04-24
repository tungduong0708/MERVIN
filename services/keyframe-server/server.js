const express = require('express');
const path = require('path');
const cors = require('cors');
const fs = require('fs');
const { exec, spawn } = require('child_process');
const { promisify } = require('util');

const execAsync = promisify(exec);

const app = express();
const PORT = 3001;

// Enable CORS for all routes
app.use(cors());

// Define the keyframes directory
const KEYFRAMES_DIR = 'F:\\Repositories\\AIC-HCMC-2025\\data\\Keyframes';

// Define the videos base directory
const VIDEOS_BASE_DIR = 'F:\\Repositories\\AIC-HCMC-2025\\data\\btc';

// Helper function to get FPS from video using ffprobe
async function getVideoFPS(videoPath) {
  try {
    const { stdout } = await execAsync(
      `ffprobe -v error -select_streams v:0 -show_entries stream=r_frame_rate -of json "${videoPath}"`
    );
    const data = JSON.parse(stdout);
    const stream = data.streams?.[0];
    if (stream?.r_frame_rate) {
      const [num, den] = stream.r_frame_rate.split('/').map(Number);
      return den !== 0 ? num / den : 30;
    }
    return 30; // default FPS
  } catch (error) {
    console.warn('Failed to get FPS, using default 30:', error.message);
    return 30;
  }
}

// Helper function to extract frame from video using ffmpeg (fast method)
async function extractFrameFast(videoPath, frameIndex, fps) {
  return new Promise((resolve, reject) => {
    const timestamp = frameIndex / fps;
    const args = [
      '-hide_banner', '-loglevel', 'error',
      '-ss', timestamp.toString(),
      '-i', videoPath,
      '-frames:v', '1',
      '-f', 'image2',
      '-vcodec', 'mjpeg',
      'pipe:1'
    ];

    const ffmpeg = spawn('ffmpeg', args);
    const chunks = [];

    ffmpeg.stdout.on('data', (chunk) => chunks.push(chunk));
    ffmpeg.stderr.on('data', (data) => {
      console.error('FFmpeg stderr:', data.toString());
    });

    ffmpeg.on('close', (code) => {
      if (code === 0 && chunks.length > 0) {
        resolve(Buffer.concat(chunks));
      } else {
        reject(new Error(`FFmpeg exited with code ${code}`));
      }
    });

    ffmpeg.on('error', (err) => {
      reject(new Error(`FFmpeg error: ${err.message}`));
    });
  });
}

// Helper function to extract frame from video using ffmpeg (exact method)
async function extractFrameExact(videoPath, frameIndex) {
  return new Promise((resolve, reject) => {
    const vf = `select=eq(n\\,${frameIndex})`;
    const args = [
      '-hide_banner', '-loglevel', 'error',
      '-i', videoPath,
      '-vf', vf,
      '-vsync', 'vfr',
      '-frames:v', '1',
      '-f', 'image2',
      '-vcodec', 'mjpeg',
      'pipe:1'
    ];

    const ffmpeg = spawn('ffmpeg', args);
    const chunks = [];

    ffmpeg.stdout.on('data', (chunk) => chunks.push(chunk));
    ffmpeg.stderr.on('data', (data) => {
      console.error('FFmpeg stderr:', data.toString());
    });

    ffmpeg.on('close', (code) => {
      if (code === 0 && chunks.length > 0) {
        resolve(Buffer.concat(chunks));
      } else {
        reject(new Error(`FFmpeg exited with code ${code}`));
      }
    });

    ffmpeg.on('error', (err) => {
      reject(new Error(`FFmpeg error: ${err.message}`));
    });
  });
}

// Serve static files from the Keyframes directory
app.use('/keyframes', express.static(KEYFRAMES_DIR, {
  setHeaders: (res, filePath) => {
    res.set('Access-Control-Allow-Origin', '*');
  }
}));

// Health check endpoint
app.get('/health', (req, res) => {
  res.json({ status: 'ok', message: 'Keyframe server is running' });
});

// API endpoint to get keyframe images
// Format: /keyframes/k?path=K01/K01_V001/000123.jpg
// This will serve from: F:\Repositories\AIC-HCMC-2025\data\Keyframes\K01\K01_V001\000123.jpg
app.get('/keyframes/:type', (req, res) => {
  const { type } = req.params;
  const imagePath = req.query.path;

  if (!imagePath) {
    return res.status(400).json({ error: 'Missing path parameter' });
  }

  const fullPath = path.join(KEYFRAMES_DIR, imagePath);

  // Security check: ensure the path doesn't escape the keyframes directory
  if (!fullPath.startsWith(KEYFRAMES_DIR)) {
    return res.status(403).json({ error: 'Access denied' });
  }

  // Check if file exists
  if (fs.existsSync(fullPath)) {
    res.sendFile(fullPath);
  } else {
    console.log(`File not found: ${fullPath}`);
    res.status(404).json({ error: 'Keyframe not found', path: fullPath });
  }
});

// Video streaming endpoint with range request support (for seeking to exact frames)
// Format: /video?path=K01/video.mp4 or /video?video=K01_V001
// This will serve from: F:\Repositories\AIC-HCMC-2025\data\btc\Videos_K01\video\K01_V001.mp4
app.get('/video', (req, res) => {
  let videoPath = req.query.path;
  const videoId = req.query.video;

  if (!videoPath && !videoId) {
    return res.status(400).json({ error: 'Missing path or video parameter' });
  }

  // If video ID is provided (e.g., K01_V001), construct the path
  if (videoId && !videoPath) {
    const prefix = videoId.split('_')[0]; // Extract K01 from K01_V001
    videoPath = `Videos_${prefix}/video/${videoId}.mp4`;
  }

  const fullPath = path.join(VIDEOS_BASE_DIR, videoPath);

  // Security check: ensure the path doesn't escape the videos directory
  if (!fullPath.startsWith(VIDEOS_BASE_DIR)) {
    return res.status(403).json({ error: 'Access denied' });
  }

  // Check if file exists
  if (!fs.existsSync(fullPath)) {
    console.log(`Video not found: ${fullPath}`);
    return res.status(404).json({ error: 'Video not found', path: fullPath });
  }

  const stat = fs.statSync(fullPath);
  const fileSize = stat.size;
  const range = req.headers.range;

  if (range) {
    // Parse Range header for video seeking
    const parts = range.replace(/bytes=/, '').split('-');
    const start = parseInt(parts[0], 10);
    const end = parts[1] ? parseInt(parts[1], 10) : fileSize - 1;
    const chunksize = (end - start) + 1;
    const file = fs.createReadStream(fullPath, { start, end });
    const head = {
      'Content-Range': `bytes ${start}-${end}/${fileSize}`,
      'Accept-Ranges': 'bytes',
      'Content-Length': chunksize,
      'Content-Type': 'video/mp4',
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Expose-Headers': 'Content-Range, Accept-Ranges, Content-Length'
    };
    res.writeHead(206, head);
    file.pipe(res);
  } else {
    // Send the entire video
    const head = {
      'Content-Length': fileSize,
      'Content-Type': 'video/mp4',
      'Accept-Ranges': 'bytes',
      'Access-Control-Allow-Origin': '*',
      'Access-Control-Expose-Headers': 'Content-Range, Accept-Ranges, Content-Length'
    };
    res.writeHead(200, head);
    fs.createReadStream(fullPath).pipe(res);
  }
});

// Frame endpoint - returns the image at the exact frame index
// Format: /frame?path=K02_V005.mp4&index=10147&method=fast
// This first checks keyframes directory, then extracts from video if needed
app.get('/frame', async (req, res) => {
  const videoFile = req.query.path;
  const frameIndex = parseInt(req.query.index);
  const method = req.query.method || 'fast'; // 'fast' or 'exact'

  if (!videoFile) {
    return res.status(400).json({ error: 'Missing path parameter' });
  }

  if (isNaN(frameIndex)) {
    return res.status(400).json({ error: 'Missing or invalid index parameter' });
  }

  // Extract video ID from filename (e.g., K02_V005.mp4 -> K02_V005)
  const videoId = videoFile.replace('.mp4', '');
  const prefix = videoId.split('_')[0]; // Extract K02 from K02_V005

  // First, try to find the frame in the Keyframes directory
  const framePadded = String(frameIndex).padStart(6, '0');
  const keyframePath = path.join(KEYFRAMES_DIR, prefix, videoId, `${frameIndex}.jpg`);
  const keyframePaddedPath = path.join(KEYFRAMES_DIR, prefix, videoId, `${framePadded}.jpg`);

  // Check if keyframe exists in the directory
  if (fs.existsSync(keyframePath)) {
    console.log(`✅ Serving cached keyframe: ${keyframePath}`);
    return res.sendFile(keyframePath);
  }

  if (fs.existsSync(keyframePaddedPath)) {
    console.log(`✅ Serving cached keyframe: ${keyframePaddedPath}`);
    return res.sendFile(keyframePaddedPath);
  }

  // Keyframe not found in directory, extract from video
  console.log(`🎬 Keyframe not cached, extracting from video...`);

  // Construct video path
  const videoPath = `Videos_${prefix}/video/${videoFile}`;
  const fullVideoPath = path.join(VIDEOS_BASE_DIR, videoPath);

  // Security check
  if (!fullVideoPath.startsWith(VIDEOS_BASE_DIR)) {
    return res.status(403).json({ error: 'Access denied' });
  }

  // Check if video exists
  if (!fs.existsSync(fullVideoPath)) {
    console.log(`❌ Video not found: ${fullVideoPath}`);
    return res.status(404).json({
      error: 'Video not found',
      message: 'Cannot extract frame: video file does not exist',
      videoPath: fullVideoPath
    });
  }

  try {
    let imageBuffer;

    if (method === 'exact') {
      console.log(`🔍 Using exact method for frame ${frameIndex}...`);
      imageBuffer = await extractFrameExact(fullVideoPath, frameIndex);
    } else {
      // Fast method (default)
      console.log(`⚡ Using fast method for frame ${frameIndex}...`);
      const fps = await getVideoFPS(fullVideoPath);
      console.log(`   Detected FPS: ${fps}`);
      imageBuffer = await extractFrameFast(fullVideoPath, frameIndex, fps);
    }

    console.log(`✅ Frame extracted successfully (${imageBuffer.length} bytes)`);

    // Set proper headers and send the image
    res.set('Content-Type', 'image/jpeg');
    res.set('Content-Length', imageBuffer.length);
    res.send(imageBuffer);

  } catch (error) {
    console.error(`❌ Failed to extract frame:`, error.message);
    res.status(500).json({
      error: 'Frame extraction failed',
      message: error.message,
      videoId: videoId,
      frameIndex: frameIndex,
      videoPath: fullVideoPath,
      hint: 'Make sure ffmpeg is installed and in PATH'
    });
  }
});

// API endpoint to get video metadata
app.get('/video/info', (req, res) => {
  let videoPath = req.query.path;
  const videoId = req.query.video;

  if (!videoPath && !videoId) {
    return res.status(400).json({ error: 'Missing path or video parameter' });
  }

  // If video ID is provided (e.g., K01_V001), construct the path
  if (videoId && !videoPath) {
    const prefix = videoId.split('_')[0]; // Extract K01 from K01_V001
    videoPath = `Videos_${prefix}/video/${videoId}.mp4`;
  }

  const fullPath = path.join(VIDEOS_BASE_DIR, videoPath);

  // Security check
  if (!fullPath.startsWith(VIDEOS_BASE_DIR)) {
    return res.status(403).json({ error: 'Access denied' });
  }

  // Check if file exists
  if (!fs.existsSync(fullPath)) {
    return res.status(404).json({ error: 'Video not found', path: fullPath });
  }

  const stat = fs.statSync(fullPath);
  res.json({
    path: videoPath,
    size: stat.size,
    created: stat.birthtime,
    modified: stat.mtime,
    url: `http://localhost:${PORT}/video?${videoId ? `video=${videoId}` : `path=${videoPath}`}`
  });
});

// Metadata endpoint for frontend compatibility (similar to video/info but different format)
// Used by FrameServerVideoPlayer component
app.get('/metadata', (req, res) => {
  let videoPath = req.query.path;

  if (!videoPath) {
    return res.status(400).json({ error: 'Missing path parameter' });
  }

  const fullPath = path.join(VIDEOS_BASE_DIR, videoPath);

  // Security check
  if (!fullPath.startsWith(VIDEOS_BASE_DIR)) {
    return res.status(403).json({ error: 'Access denied' });
  }

  // Check if file exists
  if (!fs.existsSync(fullPath)) {
    return res.status(404).json({ error: 'Video not found', path: fullPath });
  }

  const stat = fs.statSync(fullPath);
  res.json({
    path: videoPath,
    size: stat.size,
    duration: null, // Would need ffprobe to get actual duration
    fps: 30, // Default FPS, frontend will load from fps_values.json
    exists: true
  });
});

app.listen(PORT, () => {
  console.log(`✅ Keyframe server running on http://localhost:${PORT}`);
  console.log(`📁 Serving keyframes from: ${KEYFRAMES_DIR}`);
  console.log(`🎬 Serving videos from: ${VIDEOS_BASE_DIR}`);
  console.log(`\n🔗 API Endpoints:`);
  console.log(`   Keyframe (cached): http://localhost:${PORT}/keyframes/k?path=K01/K01_V001/000001.jpg`);
  console.log(`   Frame (extract):   http://localhost:${PORT}/frame?path=K02_V005.mp4&index=10147`);
  console.log(`   Video stream:      http://localhost:${PORT}/video?video=K01_V001`);
  console.log(`   Video metadata:    http://localhost:${PORT}/metadata?path=Videos_K01/video/K01_V001.mp4`);
  console.log(`\n💡 Frame endpoint: Tries cache first, then extracts from video using FFmpeg`);
  console.log(`   Methods: ?method=fast (default, timestamp-based) or ?method=exact (frame-accurate)`);
});
