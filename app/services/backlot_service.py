import json
import os
import shutil
import subprocess
from datetime import datetime
from typing import Any, Dict, List, Optional
from loguru import logger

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


def generate_thumbnail(video_path: str, thumbnail_path: str) -> bool:
    """Generates a high quality thumbnail from the video at 1.0s or mid-duration."""
    if not os.path.isfile(video_path):
        return False

    os.makedirs(os.path.dirname(thumbnail_path), exist_ok=True)

    # 1. Try ffmpeg CLI (scale down to max 540px width for fast web rendering)
    try:
        cmd = [
            "ffmpeg",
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
            "ffmpeg",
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
        "script": video_script,
        "duration": round(duration, 2),
        "aspect": aspect,
        "voice_name": voice_name,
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
    except Exception as e:
        logger.warning(f"could not auto-generate social pack during ingestion for {video_id}: {e}")

    with open(dest_meta, "w", encoding="utf-8") as f:
        json.dump(metadata, f, ensure_ascii=False, indent=2)

    logger.success(f"video successfully ingested into Backlot: id={video_id}, title={subject}")
    return metadata


def cleanup_task_cache(task_id: str, keep_final_video: bool = False) -> None:
    """Safely cleans up stock cache videos and task intermediate temp files.

    Permanent Backlot videos are NEVER touched by this.
    """
    cleaned_count = 0
    cleaned_bytes = 0

    # 1. Clean downloaded stock cache videos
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
            logger.info(f"cleaned stock cache videos: {cleaned_count} files ({round(cleaned_bytes / (1024 * 1024), 2)} MB)")
        except Exception as e:
            logger.warning(f"error while cleaning cache_videos: {e}")

    # 2. Clean temporary files in task directory (keep final video if requested)
    task_path = os.path.join(utils.task_dir(), task_id)
    if os.path.isdir(task_path):
        try:
            for item in os.listdir(task_path):
                if item.startswith("final-") and keep_final_video:
                    continue
                if item in ("script.json", "metadata.json"):
                    continue
                # Remove audio chunks, intermediate combined clips, words.json, srt
                item_path = os.path.join(task_path, item)
                if os.path.isfile(item_path):
                    try:
                        os.remove(item_path)
                    except OSError:
                        pass
                elif os.path.isdir(item_path) and item.startswith("temp"):
                    try:
                        shutil.rmtree(item_path, ignore_errors=True)
                    except OSError:
                        pass
        except Exception as e:
            logger.warning(f"error while cleaning task directory {task_id}: {e}")

    # Ensure storage dirs are ready for subsequent generation
    os.makedirs(cache_dir, exist_ok=True)
    os.makedirs(utils.task_dir(), exist_ok=True)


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

            metadata["has_social_pack"] = bool(
                metadata.get("social_pack")
                and isinstance(metadata.get("social_pack"), dict)
                and metadata.get("social_pack", {}).get("titles")
            )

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

    metadata["id"] = video_id
    metadata["video_path"] = video_path
    metadata["thumbnail_path"] = thumb_path if os.path.isfile(thumb_path) else None
    return metadata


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