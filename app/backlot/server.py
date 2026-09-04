import os
import sys
import time
from typing import Any, Dict, List, Optional
import uvicorn
from fastapi import FastAPI, HTTPException, Query, File, UploadFile
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse, HTMLResponse
from pydantic import BaseModel
from loguru import logger

# Ensure project root is in sys.path
current_dir = os.path.dirname(os.path.abspath(__file__))
project_root = os.path.dirname(os.path.dirname(current_dir))
if project_root not in sys.path:
    sys.path.insert(0, project_root)

from app.services import backlot_service, llm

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
        content = f.read()
    return HTMLResponse(
        content=content,
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate, max-age=0",
            "Pragma": "no-cache",
            "Expires": "0",
        },
    )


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

    # If a custom cover exists, prioritize it as thumbnail
    cover_path = backlot_service.get_cover_path(video_id)
    if cover_path and os.path.isfile(cover_path):
        return FileResponse(
            cover_path,
            media_type="image/jpeg",
            content_disposition_type="inline",
            headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
        )

    thumb = video.get("thumbnail_path")
    if not thumb or not os.path.isfile(thumb):
        # Fallback 1x1 transparent png or 404
        raise HTTPException(status_code=404, detail="Thumbnail not available")
    return FileResponse(
        thumb,
        media_type="image/jpeg",
        content_disposition_type="inline",
        headers={
            "Cache-Control": "no-cache, no-store, must-revalidate",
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


class CoverGenerateRequest(BaseModel):
    title: Optional[str] = ""
    subtitle: Optional[str] = ""
    theme: Optional[str] = "yellow"
    position: Optional[str] = "center"
    timestamp: Optional[float] = 1.0


class AiCoverRequest(BaseModel):
    prompt: Optional[str] = ""


class SegmentReplaceRequest(BaseModel):
    search_term: Optional[str] = ""
    candidate_url: Optional[str] = ""


@app.get("/api/videos/{video_id}/hook_analysis")
async def get_hook_analysis(video_id: str):
    video = backlot_service.get_video(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    hook = video.get("hook_analysis")
    return {"has_hook": bool(hook), "hook": hook}


@app.post("/api/videos/{video_id}/hook_analysis/generate")
async def generate_hook_analysis(video_id: str, force: bool = Query(default=True)):
    hook = backlot_service.get_or_analyze_hook(video_id, force=force)
    if not hook:
        raise HTTPException(status_code=500, detail="Kanca analizi yapılamadı")
    return {"success": True, "hook": hook}


@app.get("/api/videos/{video_id}/cover")
async def get_cover_image(video_id: str):
    cover_path = backlot_service.get_cover_path(video_id)
    if not cover_path or not os.path.isfile(cover_path):
        raise HTTPException(status_code=404, detail="Kapak görseli bulunamadı")
    return FileResponse(
        cover_path,
        media_type="image/jpeg",
        content_disposition_type="inline",
        headers={"Cache-Control": "no-cache, no-store, must-revalidate"},
    )


@app.post("/api/videos/{video_id}/cover/prompt")
async def generate_cover_prompt(video_id: str):
    video = backlot_service.get_video(video_id)
    if not video:
        raise HTTPException(status_code=404, detail="Video not found")
    subject = video.get("subject") or video.get("title") or ""
    script = video.get("script") or ""
    res = llm.generate_thumbnail_prompt(video_subject=subject, video_script=script)
    return {"success": True, "data": res}


@app.post("/api/videos/{video_id}/cover/upload")
async def upload_cover(video_id: str, file: UploadFile = File(...)):
    try:
        content = await file.read()
        if not content:
            raise ValueError("Yüklenen dosya boş")
        res = backlot_service.save_uploaded_cover(video_id=video_id, file_bytes=content)
        return res
    except Exception as e:
        logger.error(f"cover upload failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/videos/{video_id}/cover/ai-generate")
async def ai_generate_cover(video_id: str, req: AiCoverRequest):
    try:
        res = backlot_service.generate_ai_cover(video_id=video_id, prompt=req.prompt or "")
        return res
    except Exception as e:
        logger.error(f"ai cover generate failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


@app.post("/api/videos/{video_id}/cover/generate")
async def generate_cover(video_id: str, req: CoverGenerateRequest):
    res = backlot_service.generate_and_save_cover(
        video_id=video_id,
        title=req.title or "",
        subtitle=req.subtitle or "",
        theme=req.theme or "yellow",
        position=req.position or "center",
        timestamp=req.timestamp or 1.0,
    )
    if not res:
        raise HTTPException(status_code=500, detail="Kapak görseli üretilemedi")
    return {"success": True, "cover_url": f"/api/videos/{video_id}/cover?t={int(time.time())}"}


@app.get("/api/videos/{video_id}/segments")
async def get_segments(video_id: str, force: bool = Query(default=False)):
    segments = backlot_service.get_video_segments(video_id, force=force)
    return {"segments": segments}


@app.get("/api/videos/{video_id}/segments/{segment_index}/preview")
async def get_segment_preview(video_id: str, segment_index: int):
    preview_path = backlot_service.get_segment_preview_path(video_id, segment_index)
    if not preview_path or not os.path.isfile(preview_path):
        raise HTTPException(status_code=404, detail="Segment önizlemesi bulunamadı")
    return FileResponse(
        preview_path,
        media_type="image/jpeg",
        content_disposition_type="inline",
        headers={"Cache-Control": "no-cache"},
    )


@app.get("/api/videos/{video_id}/segments/{segment_index}/candidates")
async def get_segment_candidates(video_id: str, segment_index: int, q: str = Query(default="")):
    candidates = backlot_service.search_segment_candidates(video_id, segment_index, query=q)
    return {"candidates": candidates}


@app.post("/api/videos/{video_id}/segments/{segment_index}/replace")
async def replace_segment(video_id: str, segment_index: int, req: SegmentReplaceRequest):
    try:
        res = backlot_service.replace_video_segment(
            video_id=video_id,
            segment_index=segment_index,
            new_search_term=req.search_term or "",
            candidate_url=req.candidate_url or "",
        )
        return res
    except Exception as e:
        logger.error(f"segment replace failed: {e}")
        raise HTTPException(status_code=500, detail=str(e))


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