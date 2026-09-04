import os
import sys
import uvicorn
from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from loguru import logger

# Ensure project root is in sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.services import backlot_service

app = FastAPI(
    title="MoneyPrinterTurbo - Backlot Studio",
    description="Independent video archive and management studio",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


@app.get("/", response_class=HTMLResponse)
async def serve_index():
    html_path = os.path.join(current_dir, "templates", "index.html")
    if not os.path.isfile(html_path):
        raise HTTPException(status_code=404, detail="Index template not found")
    with open(html_path, "r", encoding="utf-8") as f:
        return f.read()


@app.get("/api/videos")
async def list_videos(q: str = Query(default="")):
    videos = backlot_service.list_videos(query=q)
    total_size = sum(v.get("file_size", 0) for v in videos)
    stats = {
        "count": len(videos),
        "total_bytes": total_size,
        "total_mb": round(total_size / (1024 * 1024), 2),
    }
    return {"videos": videos, "stats": stats}


@app.get("/api/stats")
async def get_stats():
    return backlot_service.get_stats()


@app.get("/api/videos/{video_id}")
async def get_video(video_id: str):
    video = backlot_service.get_video(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    return video


@app.get("/api/videos/{video_id}/stream")
async def stream_video(video_id: str):
    video = backlot_service.get_video(video_id)
    if not video or not os.path.isfile(video["video_path"]):
        raise HTTPException(status_code=404, detail="Video file not found")
    return FileResponse(
        video["video_path"],
        media_type="video/mp4",
        content_disposition_type="inline",
        headers={
            "Accept-Ranges": "bytes",
            "Cache-Control": "public, max-age=3600",
        },
    )


@app.get("/api/videos/{video_id}/thumbnail")
async def get_thumbnail(video_id: str):
    video = backlot_service.get_video(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    thumb = video.get("thumbnail_path")
    if not thumb or not os.path.isfile(thumb):
        # Fallback 1x1 transparent png or 404
        raise HTTPException(status_code=404, detail="Thumbnail not available")
    return FileResponse(
        thumb,
        media_type="image/jpeg",
        content_disposition_type="inline",
        headers={
            "Cache-Control": "public, max-age=86400, immutable",
        },
    )


@app.get("/api/videos/{video_id}/download")
async def download_video(video_id: str):
    video = backlot_service.get_video(video_id)
    if not video or not os.path.isfile(video["video_path"]):
        raise HTTPException(status_code=404, detail="Video not found")
    title = video.get("title", video_id)
    safe_title = "".join(c for c in title if c.isalnum() or c in (" ", "-", "_")).strip() or "video"
    download_name = f"{safe_title}.mp4"
    return FileResponse(
        video["video_path"],
        media_type="video/mp4",
        filename=download_name,
    )


@app.get("/api/videos/{video_id}/social_pack")
async def get_social_pack(video_id: str):
    video = backlot_service.get_video(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    pack = video.get("social_pack")
    return {"has_pack": bool(pack), "pack": pack}


@app.post("/api/videos/{video_id}/social_pack/generate")
async def generate_social_pack(video_id: str, force: bool = Query(default=True)):
    pack = backlot_service.get_or_generate_social_pack(video_id, force_regenerate=force)
    if not pack:
        raise HTTPException(
            status_code=500, detail="Sosyal medya kiti oluşturulamadı"
        )
    return {"success": True, "pack": pack}


@app.delete("/api/videos/{video_id}")
async def delete_video(video_id: str):
    success = backlot_service.delete_video(video_id)
    if not success:
        raise HTTPException(status_code=404, detail="Could not delete video or video not found")
    return {"success": True, "message": "Video permanently deleted"}


@app.post("/api/import")
async def import_existing():
    count = backlot_service.import_existing_tasks()
    return {"success": True, "imported": count}


def start_server(host: str = "0.0.0.0", port: int = 8090):
    logger.info(f"Backlot Studio starting at http://127.0.0.1:{port}")
    uvicorn.run(app, host=host, port=port, log_level="warning")


if __name__ == "__main__":
    port = int(os.getenv("BACKLOT_PORT", 8090))
    host = os.getenv("BACKLOT_HOST", "0.0.0.0")
    start_server(host=host, port=port)