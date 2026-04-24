# Keyframe Server

A simple Express.js server to serve keyframe images from local storage.

## Setup

1. Install dependencies:
```bash
npm install
```

2. Start the server:
```bash
npm start
```

Or use the PowerShell script:
```powershell
.\start-keyframe-server.ps1
```

## Configuration

The server serves keyframes from:
```
F:\Repositories\AIC-HCMC-2025\data\Keyframes
```

If you need to change this path, edit the `KEYFRAMES_DIR` variable in `server.js`.

## Usage

The server runs on `http://localhost:3001`

### Endpoints

- `GET /health` - Health check endpoint
- `GET /keyframes/:type?path=<relative-path>` - Get a specific keyframe image

### Example

To get keyframe `000123.jpg` from video `K01_V001`:
```
http://localhost:3001/keyframes/k?path=K01/K01_V001/000123.jpg
```

## CORS

CORS is enabled for all origins to allow the frontend application to access the images.

## Port

Default port: **3001**

Make sure this port is not being used by another application.
