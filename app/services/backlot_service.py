import json
import os
import random
import re
import shutil
import subprocess
import time
from datetime import datetime
from typing import Any, Dict, List, Optional
from loguru import logger

from app.models.schema import VideoAspect
from app.services import cover_service, llm, material
from app.utils import utils


def get_backlot_dir(create: bool = True) -> str:
    """Returns the persistent backlot root directory."""
    d = utils.storage_dir("backlot", create=create)
    if create and not os.path.exists(d):
        os.makedirs(d, exist_ok=True)
    return d


def get_backlot_videos_dir(create: bool = True) -> str:
    """Returns the directory where all permanent backlot videos are stored."""
    d = os.path.join(get_backlot_dir(create=create), "videos")
    if create and not os.path.exists(d):
        os.makedirs(d, exist_ok=True)
    return d


def _get_ffmpeg_exe() -> str:
    try:
        import imageio_ffmpeg
        exe = imageio_ffmpeg.get_ffmpeg_exe()
        if exe and os.path.exists(exe):
            return exe
    except Exception:
        pass
    return "ffmpeg"


def generate_thumbnail(video_path: str, thumbnail_path: str) -> bool:
    """Generates a high quality thumbnail from the video at 1.0s or mid-duration."""
    if not os.path.isfile(video_path):
        return False

    os.makedirs(os.path.dirname(thumbnail_path), exist_ok=True)

    # 1. Try ffmpeg CLI (scale down to max 540px width for fast web rendering)
    try:
        cmd = [
            _get_ffmpeg_exe(),
            "-y",
            "-ss",
            "00:00:01.000",
            "-i",
            video_path,
            "-vf",
            "scale='min(540,iw)':-1",
            "-vframes",
            "1",
            "-q:v",
            "3",
            thumbnail_path,
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=10)
        if res.returncode == 0 and os.path.isfile(thumbnail_path) and os.path.getsize(thumbnail_path) > 0:
            return True
    except Exception as e:
        logger.debug(f"ffmpeg thumbnail extraction failed: {e}")

    # 2. Moviepy fallback
    try:
        try:
            from moviepy.editor import VideoFileClip
        except ImportError:
            from moviepy.video.io.VideoFileClip import VideoFileClip

        with VideoFileClip(video_path) as clip:
            t = 1.0 if clip.duration and clip.duration > 1.0 else 0.5
            clip.save_frame(thumbnail_path, t=t)
            if os.path.isfile(thumbnail_path) and os.path.getsize(thumbnail_path) > 0:
                return True
    except Exception as e:
        logger.debug(f"moviepy thumbnail extraction failed: {e}")

    return False


def ingest_task_video(
    task_id: str,
    final_video_paths: List[str],
    params: Any = None,
    video_script: str = "",
    audio_duration: float = 0.0,
    tags: Optional[List[str]] = None,
) -> Optional[Dict[str, Any]]:
    """Copies the completed video to permanent Backlot storage and generates metadata."""
    if not final_video_paths:
        logger.warning(f"no final video paths to ingest for task: {task_id}")
        return None

    src_video = final_video_paths[0]
    if not os.path.isfile(src_video):
        logger.warning(f"final video file not found: {src_video}")
        return None

    videos_dir = get_backlot_videos_dir(create=True)
    timestamp_str = datetime.now().strftime("%Y%m%d_%H%M%S")
    video_id = f"{timestamp_str}_{task_id[:8]}"
    item_dir = os.path.join(videos_dir, video_id)
    os.makedirs(item_dir, exist_ok=True)

    dest_video = os.path.join(item_dir, "video.mp4")
    dest_thumb = os.path.join(item_dir, "thumbnail.jpg")
    dest_meta = os.path.join(item_dir, "metadata.json")

    # 1. Copy video to backlot with faststart optimization for instant web streaming
    copied = False
    try:
        cmd = [
            _get_ffmpeg_exe(),
            "-y",
            "-i",
            src_video,
            "-c",
            "copy",
            "-movflags",
            "+faststart",
            dest_video,
        ]
        res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=30)
        if res.returncode == 0 and os.path.isfile(dest_video) and os.path.getsize(dest_video) > 0:
            copied = True
    except Exception as e:
        logger.debug(f"faststart copy failed, falling back to direct copy: {e}")

    if not copied:
        shutil.copy2(src_video, dest_video)

    # 2. Generate thumbnail
    generate_thumbnail(dest_video, dest_thumb)

    # 3. Extract metadata
    subject = ""
    aspect = "9:16"
    voice_name = ""
    if params is not None:
        if hasattr(params, "video_subject"):
            subject = getattr(params, "video_subject", "") or ""
        elif isinstance(params, dict):
            subject = params.get("video_subject", "") or ""

        if hasattr(params, "video_aspect"):
            aspect_val = getattr(params, "video_aspect", "")
            aspect = getattr(aspect_val, "value", str(aspect_val))
        elif isinstance(params, dict):
            aspect = str(params.get("video_aspect", "9:16"))

        if hasattr(params, "voice_name"):
            voice_name = getattr(params, "voice_name", "") or ""
        elif isinstance(params, dict):
            voice_name = params.get("voice_name", "") or ""

        if hasattr(params, "video_compositor"):
            compositor = getattr(params, "video_compositor", "moviepy") or "moviepy"
        elif isinstance(params, dict):
            compositor = params.get("video_compositor", "moviepy") or "moviepy"
        else:
            compositor = "moviepy"

        custom_notes = ""
        if hasattr(params, "custom_notes"):
            custom_notes = getattr(params, "custom_notes", "") or ""
        elif isinstance(params, dict):
            custom_notes = params.get("custom_notes", "") or ""

        storyboard_plan = None
        if hasattr(params, "storyboard_plan"):
            storyboard_plan = getattr(params, "storyboard_plan", None)
        elif isinstance(params, dict):
            storyboard_plan = params.get("storyboard_plan", None)

    if not subject:
        subject = video_script[:40].replace("\n", " ").strip() or f"Video {video_id}"

    # Duration calculation
    duration = float(audio_duration or 0.0)
    if duration <= 0:
        try:
            try:
                from moviepy.editor import VideoFileClip
            except ImportError:
                from moviepy.video.io.VideoFileClip import VideoFileClip

            with VideoFileClip(dest_video) as clip:
                duration = float(clip.duration or 0.0)
        except Exception:
            duration = 0.0

    metadata = {
        "id": video_id,
        "task_id": task_id,
        "title": subject,
        "subject": subject,
        "custom_notes": custom_notes,
        "script": video_script,
        "duration": round(duration, 2),
        "aspect": aspect,
        "voice_name": voice_name,
        "compositor": compositor,
        "storyboard_plan": storyboard_plan,
        "created_at": datetime.now().isoformat(),
        "file_size": os.path.getsize(dest_video) if os.path.exists(dest_video) else 0,
        "has_thumbnail": os.path.isfile(dest_thumb) and os.path.getsize(dest_thumb) > 0,
        "tags": tags or [],
    }

    # 4. Generate social media kit automatically for new videos
    try:
        from app.services import llm
        social_pack = llm.generate_social_pack(video_subject=subject, video_script=video_script)
        if social_pack:
            metadata["social_pack"] = social_pack
            if social_pack.get("titles") and len(social_pack["titles"]) > 0:
                metadata["title"] = social_pack["titles"][0]
    except Exception as e:
        logger.warning(f"could not auto-generate social pack during ingestion for {video_id}: {e}")

    clean_t = resolve_clean_video_title(metadata)
    metadata["title"] = clean_t
    metadata["clean_title"] = clean_t
        logger.warning(f"could not auto-generate social pack during ingestion for {video_id}: {e}")

    with open(dest_meta, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    logger.success(f"video successfully ingested into Backlot: id={video_id}, title={subject}")
    return metadata


def cleanup_task_cache(task_id: str = "", keep_final_video: bool = False) -> None:
    """Safely cleans up the 3 temporary storage folders after video is safe in Backlot:
    1. storage/cache_material_search (all query search cache JSON files)
    2. storage/cache_videos (all downloaded stock video clip files)
    3. storage/tasks (removes completed task directories)

    Permanent Backlot videos are NEVER touched by this.
    """
    cleaned_count = 0
    cleaned_bytes = 0

    # 1. Clean material search cache JSON files
    search_cache_dir = os.path.join(utils.storage_dir(), "cache_material_search")
    if os.path.isdir(search_cache_dir):
        try:
            for fname in os.listdir(search_cache_dir):
                fpath = os.path.join(search_cache_dir, fname)
                if os.path.isfile(fpath):
                    try:
                        os.remove(fpath)
                    except OSError:
                        pass
            logger.info("cleaned storage/cache_material_search cache files")
        except Exception as e:
            logger.warning(f"error while cleaning cache_material_search: {e}")

    # 2. Clean downloaded stock cache videos
    cache_dir = os.path.join(utils.storage_dir(), "cache_videos")
    if os.path.isdir(cache_dir):
        try:
            for fname in os.listdir(cache_dir):
                fpath = os.path.join(cache_dir, fname)
                if os.path.isfile(fpath):
                    try:
                        sz = os.path.getsize(fpath)
                        os.remove(fpath)
                        cleaned_count += 1
                        cleaned_bytes += sz
                    except OSError as e:
                        logger.debug(f"could not remove cache video {fpath}: {e}")
            logger.info(
                f"cleaned stock cache videos: {cleaned_count} files ({round(cleaned_bytes / (1024 * 1024), 2)} MB)"
            )
        except Exception as e:
            logger.warning(f"error while cleaning cache_videos: {e}")

    # 3. Clean temporary task directories in storage/tasks
    tasks_root = utils.task_dir()
    if os.path.isdir(tasks_root):
        try:
            for entry in os.listdir(tasks_root):
                epath = os.path.join(tasks_root, entry)
                if os.path.isdir(epath):
                    shutil.rmtree(epath, ignore_errors=True)
            logger.info("cleaned temporary task folders in storage/tasks")
        except Exception as e:
            logger.warning(f"error while cleaning storage/tasks: {e}")

    # Ensure storage dirs are ready for subsequent generation
    os.makedirs(search_cache_dir, exist_ok=True)
    os.makedirs(cache_dir, exist_ok=True)
    os.makedirs(tasks_root, exist_ok=True)


def resolve_clean_video_title(metadata: Dict[str, Any]) -> str:
    """Extracts a concise, human-friendly video title rather than raw generation prompt."""
    # 1. Prioritize viral title from social pack if available
    social_pack = metadata.get("social_pack") or {}
    titles = social_pack.get("titles") or []
    if titles and isinstance(titles, list) and len(titles) > 0 and titles[0].strip():
        return titles[0].strip()

    title = (metadata.get("title") or metadata.get("subject") or "").strip()

    # 2. Check if current title is an instruction/prompt
    prompt_indicators = [
        "saniyelik", "video hazırla", "video oluştur", "sahne kullan", "dikey video", "türkçe dikey",
        "anlatan", "hakkında bir video", "girişte", "sayaç kartı", "ilerleme çubuğu", "aşama kullan",
    ]
    is_prompt = any(ind in title.lower() for ind in prompt_indicators) or len(title) > 60

    if is_prompt:
        # Check storyboard plan for a clean title or label
        storyboard = metadata.get("storyboard_plan") or []
        if storyboard and isinstance(storyboard, list) and len(storyboard) > 0:
            first_scene = storyboard[0]
            mg = first_scene.get("motion_graphic") or {}
            stat_label = mg.get("stat_label") or ""
            mg_title = mg.get("title") or ""
            if stat_label and 3 < len(stat_label) <= 45:
                return stat_label
            if mg_title and 3 < len(mg_title) <= 45:
                return mg_title

        # Check script opening line
        script = (metadata.get("script") or "").strip()
        if script:
            first_line = script.split("\n")[0].strip()
            first_sent = first_line.split(".")[0].strip()
            if first_sent and len(first_sent) <= 60:
                return first_sent

    return title or "Başlıksız Video"


def list_videos(query: str = "") -> List[Dict[str, Any]]:
    """Returns a list of all Backlot videos sorted by creation date descending."""
    videos_dir = get_backlot_videos_dir(create=True)
    if not os.path.isdir(videos_dir):
        return []

    results = []
    try:
        for entry in os.scandir(videos_dir):
            if not entry.is_dir():
                continue
            meta_path = os.path.join(entry.path, "metadata.json")
            video_path = os.path.join(entry.path, "video.mp4")
            if not os.path.isfile(video_path):
                continue

            metadata = None
            if os.path.isfile(meta_path):
                try:
                    with open(meta_path, "r", encoding="utf-8") as f:
                        metadata = json.load(f)
                except Exception:
                    pass

            if not metadata:
                # Build fallback metadata
                stat = os.stat(video_path)
                metadata = {
                    "id": entry.name,
                    "title": entry.name,
                    "subject": entry.name,
                    "script": "",
                    "duration": 0.0,
                    "aspect": "9:16",
                    "created_at": datetime.fromtimestamp(stat.st_mtime).isoformat(),
                    "file_size": stat.st_size,
                    "has_thumbnail": os.path.isfile(os.path.join(entry.path, "thumbnail.jpg")),
                    "tags": [],
                }

            # If thumbnail is missing, attempt to generate it on the fly
            thumb_path = os.path.join(entry.path, "thumbnail.jpg")
            if not os.path.isfile(thumb_path) or os.path.getsize(thumb_path) == 0:
                if generate_thumbnail(video_path, thumb_path):
                    metadata["has_thumbnail"] = True

            if query:
                q = query.lower()
                title = metadata.get("title", "").lower()
                script = metadata.get("script", "").lower()
                if q not in title and q not in script:
                    continue

            cover_file = os.path.join(entry.path, "cover.jpg")
            has_cov = os.path.isfile(cover_file) and os.path.getsize(cover_file) > 0
            metadata["has_cover"] = has_cov
            if has_cov:
                cov_mtime = int(os.path.getmtime(cover_file))
                metadata["cover_updated_at"] = cov_mtime
                try:
                    if not os.path.isfile(thumb_path) or os.path.getmtime(thumb_path) < cov_mtime or os.path.getsize(thumb_path) != os.path.getsize(cover_file):
                        shutil.copy2(cover_file, thumb_path)
                        metadata["has_thumbnail"] = True
                except Exception:
                    pass

            metadata["has_social_pack"] = bool(
                metadata.get("social_pack")
                and isinstance(metadata.get("social_pack"), dict)
                and metadata.get("social_pack", {}).get("titles")
            )
            clean_t = resolve_clean_video_title(metadata)
            metadata["clean_title"] = clean_t
            if len(metadata.get("title", "")) > 60 or any(ind in metadata.get("title", "").lower() for ind in ["saniyelik", "video hazırla", "video oluştur"]):
                metadata["title"] = clean_t

            results.append(metadata)
    except Exception as e:
        logger.error(f"failed to scan backlot videos: {e}")

    results.sort(key=lambda x: x.get("created_at", ""), reverse=True)
    return results


def get_video(video_id: str) -> Optional[Dict[str, Any]]:
    """Returns metadata and file paths for a single Backlot video."""
    videos_dir = get_backlot_videos_dir(create=True)
    item_dir = os.path.join(videos_dir, video_id)
    video_path = os.path.join(item_dir, "video.mp4")
    if not os.path.isfile(video_path):
        return None

    meta_path = os.path.join(item_dir, "metadata.json")
    thumb_path = os.path.join(item_dir, "thumbnail.jpg")

    metadata = {}
    if os.path.isfile(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
        except Exception:
            pass

    clean_t = resolve_clean_video_title(metadata)
    metadata["clean_title"] = clean_t
    if len(metadata.get("title", "")) > 60 or any(ind in metadata.get("title", "").lower() for ind in ["saniyelik", "video hazırla", "video oluştur"]):
        metadata["title"] = clean_t

    metadata["id"] = video_id
    metadata["video_path"] = video_path
    metadata["thumbnail_path"] = thumb_path if os.path.isfile(thumb_path) else None
    return metadata


def get_video_by_task_id(task_id: str) -> Optional[Dict[str, Any]]:
    """Finds an ingested Backlot video by its source generation task ID."""
    if not task_id:
        return None
    videos_dir = get_backlot_videos_dir(create=False)
    if not os.path.isdir(videos_dir):
        return None

    target_prefix = task_id[:8]
    for folder in os.listdir(videos_dir):
        if target_prefix in folder:
            video_meta = get_video(folder)
            if video_meta and video_meta.get("task_id") == task_id:
                return video_meta
    return None


def get_or_generate_social_pack(
    video_id: str,
    force_regenerate: bool = False,
    auto_generate: bool = True,
) -> Optional[Dict[str, Any]]:
    """Retrieves or generates the Viral Social Media Kit for a Backlot video.

    If force_regenerate is False and social_pack is already present in metadata.json,
    it returns the cached social pack immediately.
    If not present and auto_generate is True, it calls llm.generate_social_pack,
    saves the result to metadata.json, and returns it.
    """
    videos_dir = get_backlot_videos_dir(create=True)
    item_dir = os.path.join(videos_dir, video_id)
    if not os.path.isdir(item_dir):
        logger.warning(f"video directory not found: {video_id}")
        return None

    meta_path = os.path.join(item_dir, "metadata.json")
    metadata = {}
    if os.path.isfile(meta_path):
        try:
            with open(meta_path, "r", encoding="utf-8") as f:
                metadata = json.load(f)
        except Exception as e:
            logger.warning(f"failed to read metadata.json for {video_id}: {e}")

    # Check if valid cached social_pack already exists
    existing_pack = metadata.get("social_pack")
    if (
        not force_regenerate
        and isinstance(existing_pack, dict)
        and existing_pack.get("titles")
    ):
        return existing_pack

    if not auto_generate and not force_regenerate:
        return None

    # Generate via LLM
    subject = metadata.get("subject") or metadata.get("title") or video_id
    script = metadata.get("script") or ""
    try:
        from app.services import llm

        social_pack = llm.generate_social_pack(
            video_subject=subject, video_script=script
        )
    except Exception as e:
        logger.error(f"failed to generate social pack for {video_id}: {e}")
        return None

    if social_pack:
        metadata["social_pack"] = social_pack
        try:
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(metadata, f, ensure_ascii=False, indent=2)
            logger.info(f"saved social pack to metadata.json for video {video_id}")
        except Exception as e:
            logger.error(f"failed to save metadata with social pack for {video_id}: {e}")

    return social_pack


def delete_video(video_id: str) -> bool:
    """Permanently deletes a video from Backlot.

    ONLY called when user explicitly confirms deletion.
    """
    videos_dir = get_backlot_videos_dir(create=True)
    item_dir = os.path.join(videos_dir, video_id)
    if os.path.isdir(item_dir):
        try:
            shutil.rmtree(item_dir)
            logger.info(f"backlot video permanently deleted by user: {video_id}")
            return True
        except Exception as e:
            logger.error(f"failed to delete backlot video {video_id}: {e}")
            return False
    return False


def get_stats() -> Dict[str, Any]:
    """Returns total videos count and total disk usage in Backlot."""
    videos = list_videos()
    total_size = sum(v.get("file_size", 0) for v in videos)
    return {
        "count": len(videos),
        "total_bytes": total_size,
        "total_mb": round(total_size / (1024 * 1024), 2),
    }


def import_existing_tasks() -> int:
    """Scans storage/tasks/ for previously generated final videos and ingests them into Backlot."""
    tasks_root = utils.task_dir()
    if not os.path.isdir(tasks_root):
        return 0

    imported_count = 0
    try:
        for entry in os.scandir(tasks_root):
            if not entry.is_dir():
                continue
            task_id = entry.name
            task_path = entry.path

            # Look for final video
            final_videos = []
            for fname in os.listdir(task_path):
                if fname.startswith("final-") and fname.endswith(".mp4"):
                    final_videos.append(os.path.join(task_path, fname))

            if not final_videos:
                continue

            # Read script.json if available
            script_data = {}
            script_file = os.path.join(task_path, "script.json")
            if os.path.isfile(script_file):
                try:
                    with open(script_file, "r", encoding="utf-8") as f:
                        script_data = json.load(f)
                except Exception:
                    pass

            params = script_data.get("params", {})
            script_text = script_data.get("script", "")

            # Check if this task is already in backlot
            videos_dir = get_backlot_videos_dir(create=True)
            already_ingested = any(task_id[:8] in d for d in os.listdir(videos_dir) if os.path.isdir(os.path.join(videos_dir, d)))
            if already_ingested:
                continue

            ingested = ingest_task_video(
                task_id=task_id,
                final_video_paths=final_videos,
                params=params,
                video_script=script_text,
            )
            if ingested:
                imported_count += 1
    except Exception as e:
        logger.error(f"failed to import existing tasks into Backlot: {e}")

    logger.info(f"imported {imported_count} existing videos into Backlot")
    return imported_count


def get_or_analyze_hook(
    video_id: str,
    force: bool = False,
) -> Optional[Dict[str, Any]]:
    """Retrieves or analyzes viral hook & retention score for a Backlot video."""
    video = get_video(video_id)
    if not video:
        logger.warning(f"video not found for hook analysis: {video_id}")
        return None

    item_dir = os.path.dirname(video["video_path"])
    meta_path = os.path.join(item_dir, "metadata.json")

    existing_hook = video.get("hook_analysis")
    if not force and isinstance(existing_hook, dict) and existing_hook.get("score") is not None:
        return existing_hook

    subject = video.get("subject") or video.get("title") or video_id
    script = video.get("script") or ""
    try:
        hook_data = llm.analyze_hook(video_script=script, video_subject=subject)
    except Exception as e:
        logger.error(f"failed to analyze hook for {video_id}: {e}")
        return None

    if hook_data:
        video["hook_analysis"] = hook_data
        try:
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(video, f, ensure_ascii=False, indent=2)
            logger.info(f"saved hook analysis to metadata.json for video {video_id}")
        except Exception as e:
            logger.error(f"failed to save metadata with hook analysis for {video_id}: {e}")

    return hook_data


def generate_and_save_cover(
    video_id: str,
    title: str = "",
    subtitle: str = "",
    theme: str = "yellow",
    position: str = "center",
    timestamp: float = 1.0,
) -> Optional[Dict[str, Any]]:
    """Generates a high-CTR YouTube Shorts cover image for a Backlot video."""
    video = get_video(video_id)
    if not video:
        logger.warning(f"video not found for cover generation: {video_id}")
        return None

    video_path = video["video_path"]
    item_dir = os.path.dirname(video_path)
    cover_path = os.path.join(item_dir, "cover.jpg")
    meta_path = os.path.join(item_dir, "metadata.json")

    chosen_title = (title or "").strip()
    if not chosen_title:
        chosen_title = video.get("title") or video.get("subject") or "SHORTS VİDEOSU"

    success = cover_service.generate_shorts_cover(
        video_path=video_path,
        output_path=cover_path,
        title=chosen_title,
        subtitle=subtitle.strip(),
        theme=theme,
        position=position,
        timestamp=timestamp,
    )

    if success and os.path.isfile(cover_path):
        video["has_cover"] = True
        video["cover_updated_at"] = int(time.time())
        video["cover_settings"] = {
            "title": chosen_title,
            "subtitle": subtitle.strip(),
            "theme": theme,
            "position": position,
            "timestamp": timestamp,
            "updated_at": datetime.now().isoformat(),
        }
        thumb_path = os.path.join(item_dir, "thumbnail.jpg")
        try:
            shutil.copy2(cover_path, thumb_path)
            video["has_thumbnail"] = True
        except Exception as e:
            logger.warning(f"failed to sync thumbnail.jpg: {e}")

        try:
            with open(meta_path, "w", encoding="utf-8") as f:
                json.dump(video, f, ensure_ascii=False, indent=2)
        except Exception as e:
            logger.warning(f"could not update metadata for cover: {e}")

        return {
            "success": True,
            "cover_path": cover_path,
            "cover_url": f"/api/videos/{video_id}/cover?t={video['cover_updated_at']}",
        }

    return None


def get_cover_path(video_id: str) -> Optional[str]:
    """Returns the cover image path if it exists."""
    video = get_video(video_id)
    if not video:
        return None
    item_dir = os.path.dirname(video["video_path"])
    cover_path = os.path.join(item_dir, "cover.jpg")
    return cover_path if os.path.isfile(cover_path) and os.path.getsize(cover_path) > 0 else None


def get_video_segments(video_id: str, force: bool = False) -> List[Dict[str, Any]]:
    """Returns the timeline segments (scenes) of the video with search terms and previews."""
    video = get_video(video_id)
    if not video:
        return []

    item_dir = os.path.dirname(video["video_path"])
    meta_path = os.path.join(item_dir, "metadata.json")
    video_path = video["video_path"]

    # If segments already computed, and not forcing recalculation
    existing_segments = video.get("segments")
    if not force and existing_segments and isinstance(existing_segments, list) and len(existing_segments) > 0:
        return existing_segments

    task_id = video.get("task_id", "")
    material_sources = []
    clip_dur = 4.0
    search_terms = []

    if task_id:
        script_file = os.path.join(utils.task_dir(task_id), "script.json")
        if os.path.isfile(script_file):
            try:
                with open(script_file, "r", encoding="utf-8") as f:
                    sdata = json.load(f)
                    material_sources = sdata.get("material_sources") or []
                    params = sdata.get("params") or {}
                    clip_dur = float(params.get("video_clip_duration") or 4.0)
                    search_terms = sdata.get("search_terms") or []
            except Exception as e:
                logger.warning(f"failed to read task script for segments: {e}")

    duration = float(video.get("duration") or 0.0)
    if duration <= 0:
        try:
            from moviepy.video.io.VideoFileClip import VideoFileClip
            with VideoFileClip(video_path) as clip:
                duration = float(clip.duration or 0.0)
        except Exception:
            duration = 30.0

    seg_dir = os.path.join(item_dir, "segments")
    os.makedirs(seg_dir, exist_ok=True)

    segments = []

    # Case 1: Exact materials from task script (highest accuracy, exactly 13 scenes when 13 materials)
    if material_sources:
        cum_t = 0.0
        for i, mat in enumerate(material_sources):
            if cum_t >= duration - 0.2:
                break
            mat_dur = float(mat.get("duration") or clip_dur)
            take_len = min(mat_dur, clip_dur)
            st = round(cum_t, 2)
            et = round(min(duration, cum_t + take_len), 2)
            term = mat.get("search_term") or (search_terms[i] if i < len(search_terms) else f"Sahne {i+1}")
            segments.append({
                "index": i,
                "start_time": st,
                "end_time": et,
                "duration": round(et - st, 2),
                "search_term": term,
                "provider": mat.get("provider", "pexels"),
            })
            cum_t += take_len

        # Ensure last segment extends to total duration
        if segments and segments[-1]["end_time"] < duration - 0.05:
            segments[-1]["end_time"] = round(duration, 2)
            segments[-1]["duration"] = round(duration - segments[-1]["start_time"], 2)

    # Case 2: FFmpeg scene detection for videos without task script
    if not segments:
        scene_cuts = []
        try:
            cmd = [
                "ffmpeg", "-i", video_path,
                "-filter:v", "select='gt(scene,0.22)',showinfo",
                "-f", "null", "-"
            ]
            res = subprocess.run(cmd, stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True, timeout=15)
            pts_times = re.findall(r"pts_time:([0-9\.]+)", res.stderr or "")
            scene_cuts = [float(t) for t in pts_times if float(t) > 0.8 and float(t) < duration - 0.8]
        except Exception as e:
            logger.debug(f"ffmpeg scene detection failed: {e}")

        if len(scene_cuts) >= 2:
            all_points = [0.0] + sorted(scene_cuts) + [duration]
            clean_points = [0.0]
            for pt in all_points[1:]:
                if pt - clean_points[-1] >= 1.5:
                    clean_points.append(pt)
            if clean_points[-1] < duration:
                clean_points[-1] = duration

            for i in range(len(clean_points) - 1):
                st = round(clean_points[i], 2)
                et = round(clean_points[i + 1], 2)
                term = search_terms[i] if i < len(search_terms) else f"Sahne {i+1}"
                segments.append({
                    "index": i,
                    "start_time": st,
                    "end_time": et,
                    "duration": round(et - st, 2),
                    "search_term": term,
                })

    # Case 3: Fallback uniform 4.0s slicing
    if not segments:
        step = 4.0
        num_segs = max(1, round(duration / step))
        seg_dur = duration / num_segs
        for i in range(num_segs):
            st = round(i * seg_dur, 2)
            et = round(duration if i == num_segs - 1 else (i + 1) * seg_dur, 2)
            term = search_terms[i] if i < len(search_terms) else f"Sahne {i+1}"
            segments.append({
                "index": i,
                "start_time": st,
                "end_time": et,
                "duration": round(et - st, 2),
                "search_term": term,
            })

    # Generate preview frames for each segment
    for seg in segments:
        i = seg["index"]
        st = seg["start_time"]
        et = seg["end_time"]
        preview_file = f"segment_{i}.jpg"
        preview_path = os.path.join(seg_dir, preview_file)

        if force or not os.path.isfile(preview_path):
            mid_t = round(st + min(1.0, (et - st) / 2.0), 2)
            try:
                subprocess.run(
                    [
                        "ffmpeg", "-y", "-ss", str(mid_t), "-i", video_path,
                        "-vf", "scale='min(360,iw)':-1", "-vframes", "1", "-q:v", "4", preview_path
                    ],
                    stdout=subprocess.PIPE,
                    stderr=subprocess.PIPE,
                    timeout=5,
                )
            except Exception as e:
                logger.debug(f"segment preview failed for {i}: {e}")
        seg["has_preview"] = os.path.isfile(preview_path)

    video["segments"] = segments
    try:
        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(video, f, ensure_ascii=False, indent=2)
    except Exception as e:
        logger.warning(f"failed to save segments to metadata: {e}")

    return segments


def save_uploaded_cover(video_id: str, file_bytes: bytes) -> Dict[str, Any]:
    """Saves an uploaded image (e.g. from ChatGPT) as 9:16 Shorts cover (1080x1920)."""
    video = get_video(video_id)
    if not video:
        raise ValueError(f"Video bulunamadı: {video_id}")

    item_dir = os.path.dirname(video["video_path"])
    meta_path = os.path.join(item_dir, "metadata.json")
    cover_path = os.path.join(item_dir, "cover.jpg")

    import io
    from PIL import Image

    img = Image.open(io.BytesIO(file_bytes))
    if img.mode != "RGB":
        img = img.convert("RGB")

    # Target: 1080x1920 (9:16)
    target_w, target_h = 1080, 1920
    img_ratio = img.width / img.height
    target_ratio = target_w / target_h

    if abs(img_ratio - target_ratio) < 0.02:
        img_resized = img.resize((target_w, target_h), Image.Resampling.LANCZOS)
    else:
        if img_ratio > target_ratio:
            new_w = int(img.height * target_ratio)
            offset = (img.width - new_w) // 2
            img_cropped = img.crop((offset, 0, offset + new_w, img.height))
        else:
            new_h = int(img.width / target_ratio)
            offset = (img.height - new_h) // 2
            img_cropped = img.crop((0, offset, img.width, offset + new_h))
        img_resized = img_cropped.resize((target_w, target_h), Image.Resampling.LANCZOS)

    img_resized.save(cover_path, "JPEG", quality=95)

    video["has_cover"] = True
    video["cover_source"] = "uploaded"
    video["cover_updated_at"] = int(time.time())

    # Sync to thumbnail.jpg so gallery cards and external views display the cover
    thumb_path = os.path.join(item_dir, "thumbnail.jpg")
    try:
        shutil.copy2(cover_path, thumb_path)
        video["has_thumbnail"] = True
    except Exception as e:
        logger.warning(f"failed to sync thumbnail.jpg from cover: {e}")

    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(video, f, ensure_ascii=False, indent=2)

    logger.success(f"saved uploaded cover for {video_id} (1080x1920)")
    return {
        "success": True,
        "video_id": video_id,
        "cover_url": f"/api/videos/{video_id}/cover?t={int(time.time())}",
    }


def generate_ai_cover(video_id: str, prompt: str) -> Dict[str, Any]:
    """Generates a 9:16 AI image cover using local Fooocus RTX 4050."""
    video = get_video(video_id)
    if not video:
        raise ValueError(f"Video bulunamadı: {video_id}")

    item_dir = os.path.dirname(video["video_path"])
    meta_path = os.path.join(item_dir, "metadata.json")
    cover_path = os.path.join(item_dir, "cover.jpg")

    import base64
    import io
    import json
    import urllib.request
    from PIL import Image

    clean_prompt = (prompt or "").strip()[:1000]
    if not clean_prompt:
        subj = video.get("subject") or video.get("title") or "YouTube Shorts video"
        clean_prompt = f"A viral 9:16 vertical YouTube Shorts thumbnail about {subj}, high CTR 3D typography, cinematic dramatic lighting, hyper-realistic, 8k resolution"

    logger.info(f"generating AI cover via Fooocus for {video_id}...")
    req_data = json.dumps({
        "prompt": clean_prompt,
        "size": "720x1280",
        "model": "fooocus"
    }).encode("utf-8")

    target_urls = [
        "http://127.0.0.1:7865/v1/images/generations",
        "http://127.0.0.1:8765/v1/images/generations"
    ]
    img_data = None
    last_err = None
    for api_url in target_urls:
        try:
            req = urllib.request.Request(
                api_url,
                data=req_data,
                headers={"Content-Type": "application/json", "User-Agent": "Backlot"}
            )
            with urllib.request.urlopen(req, timeout=120) as resp:
                res_json = json.loads(resp.read().decode("utf-8"))
                if "data" in res_json and len(res_json["data"]) > 0 and "b64_json" in res_json["data"][0]:
                    img_data = base64.b64decode(res_json["data"][0]["b64_json"])
                    break
        except Exception as e:
            last_err = e
            continue

    if not img_data:
        raise RuntimeError(f"Fooocus AI motoruna ulaşılamadı veya görsel üretilemedi: {last_err}. Lütfen 'Fooocus AI' başlatıcısını açın.")

    img = Image.open(io.BytesIO(img_data))
    if img.mode != "RGB":
        img = img.convert("RGB")

    if img.size != (1080, 1920):
        img = img.resize((1080, 1920), Image.Resampling.LANCZOS)

    img.save(cover_path, "JPEG", quality=95)

    video["has_cover"] = True
    video["cover_source"] = "ai_generated"
    video["cover_prompt"] = clean_prompt
    video["cover_updated_at"] = int(time.time())

    thumb_path = os.path.join(item_dir, "thumbnail.jpg")
    try:
        shutil.copy2(cover_path, thumb_path)
        video["has_thumbnail"] = True
    except Exception as e:
        logger.warning(f"failed to sync thumbnail.jpg: {e}")

    with open(meta_path, "w", encoding="utf-8") as f:
        json.dump(video, f, ensure_ascii=False, indent=2)

    logger.success(f"generated AI cover for {video_id} (1080x1920)")
    return {
        "success": True,
        "video_id": video_id,
        "cover_url": f"/api/videos/{video_id}/cover?t={int(time.time())}",
    }


def get_segment_preview_path(video_id: str, segment_index: int) -> Optional[str]:
    """Returns the preview frame path for a given segment."""
    video = get_video(video_id)
    if not video:
        return None
    item_dir = os.path.dirname(video["video_path"])
    preview_path = os.path.join(item_dir, "segments", f"segment_{segment_index}.jpg")
    return preview_path if os.path.isfile(preview_path) else None


def search_segment_candidates(video_id: str, segment_index: int, query: str = "") -> List[Dict[str, Any]]:
    """Searches Pexels and Pixabay for replacement candidate clips for a segment."""
    video = get_video(video_id)
    if not video:
        return []

    segments = get_video_segments(video_id)
    if segment_index < 0 or segment_index >= len(segments):
        return []

    seg = segments[segment_index]
    term = (query or seg.get("search_term") or video.get("subject", "nature")).strip()

    aspect_str = video.get("aspect", "9:16")
    aspect = VideoAspect.portrait if aspect_str == "9:16" else (VideoAspect.landscape if aspect_str == "16:9" else VideoAspect.square)
    min_dur = max(1, int(seg.get("duration", 4)))

    candidates: List[MaterialInfo] = []
    try:
        candidates = material.search_videos_pexels(term, minimum_duration=min_dur, video_aspect=aspect)
    except Exception as e:
        logger.warning(f"pexels search failed: {e}")

    if not candidates:
        try:
            candidates = material.search_videos_pixabay(term, minimum_duration=min_dur, video_aspect=aspect)
        except Exception as e:
            logger.warning(f"pixabay search failed: {e}")

    results = []
    for c in candidates[:8]:
        sinfo = c.source_info if isinstance(c.source_info, dict) else {}
        results.append({
            "url": c.url,
            "duration": c.duration,
            "provider": c.provider,
            "source_page": sinfo.get("source_page"),
            "search_term": term,
        })
    return results


def replace_video_segment(
    video_id: str,
    segment_index: int,
    new_search_term: str = "",
    candidate_url: str = "",
) -> Dict[str, Any]:
    """Fast-replaces a video scene clip using FFmpeg without re-synthesizing audio or losing sync."""
    video = get_video(video_id)
    if not video:
        raise ValueError(f"Video {video_id} not found")

    video_path = video["video_path"]
    item_dir = os.path.dirname(video_path)
    meta_path = os.path.join(item_dir, "metadata.json")

    segments = get_video_segments(video_id)
    if segment_index < 0 or segment_index >= len(segments):
        raise ValueError(f"Invalid segment index: {segment_index}")

    target_seg = segments[segment_index]
    start_t = float(target_seg["start_time"])
    end_t = float(target_seg["end_time"])
    seg_dur = float(target_seg["duration"])
    total_dur = float(video.get("duration", end_t))

    aspect_str = video.get("aspect", "9:16")
    aspect = VideoAspect.portrait if aspect_str == "9:16" else (VideoAspect.landscape if aspect_str == "16:9" else VideoAspect.square)
    target_w, target_h = aspect.to_resolution()

    term = (new_search_term or target_seg.get("search_term") or video.get("subject", "nature")).strip()

    # Step 1: Acquire replacement clip
    replacement_raw_path = ""
    if candidate_url:
        replacement_raw_path = material.save_video(video_url=candidate_url)

    if not replacement_raw_path or not os.path.isfile(replacement_raw_path):
        candidates = search_segment_candidates(video_id, segment_index, query=term)
        if not candidates:
            # Fallback search with generic term
            candidates = search_segment_candidates(video_id, segment_index, query="cinematic background")
        if not candidates:
            raise ValueError(f"'{term}' için uygun klip bulunamadı. Lütfen başka bir arama kelimesi girin.")
        
        # Pick randomly from top 4 candidates for freshness
        chosen = random.choice(candidates[:min(len(candidates), 4)])
        replacement_raw_path = material.save_video(video_url=chosen["url"])

    if not replacement_raw_path or not os.path.isfile(replacement_raw_path):
        raise RuntimeError("Yeni klip indirilemedi")

    # Step 2: Slice & Concat with FFmpeg
    temp_dir = os.path.join(item_dir, f"temp_splice_{int(time.time())}_{random.randint(100,999)}")
    os.makedirs(temp_dir, exist_ok=True)

    try:
        part_files = []

        # Part 1: Video before target segment (0 -> start_t)
        if start_t > 0.05:
            part1 = os.path.join(temp_dir, "part1.mp4")
            cmd_p1 = [
                "ffmpeg", "-y", "-ss", "0", "-to", str(start_t),
                "-i", video_path,
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-an",
                part1,
            ]
            res1 = subprocess.run(cmd_p1, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
            if res1.returncode != 0 or not os.path.isfile(part1):
                raise RuntimeError(f"FFmpeg part1 kesilemedi: {res1.stderr.decode('utf-8', errors='ignore')}")
            part_files.append(part1)

        # Part 2: Replacement clip scaled, cropped, looped if needed, and trimmed to seg_dur
        part2 = os.path.join(temp_dir, "part2.mp4")
        filter_str = f"scale={target_w}:{target_h}:force_original_aspect_ratio=increase,crop={target_w}:{target_h},setsar=1,fps=30"
        cmd_p2 = [
            "ffmpeg", "-y",
            "-stream_loop", "-1",
            "-i", replacement_raw_path,
            "-t", str(seg_dur),
            "-vf", filter_str,
            "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-an",
            part2,
        ]
        res2 = subprocess.run(cmd_p2, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25)
        if res2.returncode != 0 or not os.path.isfile(part2):
            raise RuntimeError(f"Yeni klip FFmpeg ile işlenemedi: {res2.stderr.decode('utf-8', errors='ignore')}")
        part_files.append(part2)

        # Part 3: Video after target segment (end_t -> total_dur)
        if end_t < total_dur - 0.05:
            part3 = os.path.join(temp_dir, "part3.mp4")
            cmd_p3 = [
                "ffmpeg", "-y", "-ss", str(end_t),
                "-i", video_path,
                "-c:v", "libx264", "-preset", "ultrafast", "-crf", "18", "-an",
                part3,
            ]
            res3 = subprocess.run(cmd_p3, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
            if res3.returncode != 0 or not os.path.isfile(part3):
                raise RuntimeError(f"FFmpeg part3 kesilemedi: {res3.stderr.decode('utf-8', errors='ignore')}")
            part_files.append(part3)

        # Concat list file
        concat_txt = os.path.join(temp_dir, "concat.txt")
        with open(concat_txt, "w", encoding="utf-8") as f:
            for pf in part_files:
                f.write(f"file '{os.path.abspath(pf).replace(chr(92), '/')}'\n")

        # Concat video stream
        video_concat = os.path.join(temp_dir, "video_concat.mp4")
        cmd_concat = [
            "ffmpeg", "-y", "-f", "concat", "-safe", "0",
            "-i", concat_txt,
            "-c:v", "copy",
            video_concat,
        ]
        res_cc = subprocess.run(cmd_concat, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=20)
        if res_cc.returncode != 0 or not os.path.isfile(video_concat):
            raise RuntimeError("Video parçaları birleştirilemedi")

        # Mux with original audio and faststart
        final_new_video = os.path.join(temp_dir, "video_final.mp4")
        cmd_mux = [
            "ffmpeg", "-y",
            "-i", video_concat,
            "-i", video_path,
            "-map", "0:v:0",
            "-map", "1:a:0?",
            "-c:v", "copy",
            "-c:a", "copy",
            "-movflags", "+faststart",
            final_new_video,
        ]
        res_mux = subprocess.run(cmd_mux, stdout=subprocess.PIPE, stderr=subprocess.PIPE, timeout=25)
        if res_mux.returncode != 0 or not os.path.isfile(final_new_video) or os.path.getsize(final_new_video) == 0:
            raise RuntimeError("Ses ve yeni video birleştirilemedi")

        # Backup old video and replace
        backup_path = os.path.join(item_dir, "video_prev.mp4")
        shutil.copy2(video_path, backup_path)
        shutil.move(final_new_video, video_path)

        # Update segment info in metadata
        target_seg["search_term"] = term
        segments[segment_index] = target_seg
        video["segments"] = segments
        video["file_size"] = os.path.getsize(video_path)

        # Regenerate segment preview
        seg_dir = os.path.join(item_dir, "segments")
        os.makedirs(seg_dir, exist_ok=True)
        preview_path = os.path.join(seg_dir, f"segment_{segment_index}.jpg")
        mid_t = start_t + min(1.0, seg_dur / 2.0)
        try:
            subprocess.run(
                [
                    "ffmpeg", "-y", "-ss", str(mid_t), "-i", video_path,
                    "-vf", "scale='min(360,iw)':-1", "-vframes", "1", "-q:v", "4", preview_path
                ],
                stdout=subprocess.PIPE,
                stderr=subprocess.PIPE,
                timeout=5,
            )
        except Exception:
            pass

        # Update thumbnail if segment 0 was replaced
        if segment_index == 0:
            thumb_path = os.path.join(item_dir, "thumbnail.jpg")
            generate_thumbnail(video_path, thumb_path)

        with open(meta_path, "w", encoding="utf-8") as f:
            json.dump(video, f, ensure_ascii=False, indent=2)

        logger.success(f"segment {segment_index} replaced successfully for {video_id}")

        return {
            "success": True,
            "segment_index": segment_index,
            "search_term": term,
            "start_time": start_t,
            "end_time": end_t,
            "preview_url": f"/api/videos/{video_id}/segments/{segment_index}/preview?t={int(time.time())}",
        }
    finally:
        shutil.rmtree(temp_dir, ignore_errors=True)