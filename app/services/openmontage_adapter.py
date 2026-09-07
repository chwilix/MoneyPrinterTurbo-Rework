import base64
import json
import math
import os
import re
import shutil
import subprocess
import time
from typing import Any, Dict, List, Optional
from loguru import logger

from app.models.schema import VideoParams
from app.utils import utils

FPS = 30
KEN_BURNS_PRESETS = ["zoom-in", "pan-left", "zoom-out", "pan-right"]


def get_remotion_dir() -> str:
    """Returns absolute path to engines/remotion-composer."""
    return os.path.join(utils.root_dir(), "engines", "remotion-composer")


def is_local_available() -> bool:
    """Checks if Remotion engine dependencies are installed locally in current environment."""
    remotion_dir = get_remotion_dir()
    if not os.path.isdir(remotion_dir):
        return False
    node_modules = os.path.join(remotion_dir, "node_modules")
    if not os.path.isdir(node_modules):
        return False
    portable_node = os.path.join(utils.root_dir(), "tools", "node")
    if os.path.isdir(portable_node) and portable_node not in os.environ.get("PATH", ""):
        os.environ["PATH"] = f"{portable_node};{os.environ.get('PATH', '')}"
    npx_bin = shutil.which("npx.cmd") or shutil.which("npx")
    return npx_bin is not None


def _check_bridge_available() -> bool:
    """Checks if host bridge (port 8765) is reachable and has OpenMontage available."""
    import urllib.request
    for host in ("http://host.docker.internal:8765", "http://127.0.0.1:8765"):
        try:
            req = urllib.request.Request(f"{host}/openmontage/status")
            with urllib.request.urlopen(req, timeout=1.5) as resp:
                if resp.status == 200:
                    data = json.loads(resp.read().decode("utf-8"))
                    if data.get("available"):
                        return True
        except Exception:
            continue
    return False


def is_available() -> bool:
    """Checks if Remotion engine is available locally or via host bridge."""
    if is_local_available():
        return True
    return _check_bridge_available()


def _parse_srt_timestamp_to_ms(ts: str) -> int:
    """Convert SRT timestamp '00:01:23,456' to milliseconds."""
    ts = ts.strip().replace(".", ",")
    parts = ts.split(":")
    if len(parts) == 3:
        h = int(parts[0])
        m = int(parts[1])
        s_parts = parts[2].split(",")
        s = int(s_parts[0])
        ms = int(s_parts[1]) if len(s_parts) > 1 else 0
        return ((h * 3600) + (m * 60) + s) * 1000 + ms
    return 0


def parse_subtitle_segments(subtitle_path: Optional[str]) -> List[Dict[str, Any]]:
    """
    Parses .srt file into sentence-level segments with startMs, endMs, and text.
    Used to precisely align scene cuts with spoken sentences.
    """
    if not subtitle_path or not os.path.isfile(subtitle_path):
        return []

    segments = []
    try:
        with open(subtitle_path, "r", encoding="utf-8") as f:
            content = f.read()

        blocks = re.split(r"\n\s*\n", content.strip())
        for block in blocks:
            lines = [ln.strip() for ln in block.split("\n") if ln.strip()]
            if len(lines) < 2:
                continue

            time_line = ""
            text_lines = []
            for line in lines:
                if "-->" in line:
                    time_line = line
                elif not line.isdigit() and time_line:
                    text_lines.append(line)

            if not time_line or not text_lines:
                continue

            times = time_line.split("-->")
            if len(times) != 2:
                continue

            start_ms = _parse_srt_timestamp_to_ms(times[0])
            end_ms = _parse_srt_timestamp_to_ms(times[1])
            text = " ".join(text_lines).strip()
            text = re.sub(r"<[^>]+>", "", text)

            if text and end_ms > start_ms:
                segments.append({
                    "text": text,
                    "startMs": start_ms,
                    "endMs": end_ms,
                    "durationSeconds": (end_ms - start_ms) / 1000.0,
                })
    except Exception as e:
        logger.warning(f"failed parsing subtitle segments from {subtitle_path}: {e}")

    return segments


def parse_subtitles_to_words(
    subtitle_path: Optional[str],
    storyboard_plan: Optional[List[dict]] = None,
    audio_path: Optional[str] = None,
) -> List[Dict[str, Any]]:
    """
    Extracts word-level timestamps from Whisper .words.json or parses .srt.
    Enforces strict page breaks at sentence ends, scene boundaries, and natural speech pauses.
    Returns list of {"word": str, "startMs": int, "endMs": int, "pageBreakAfter": bool}.
    """
    if not subtitle_path or not os.path.isfile(subtitle_path):
        return []

    # Extract sequential sentence token lists from storyboard plan
    storyboard_sentence_tokens = []
    if storyboard_plan:
        for s in storyboard_plan:
            sent = str(s.get("sentence", "")).strip()
            if sent:
                toks = [re.sub(r"[^\w]", "", t).lower() for t in re.findall(r"\b\w+\b", sent) if t]
                if toks:
                    storyboard_sentence_tokens.append(toks)

    # 1. Prefer whisper .words.json if available
    words_json_path = f"{subtitle_path}.words.json"
    if os.path.isfile(words_json_path):
        try:
            with open(words_json_path, "r", encoding="utf-8") as f:
                raw_words = json.load(f)

            # Extra safety: If audio_path is provided, clamp timestamps to speech energy onset
            if audio_path and os.path.isfile(audio_path) and raw_words:
                try:
                    from app.services.subtitle import clamp_word_timestamps_to_audio_energy
                    raw_words = clamp_word_timestamps_to_audio_energy(audio_path, raw_words)
                except Exception as ce:
                    logger.debug(f"[Subtitle Sync] Audio energy clamping skipped: {ce}")

            captions = []
            num_raw = len(raw_words)
            cur_sb_idx = 0
            for idx, item in enumerate(raw_words):
                w = item.get("word", "").strip()
                if not w:
                    continue
                s_ms = int(round(float(item.get("start", 0)) * 1000))
                e_ms = int(round(float(item.get("end", 0)) * 1000))
                if e_ms <= s_ms:
                    e_ms = s_ms + 250

                is_punct_end = bool(re.search(r"[.!?…:;]$", w))

                # Check for natural speech pause before next word (> 280ms)
                has_long_pause = False
                if idx < num_raw - 1:
                    next_start = int(round(float(raw_words[idx + 1].get("start", 0)) * 1000))
                    if next_start - e_ms > 280:
                        has_long_pause = True

                # Check if word sequentially matches end of current storyboard sentence (UNCONDITIONAL boundary)
                is_sb_end = False
                if cur_sb_idx < len(storyboard_sentence_tokens):
                    target_last = storyboard_sentence_tokens[cur_sb_idx][-1]
                    clean_token = re.sub(r"[^\w]", "", w).lower()
                    if clean_token == target_last:
                        is_sb_end = True
                        cur_sb_idx += 1

                is_sentence_end = is_punct_end or is_sb_end or has_long_pause or (idx == num_raw - 1)
                captions.append({
                    "word": w,
                    "startMs": s_ms,
                    "endMs": e_ms,
                    "pageBreakAfter": is_sentence_end,
                })
            if captions:
                logger.info(f"loaded {len(captions)} word timings from {words_json_path}")
                return captions
        except Exception as e:
            logger.warning(f"failed reading words.json: {e}, falling back to srt parser")

    # 2. Parse standard .srt file
    captions = []
    segments = parse_subtitle_segments(subtitle_path)
    cur_sb_idx = 0
    for seg_idx, seg in enumerate(segments):
        words = seg["text"].split()
        if not words:
            continue
        duration_ms = max(200, seg["endMs"] - seg["startMs"])
        word_dur = duration_ms / len(words)
        for idx, word in enumerate(words):
            w_start = int(round(seg["startMs"] + idx * word_dur))
            w_end = int(round(seg["startMs"] + (idx + 1) * word_dur))
            is_last_in_seg = (idx == len(words) - 1)
            is_punct_end = bool(re.search(r"[.!?…:;]$", word))

            # Check for pause before next segment
            has_pause = False
            if is_last_in_seg and seg_idx < len(segments) - 1:
                next_start = segments[seg_idx + 1]["startMs"]
                if next_start - w_end > 280:
                    has_pause = True

            clean_token = re.sub(r"[^\w]", "", word).lower()
            is_sb_end = False
            if cur_sb_idx < len(storyboard_sentence_tokens):
                target_last = storyboard_sentence_tokens[cur_sb_idx][-1]
                if clean_token == target_last:
                    is_sb_end = True
                    cur_sb_idx += 1

            is_sentence_end = is_last_in_seg or is_punct_end or has_pause or is_sb_end
            captions.append({
                "word": word,
                "startMs": w_start,
                "endMs": w_end,
                "pageBreakAfter": is_sentence_end,
            })

    return captions


def _normalize_host_path(file_path: str) -> str:
    """Normalizes container paths (/MoneyPrinterTurbo/...) or relative paths to host absolute paths."""
    if not file_path:
        return ""
    if file_path.startswith("/MoneyPrinterTurbo/"):
        rel = file_path[len("/MoneyPrinterTurbo/"):].lstrip("/\\")
        file_path = os.path.normpath(os.path.join(utils.root_dir(), rel))
    elif not os.path.isabs(file_path):
        candidate = os.path.normpath(os.path.join(utils.root_dir(), file_path))
        if os.path.exists(candidate):
            file_path = candidate
    return file_path


def _resolve_asset_to_remotion_src(
    file_path: str,
    task_public_dir: str,
    task_id: str,
) -> str:
    """
    Converts a file on disk into a format Remotion can reliably load:
    - Images & Audio -> base64 data URL (zero network/disk latency, works 100%)
    - Videos -> copied to engines/remotion-composer/public/tasks/{task_id}/...
    """
    file_path = _normalize_host_path(file_path)
    if not file_path or not os.path.isfile(file_path):
        return ""

    file_path = os.path.abspath(file_path)
    ext = os.path.splitext(file_path)[1].lower()

    if ext in [".jpg", ".jpeg", ".png", ".webp"]:
        mime = "image/jpeg" if ext in [".jpg", ".jpeg"] else "image/png" if ext == ".png" else "image/webp"
        with open(file_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("utf-8")
        return f"data:{mime};base64,{encoded}"

    if ext in [".mp3", ".wav", ".aac", ".m4a", ".ogg"]:
        mime = "audio/mp3" if ext == ".mp3" else "audio/wav" if ext == ".wav" else "audio/aac"
        with open(file_path, "rb") as f:
            encoded = base64.b64encode(f.read()).decode("utf-8")
        return f"data:{mime};base64,{encoded}"

    os.makedirs(task_public_dir, exist_ok=True)
    dest_filename = os.path.basename(file_path)
    dest_path = os.path.join(task_public_dir, dest_filename)
    if not os.path.exists(dest_path):
        try:
            os.link(file_path, dest_path)
        except Exception:
            shutil.copy2(file_path, dest_path)

    return f"tasks/{task_id}/{dest_filename}"


def build_scenes(
    materials: List[str],
    audio_duration: float,
    task_public_dir: str,
    task_id: str,
    clip_duration_sec: Optional[float] = None,
    storyboard_plan: Optional[List[dict]] = None,
    subtitle_segments: Optional[List[dict]] = None,
    captions: Optional[List[dict]] = None,
    params: Optional[Any] = None,
) -> List[Dict[str, Any]]:
    """
    Builds scene descriptors with intelligent sentence-level timing alignment,
    on-screen text overlays (ekran yazıları), and Ken Burns animations.
    """
    if not materials:
        return []

    target_frames = max(30, int(math.ceil(audio_duration * FPS)))
    num_materials = len(materials)

    # 1. If Storyboard Plan exists: align cut times strictly with spoken sentences
    scenes = []
    accumulated_frames = 0

    if storyboard_plan and len(storyboard_plan) > 0:
        plan_count = len(storyboard_plan)
        logger.info(f"[OpenMontage] Building scenes from Storyboard Plan ({plan_count} scenes, {num_materials} materials)")

        dur_frames_list: List[int] = []
        # Universal speech-to-sentence alignment:
        # Match each storyboard sentence to its actual spoken boundary in captions
        if captions and len(captions) >= plan_count:
            cur_word_idx = 0
            cut_times_ms = []
            for sc_idx, sc in enumerate(storyboard_plan[:-1]):
                sent = sc.get("sentence", "").strip().lower()
                sent_tokens = [re.sub(r"[^\w]", "", t) for t in re.findall(r"\b\w+\b", sent) if t]
                if not sent_tokens:
                    prev_cut = cut_times_ms[-1] if cut_times_ms else 0
                    rem_scenes = plan_count - sc_idx
                    rem_ms = int(audio_duration * 1000) - prev_cut
                    cut_times_ms.append(prev_cut + max(1500, rem_ms // rem_scenes))
                    continue

                last_tokens = sent_tokens[-3:]
                best_match_idx = None
                for w_idx in range(cur_word_idx, len(captions)):
                    w_clean = re.sub(r"[^\w]", "", captions[w_idx]["word"].lower())
                    if w_clean in last_tokens:
                        best_match_idx = w_idx
                        if w_idx == len(captions) - 1 or w_clean == last_tokens[-1]:
                            break

                if best_match_idx is not None:
                    end_ms = captions[best_match_idx]["endMs"]
                    cur_word_idx = best_match_idx + 1
                    if cur_word_idx < len(captions):
                        next_start = captions[cur_word_idx]["startMs"]
                        gap = max(0, next_start - end_ms)
                        cut_ms = end_ms + min(350, max(50, gap // 2))
                    else:
                        cut_ms = end_ms
                    cut_times_ms.append(cut_ms)
                else:
                    prev_cut = cut_times_ms[-1] if cut_times_ms else 0
                    rem_scenes = plan_count - sc_idx
                    rem_ms = int(audio_duration * 1000) - prev_cut
                    cut_times_ms.append(prev_cut + max(1500, rem_ms // rem_scenes))

            cut_times_ms.append(int(round(audio_duration * 1000)))

            prev_frame = 0
            for cut_ms in cut_times_ms:
                f = int(round((cut_ms / 1000.0) * FPS))
                dur_f = max(30, f - prev_frame)
                dur_frames_list.append(dur_f)
                prev_frame = f

            diff = target_frames - sum(dur_frames_list)
            if dur_frames_list:
                dur_frames_list[-1] = max(30, dur_frames_list[-1] + diff)
        else:
            # Distribute evenly if word timings not available
            base_f = target_frames // plan_count
            rem_f = target_frames % plan_count
            dur_frames_list = [base_f + (1 if i < rem_f else 0) for i in range(plan_count)]

        # Partition materials sequentially across storyboard scenes
        # 1. First check if scene_materials.json exists for this task (100% deterministic scene-clip locking)
        scene_mats_file = os.path.join(utils.task_dir(task_id), "scene_materials.json")
        scene_mats_map = {}
        if os.path.isfile(scene_mats_file):
            try:
                with open(scene_mats_file, "r", encoding="utf-8") as smf:
                    raw_map = json.load(smf)
                    for k, v in raw_map.items():
                        if isinstance(v, list):
                            scene_mats_map[str(k)] = [_normalize_host_path(p) for p in v if p]
                        elif isinstance(v, str) and v:
                            scene_mats_map[str(k)] = [_normalize_host_path(v)]
                logger.info(f"[OpenMontage] Loaded scene_materials mapping: {len(scene_mats_map)} scenes locked")
            except Exception as e:
                logger.warning(f"[OpenMontage] Failed reading scene_materials.json: {e}")

        # Also normalize materials input list
        normalized_materials = [_normalize_host_path(m) for m in materials if m]
        if normalized_materials:
            materials = normalized_materials
            num_materials = len(materials)

        mats_per_scene: List[List[str]] = []
        if scene_mats_map:
            for i in range(plan_count):
                mats = [p for p in scene_mats_map.get(str(i), []) if p and os.path.isfile(p)]
                if mats:
                    mats_per_scene.append(mats)
                elif i < num_materials and os.path.isfile(materials[i]):
                    mats_per_scene.append([materials[i]])
                elif num_materials > 0:
                    mats_per_scene.append([materials[i % num_materials]])
                else:
                    mats_per_scene.append([])
        elif num_materials >= plan_count:
            cur = 0
            base = num_materials // plan_count
            rem = num_materials % plan_count
            for i in range(plan_count):
                cnt = base + (1 if i < rem else 0)
                mats_per_scene.append(materials[cur:cur + cnt])
                cur += cnt
        else:
            for i in range(plan_count):
                mats_per_scene.append([materials[i % num_materials]])

        for i, sb_item in enumerate(storyboard_plan):
            scene_mats = mats_per_scene[i] if i < len(mats_per_scene) else [materials[i % num_materials]]
            dur_frames = dur_frames_list[i]
            dur_sec = dur_frames / FPS

            screen_text = sb_item.get("screen_text", "").strip()
            enable_screen_text = getattr(params, "openmontage_screen_text_enabled", True) if params else True
            if not enable_screen_text:
                screen_text = ""

            ken_burns = sb_item.get("ken_burns") or KEN_BURNS_PRESETS[i % len(KEN_BURNS_PRESETS)]
            raw_mg = sb_item.get("motion_graphic")
            motion_graphic = None
            if isinstance(raw_mg, dict) and raw_mg.get("type"):
                mg_type = raw_mg.get("type")
                allow_stat = getattr(params, "openmontage_stat_card_enabled", True) if params else True
                allow_progress = getattr(params, "openmontage_progress_bar_enabled", True) if params else True
                allow_comparison = getattr(params, "openmontage_comparison_card_enabled", True) if params else True

                if (
                    (mg_type == "stat" and allow_stat)
                    or (mg_type == "progress" and allow_progress)
                    or (mg_type == "comparison" and allow_comparison)
                ):
                    motion_graphic = dict(raw_mg)
                    pos_pref = getattr(params, "openmontage_graphic_position", "auto") if params else "auto"
                    if pos_pref and pos_pref != "auto":
                        motion_graphic["position"] = pos_pref
                    elif "position" not in motion_graphic or not motion_graphic["position"]:
                        motion_graphic["position"] = "top"

            trans_raw = str(sb_item.get("transition", "")).lower().strip()
            if trans_raw in ("slide-left", "slide-right", "wipe", "flip", "crossfade", "fade"):
                trans_type = trans_raw
                trans_dur = 12
            elif trans_raw in ("cut", "none"):
                trans_type = "none"
                trans_dur = 0
            else:
                trans_type = "fade"
                trans_dur = 12

            is_last_scene = (i == plan_count - 1)
            trans_to_next = "none" if is_last_scene else trans_type
            trans_dur_to_next = 0 if is_last_scene else trans_dur

            # Long Scene Diversification: If scene is long (> 4.5s) and we have a complementary clip,
            # split into two distinct sub-shots (Shot A: Establishing -> Shot B: Detail/Close-up)
            if len(scene_mats) >= 2 and dur_sec >= 4.5:
                dur_a = max(24, int(round(dur_frames * 0.55)))
                dur_b = max(20, dur_frames - dur_a)
                mat_a = scene_mats[0]
                mat_b = scene_mats[1]
                is_video_a = mat_a.lower().endswith((".mp4", ".mov", ".webm", ".mkv"))
                is_video_b = mat_b.lower().endswith((".mp4", ".mov", ".webm", ".mkv"))
                res_a = _resolve_asset_to_remotion_src(mat_a, task_public_dir, task_id)
                res_b = _resolve_asset_to_remotion_src(mat_b, task_public_dir, task_id)

                kb_b = "pan-left" if "zoom" in str(ken_burns).lower() else "zoom-in"
                internal_trans_dur = 8

                # Sub-shot A: Establishing angle with on-screen text & graphic
                scenes.append({
                    "src": res_a,
                    "durationInFrames": dur_a + internal_trans_dur,
                    "type": "video" if is_video_a else "image",
                    "kenBurns": ken_burns,
                    "fadeInFrames": 0,
                    "fadeOutFrames": 0,
                    "screenText": screen_text,
                    "motionGraphic": motion_graphic,
                    "transition": "fade",
                    "transitionDurationFrames": internal_trans_dur,
                })
                accumulated_frames += dur_a

                # Sub-shot B: Close-up / detail angle (seamless narration continuation)
                scenes.append({
                    "src": res_b,
                    "durationInFrames": dur_b + trans_dur_to_next,
                    "type": "video" if is_video_b else "image",
                    "kenBurns": kb_b,
                    "fadeInFrames": 0,
                    "fadeOutFrames": 0,
                    "screenText": "",
                    "motionGraphic": None,
                    "transition": trans_to_next,
                    "transitionDurationFrames": trans_dur_to_next,
                })
                accumulated_frames += dur_b
            else:
                src_mat = scene_mats[0]
                is_video = src_mat.lower().endswith((".mp4", ".mov", ".webm", ".mkv"))
                resolved_src = _resolve_asset_to_remotion_src(src_mat, task_public_dir, task_id)

                scenes.append({
                    "src": resolved_src,
                    "durationInFrames": dur_frames + trans_dur_to_next,
                    "type": "video" if is_video else "image",
                    "kenBurns": ken_burns,
                    "fadeInFrames": 0,
                    "fadeOutFrames": 0,
                    "screenText": screen_text,
                    "motionGraphic": motion_graphic,
                    "transition": trans_to_next,
                    "transitionDurationFrames": trans_dur_to_next,
                })
                accumulated_frames += dur_frames

        # Adjust last scene so net non-overlapped duration perfectly matches target frames
        diff = target_frames - accumulated_frames
        if scenes and diff != 0:
            scenes[-1]["durationInFrames"] = max(30, scenes[-1]["durationInFrames"] + diff)

        return scenes

    # 2. Standard flow: Distribute among materials with auto sentence matching
    if subtitle_segments and len(subtitle_segments) >= num_materials:
        # Cut at actual speech sentence boundaries!
        segs_per_mat = len(subtitle_segments) / num_materials
        for i in range(num_materials):
            src = materials[i]
            is_video = src.lower().endswith((".mp4", ".mov", ".webm", ".mkv"))
            idx_start = int(round(i * segs_per_mat))
            idx_end = int(round((i + 1) * segs_per_mat))
            sub_group = subtitle_segments[idx_start:idx_end]
            if sub_group:
                dur_sec = (sub_group[-1]["endMs"] - sub_group[0]["startMs"]) / 1000.0
                dur_frames = max(30, int(round(dur_sec * FPS)))
                # Extract first few words as screen punchline
                first_sentence = sub_group[0]["text"]
                words = first_sentence.split()
                screen_text = " ".join(words[:3]).upper() if len(words) >= 2 else ""
            else:
                dur_frames = max(30, target_frames // num_materials)
                screen_text = ""

            is_last = (i == num_materials - 1)
            trans_to_next = "none" if is_last else "fade"
            trans_dur = 0 if is_last else 12

            resolved_src = _resolve_asset_to_remotion_src(src, task_public_dir, task_id)
            effect = KEN_BURNS_PRESETS[i % len(KEN_BURNS_PRESETS)]

            scenes.append({
                "src": resolved_src,
                "durationInFrames": dur_frames + trans_dur,
                "type": "video" if is_video else "image",
                "kenBurns": effect,
                "fadeInFrames": 0,
                "fadeOutFrames": 0,
                "screenText": screen_text,
                "transition": trans_to_next,
                "transitionDurationFrames": trans_dur,
            })
            accumulated_frames += dur_frames

        diff = target_frames - accumulated_frames
        if scenes and diff != 0:
            scenes[-1]["durationInFrames"] = max(30, scenes[-1]["durationInFrames"] + diff)

        return scenes

    # 3. Fallback: clip duration cycling
    if clip_duration_sec and clip_duration_sec > 0:
        base_clip_frames = max(30, int(round(clip_duration_sec * FPS)))
    else:
        base_clip_frames = max(30, int(round((audio_duration / num_materials) * FPS)))

    mat_idx = 0
    while accumulated_frames < target_frames:
        raw_src = materials[mat_idx % num_materials]
        remaining = target_frames - accumulated_frames
        dur = min(base_clip_frames, remaining)
        if dur < 15 and scenes:
            scenes[-1]["durationInFrames"] += dur
            accumulated_frames += dur
            break

        is_video = raw_src.lower().endswith((".mp4", ".mov", ".webm", ".mkv"))
        effect = KEN_BURNS_PRESETS[len(scenes) % len(KEN_BURNS_PRESETS)]
        resolved_src = _resolve_asset_to_remotion_src(raw_src, task_public_dir, task_id)

        is_last = (accumulated_frames + dur >= target_frames)
        trans_to_next = "none" if is_last else "fade"
        trans_dur = 0 if is_last else 12

        scenes.append({
            "src": resolved_src,
            "durationInFrames": dur + trans_dur,
            "type": "video" if is_video else "image",
            "kenBurns": effect,
            "fadeInFrames": 0,
            "fadeOutFrames": 0,
            "transition": trans_to_next,
            "transitionDurationFrames": trans_dur,
        })
        accumulated_frames += dur
        mat_idx += 1

    return scenes


def build_remotion_props(
    task_id: str,
    materials: List[str],
    audio_path: str,
    subtitle_path: Optional[str],
    audio_duration: float,
    params: VideoParams,
    bgm_file_override: Optional[str] = None,
) -> Dict[str, Any]:
    """Generates the props.json structure for MPTShorts Remotion composition."""
    remotion_public = os.path.join(get_remotion_dir(), "public")
    task_public_dir = os.path.join(remotion_public, "tasks", task_id)

    # 1. Normalize aspect ratio
    aspect_val = getattr(params, "video_aspect", "9:16")
    aspect_str = getattr(aspect_val, "value", str(aspect_val))
    if "16:9" in aspect_str or "横屏" in aspect_str:
        aspect = "16:9"
    elif "1:1" in aspect_str or "方形" in aspect_str:
        aspect = "1:1"
    else:
        aspect = "9:16"

    # 2. Extract subtitle segments and storyboard plan
    subtitle_segments = parse_subtitle_segments(subtitle_path)
    storyboard_plan = getattr(params, "storyboard_plan", None)

    captions = []
    if getattr(params, "subtitle_enabled", True):
        captions = parse_subtitles_to_words(
            subtitle_path,
            storyboard_plan=storyboard_plan,
            audio_path=audio_path,
        )

    # 3. Build scenes with sentence timing and on-screen text
    clip_dur = getattr(params, "video_clip_duration", 5)
    scenes = build_scenes(
        materials=materials,
        audio_duration=audio_duration,
        task_public_dir=task_public_dir,
        task_id=task_id,
        clip_duration_sec=clip_dur,
        storyboard_plan=storyboard_plan,
        subtitle_segments=subtitle_segments,
        captions=captions,
        params=params,
    )

    # Strictly align subtitle page breaks with scene cut boundaries!
    if captions and scenes:
        accum_frames = 0
        scene_cut_times_ms = set()
        for sc in scenes[:-1]:
            accum_frames += sc.get("durationInFrames", 0)
            scene_cut_times_ms.add(int(round((accum_frames / FPS) * 1000)))

        for cut_ms in sorted(scene_cut_times_ms):
            best_idx = None
            for idx, w in enumerate(captions):
                if w["startMs"] < cut_ms <= w["endMs"]:
                    best_idx = idx
                    break
                elif w["endMs"] <= cut_ms:
                    best_idx = idx
                elif w["startMs"] > cut_ms:
                    break
            if best_idx is not None and best_idx < len(captions):
                captions[best_idx]["pageBreakAfter"] = True

    # 5. Resolve audio & BGM
    voice_volume = float(getattr(params, "voice_volume", 1.0) or 1.0)
    bgm_volume = float(getattr(params, "bgm_volume", 0.2) or 0.2)

    resolved_audio_src = ""
    if audio_path and os.path.isfile(audio_path):
        resolved_audio_src = _resolve_asset_to_remotion_src(
            audio_path, task_public_dir, task_id
        )

    resolved_bgm_src = None
    bgm_type = getattr(params, "bgm_type", "random") if params else "random"
    bgm_file = getattr(params, "bgm_file", "") if params else ""
    from app.services import bgm as bgm_service
    from app.services.video import get_bgm_file

    bgm_enabled = bgm_service.should_use_bgm(bgm_type, bgm_volume)
    if bgm_enabled:
        bgm_path = (
            bgm_file_override
            if bgm_file_override is not None
            else get_bgm_file(
                bgm_type=bgm_type,
                bgm_file=bgm_file,
            )
        )
        if bgm_path and os.path.isfile(bgm_path):
            resolved_bgm_src = _resolve_asset_to_remotion_src(
                bgm_path, task_public_dir, task_id
            )
            logger.info(f"OpenMontage resolved BGM: {bgm_path} (volume={bgm_volume})")

    # 6. Styling params
    font_size = int(getattr(params, "font_size", 52) or 52)
    highlight_color = getattr(params, "highlight_color", "#FFE500") or "#FFE500"
    caption_color = getattr(params, "text_fore_color", "#FFFFFF") or "#FFFFFF"
    caption_position = getattr(params, "subtitle_position", "bottom") or "bottom"

    subtitle_style = str(getattr(params, "subtitle_style", "karaoke") or "karaoke").strip().lower()
    if subtitle_style not in ["karaoke", "mrbeast", "hormozi"]:
        subtitle_style = "karaoke"

    words_per_page = 4
    if subtitle_style == "mrbeast":
        words_per_page = 3
        if font_size in [52, 60]:
            font_size = 58
    elif subtitle_style == "hormozi":
        words_per_page = 2
        if font_size in [52, 60]:
            font_size = 64

    total_frames = max(30, int(math.ceil(audio_duration * FPS)))

    props = {
        "scenes": scenes,
        "audioSrc": resolved_audio_src,
        "voiceVolume": voice_volume,
        "bgmSrc": resolved_bgm_src,
        "bgmVolume": bgm_volume,
        "captions": captions,
        "wordsPerPage": words_per_page,
        "fontSize": font_size,
        "highlightColor": highlight_color,
        "captionColor": caption_color,
        "captionBackgroundColor": "rgba(0, 0, 0, 0.65)",
        "captionPosition": caption_position,
        "subtitleStyle": subtitle_style,
        "aspect": aspect,
        "durationInFrames": total_frames,
        "enableScreenText": getattr(params, "openmontage_screen_text_enabled", True),
        "enableMotionGraphics": True,
    }

    watermark_text = getattr(params, "watermark_text", "")
    if watermark_text:
        props["watermarkText"] = watermark_text
        props["watermarkPosition"] = getattr(params, "watermark_position", "top-right")
        props["watermarkOpacity"] = float(getattr(params, "watermark_opacity", 0.55) or 0.55)

    return props


def _render_openmontage_local(
    task_id: str,
    downloaded_materials: List[str],
    audio_path: str,
    subtitle_path: Optional[str],
    output_file: str,
    params: Any,
    audio_duration: float,
    bgm_file_override: Optional[str] = None,
) -> bool:
    """
    Renders video using OpenMontage Remotion Engine locally on host.
    """
    if not is_local_available():
        logger.error("OpenMontage Remotion Engine is not available locally")
        return False

    remotion_dir = get_remotion_dir()
    task_dir = utils.task_dir(task_id)
    props_path = os.path.join(task_dir, f"remotion_props_{int(time.time())}.json")
    task_public_dir = os.path.join(remotion_dir, "public", "tasks", task_id)

    try:
        props = build_remotion_props(
            task_id=task_id,
            materials=downloaded_materials,
            audio_path=audio_path,
            subtitle_path=subtitle_path,
            audio_duration=audio_duration,
            params=params,
            bgm_file_override=bgm_file_override,
        )

        with open(props_path, "w", encoding="utf-8") as pf:
            json.dump(props, pf, ensure_ascii=False, indent=2)

        scenes_with_text = sum(1 for s in props["scenes"] if s.get("screenText"))
        valid_scenes = [s for s in props.get("scenes", []) if s.get("src")]
        logger.info(
            f"OpenMontage props generated: {props_path} "
            f"({len(props['scenes'])} scenes, {len(valid_scenes)} valid with media, "
            f"{scenes_with_text} with on-screen text, "
            f"{len(props['captions'])} words, duration={audio_duration:.1f}s)"
        )

        if not valid_scenes:
            logger.error(
                f"[OpenMontage] No visual scenes with valid media files found for task {task_id}! "
                f"Aborting Remotion render to prevent pitch black video output."
            )
            return False

        # Prepare Remotion render command
        output_file_abs = os.path.abspath(output_file).replace("\\", "/")
        props_path_abs = os.path.abspath(props_path).replace("\\", "/")
        threads = getattr(params, "n_threads", 4) or 4
        concurrency = max(2, min(threads, 8))

        cmd = f'cmd.exe /c npx remotion render src/index.tsx MPTShorts "{output_file_abs}" "--props={props_path_abs}" --codec=h264 --concurrency={concurrency}'

        logger.info(f"Starting OpenMontage render for task {task_id}: {cmd}")
        start_time = time.time()

        res = subprocess.run(
            cmd,
            cwd=remotion_dir,
            stdout=subprocess.PIPE,
            stderr=subprocess.STDOUT,
            text=True,
            shell=True,
            encoding="utf-8",
            errors="replace",
            timeout=600,
        )

        elapsed = time.time() - start_time
        out_exists = os.path.isfile(output_file) and os.path.getsize(output_file) > 1024

        if res.returncode == 0 and out_exists:
            size_mb = os.path.getsize(output_file) / (1024 * 1024)
            logger.success(
                f"OpenMontage render succeeded! Output: {output_file} "
                f"({size_mb:.2f} MB, {elapsed:.1f}s)"
            )
            _sync_to_openmontage_backlot(
                task_id=task_id,
                output_file=output_file,
                params=params,
                audio_path=audio_path,
                audio_duration=audio_duration,
            )
            return True
        else:
            tail = res.stdout[-800:] if res.stdout else "no output"
            logger.error(
                f"OpenMontage render failed (code {res.returncode}).\nTail output:\n{tail}"
            )
            return False

    except Exception as e:
        logger.exception(f"OpenMontage render process encountered an exception: {e}")
        return False
    finally:
        if os.path.isdir(task_public_dir):
            try:
                shutil.rmtree(task_public_dir, ignore_errors=True)
            except Exception:
                pass


def _sync_to_openmontage_backlot(
    task_id: str,
    output_file: str,
    params: Any,
    audio_path: str,
    audio_duration: float,
) -> None:
    """Sync completed OpenMontage video into OpenMontage Backlot projects folder (port 4750)."""
    try:
        user_profile = os.environ.get("USERPROFILE") or ""
        candidates = [
            os.path.join(user_profile, "Desktop", "OpenMontage"),
            os.path.join(utils.root_dir(), "..", "OpenMontage"),
            r"C:\Users\chwili\Desktop\OpenMontage",
        ]
        om_root = next((c for c in candidates if os.path.isdir(c)), None)
        if not om_root:
            return

        subject = getattr(params, "video_subject", "") or getattr(params, "video_script", "")[:40] or task_id
        clean_slug = re.sub(r"[^\w\s-]", "", subject, flags=re.UNICODE).strip().replace(" ", "-")[:40] or task_id
        proj_dir = os.path.join(om_root, "projects", clean_slug)
        renders_dir = os.path.join(proj_dir, "renders")
        artifacts_dir = os.path.join(proj_dir, "artifacts")
        os.makedirs(renders_dir, exist_ok=True)
        os.makedirs(artifacts_dir, exist_ok=True)

        dst_render = os.path.join(renders_dir, os.path.basename(output_file))
        if os.path.isfile(output_file) and not os.path.isfile(dst_render):
            try:
                os.link(output_file, dst_render)
            except Exception:
                shutil.copy2(output_file, dst_render)

        title = getattr(params, "video_subject", "") or clean_slug.replace("-", " ").title()
        with open(os.path.join(proj_dir, "project.json"), "w", encoding="utf-8") as f:
            json.dump({
                "title": title[:80],
                "pipeline_type": "remotion-explainer",
                "created_at": time.strftime("%Y-%m-%dT%H:%M:%S"),
            }, f, ensure_ascii=False, indent=2)

        with open(os.path.join(proj_dir, "checkpoint_script.json"), "w", encoding="utf-8") as f:
            json.dump({
                "status": "completed",
                "pipeline_type": "remotion-explainer",
                "artifacts": {"script": getattr(params, "video_script", "")},
            }, f, ensure_ascii=False, indent=2)

        with open(os.path.join(proj_dir, "checkpoint_compose.json"), "w", encoding="utf-8") as f:
            json.dump({
                "status": "completed",
                "pipeline_type": "remotion-explainer",
            }, f, ensure_ascii=False, indent=2)

        sb_plan = getattr(params, "storyboard_plan", []) or []
        if sb_plan:
            with open(os.path.join(artifacts_dir, "scene_plan.json"), "w", encoding="utf-8") as f:
                json.dump({"scenes": sb_plan}, f, ensure_ascii=False, indent=2)

        logger.info(f"[OpenMontage Backlot] Project synced to port 4750 board: {proj_dir}")
    except Exception as e:
        logger.warning(f"[OpenMontage Backlot] Sync skipped: {e}")


def _render_openmontage_via_bridge(
    task_id: str,
    downloaded_materials: List[str],
    audio_path: str,
    subtitle_path: Optional[str],
    output_file: str,
    params: Any,
    audio_duration: float,
    bgm_file_override: Optional[str] = None,
) -> bool:
    """
    Renders video by forwarding task to the host bridge (port 8765).
    Used when running inside Docker container.
    """
    import urllib.request
    logger.info(f"[OpenMontage] Forwarding render of task {task_id} to host bridge...")

    params_dict = {}
    if hasattr(params, "model_dump"):
        params_dict = params.model_dump()
    elif hasattr(params, "dict"):
        params_dict = params.dict()
    elif isinstance(params, dict):
        params_dict = params
    elif hasattr(params, "__dict__"):
        params_dict = {k: v for k, v in params.__dict__.items() if not k.startswith("_")}

    payload = {
        "task_id": task_id,
        "downloaded_materials": downloaded_materials,
        "audio_path": audio_path,
        "subtitle_path": subtitle_path,
        "output_file": output_file,
        "params": params_dict,
        "audio_duration": audio_duration,
        "bgm_file_override": bgm_file_override,
    }

    data_bytes = json.dumps(payload).encode("utf-8")
    for host in ("http://host.docker.internal:8765", "http://127.0.0.1:8765"):
        try:
            req = urllib.request.Request(
                f"{host}/openmontage/render",
                data=data_bytes,
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=900) as resp:
                if resp.status == 200:
                    res_json = json.loads(resp.read().decode("utf-8"))
                    if res_json.get("success") and os.path.isfile(output_file) and os.path.getsize(output_file) > 1024:
                        size_mb = os.path.getsize(output_file) / (1024 * 1024)
                        logger.success(
                            f"[OpenMontage Bridge] Render succeeded: {output_file} ({size_mb:.2f} MB)"
                        )
                        return True
                    else:
                        logger.error(f"[OpenMontage Bridge] Render failed: {res_json.get('error')}")
                        return False
        except Exception as e:
            logger.warning(f"[OpenMontage Bridge] connection attempt to {host} failed: {e}")
            continue

    return False


def render_openmontage_video(
    task_id: str,
    downloaded_materials: List[str],
    audio_path: str,
    subtitle_path: Optional[str],
    output_file: str,
    params: Any,
    audio_duration: float,
    bgm_file_override: Optional[str] = None,
) -> bool:
    """
    Renders video using OpenMontage Remotion Engine.
    Dispatches to local node if available, or host bridge if in container.
    """
    if is_local_available():
        return _render_openmontage_local(
            task_id=task_id,
            downloaded_materials=downloaded_materials,
            audio_path=audio_path,
            subtitle_path=subtitle_path,
            output_file=output_file,
            params=params,
            audio_duration=audio_duration,
            bgm_file_override=bgm_file_override,
        )
    if _check_bridge_available():
        return _render_openmontage_via_bridge(
            task_id=task_id,
            downloaded_materials=downloaded_materials,
            audio_path=audio_path,
            subtitle_path=subtitle_path,
            output_file=output_file,
            params=params,
            audio_duration=audio_duration,
            bgm_file_override=bgm_file_override,
        )

    logger.error("OpenMontage Remotion Engine is not available locally or via host bridge.")
    return False

