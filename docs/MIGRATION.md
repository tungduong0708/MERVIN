# Repository Restructuring Guide

## ✅ What Changed

The repository has been reorganized for better clarity and maintainability:

### Old → New Structure

| Old Location                                | New Location                      | Purpose                    |
| ------------------------------------------- | --------------------------------- | -------------------------- |
| `backend/combined_search_service_milvus.py` | `services/search-api/app.py`      | Main search API            |
| `backend/transcript_query/`                 | `services/search-api/transcript/` | Transcript search module   |
| `backend/start_combined_service.ps1`        | `services/search-api/start.ps1`   | Start script               |
| `ImageServer/`                              | `services/image-server/`          | Image serving service      |
| `frame-server/`                             | `services/frame-extraction/`      | Frame extraction service   |
| `keyframe-server/`                          | ⚠️ **NOT MOVED** (in use)          | Keyframe extraction API    |
| `FE/`                                       | `frontend/`                       | Next.js frontend           |
| `backend/database_processor/`               | `indexing/visual/`                | Visual embeddings indexing |
| `backend/transcript_filter/`                | `indexing/transcript/`            | Transcript indexing        |
| `start-all-services.ps1`                    | `scripts/start-all-services.ps1`  | Main startup script        |

## 🚀 How to Use New Structure

### Starting Services

```powershell
# Start all services
.\scripts\start-all-services.ps1

# Or start individually
cd services\search-api
.\start.ps1
```

### Important Notes

1. **Keyframe Server**: Currently running, NOT moved. Located at: `keyframe-server/`
2. **Frontend**: Moved to `frontend/`. You may need to run `npm install` again.
3. **Search API**: Import paths updated to use `transcript.` instead of `transcript_query.`

## 🔄 Migration Steps (if needed)

If you have local changes in old directories:

```powershell
# 1. Copy any custom changes from old to new location
# Example:
Copy-Item backend\your-custom-file.py services\search-api\

# 2. Update any hardcoded paths in your code
# Old: from transcript_query.milvus_transcript_query import ...
# New: from transcript.milvus_transcript_query import ...
```

## 🗑️ Old Directories

The following directories are now deprecated and can be removed after verification:
- `backend/` (except `model_cache/` and `database_setup/`)
- `FE/`
- `ImageServer/`
- `frame-server/`

⚠️ **DO NOT DELETE** until you've verified all services work with the new structure!

## 📝 Updated Configuration

- `.gitignore` updated to reflect new structure
- `README.md` created with architecture overview
- Each service has its own `start.ps1` script

## ❓ Troubleshooting

### "Module not found" errors
- Check import paths have been updated from `transcript_query.*` to `transcript.*`
- Verify files are in correct new locations

### Services won't start
- Ensure you're running start scripts from correct directories
- Check PowerShell execution policy: `Set-ExecutionPolicy RemoteSigned -Scope CurrentUser`

### Frontend issues
- Run `npm install` in the `frontend/` directory
- Delete `.next/` folder and restart: `npm run dev`
