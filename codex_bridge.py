import base64
import http.server
import json
import os
import random
import socket
import socketserver
import sys
import time
import urllib.parse
import urllib.request

if hasattr(sys.stdout, "reconfigure"):
    try:
        sys.stdout.reconfigure(encoding="utf-8")
    except Exception:
        pass

root_dir = os.path.dirname(os.path.abspath(__file__))
if root_dir not in sys.path:
    sys.path.insert(0, root_dir)

from app.services.llm import _find_codex_executable, check_codex_auth, _generate_codex_response

PORT = 8765

FOOOCUS_PORTS = [7865, 7860]
_active_fooocus_port = 7865
_last_fooocus_check = 0.0
_fooocus_alive = False


def is_fooocus_running() -> bool:
    global _last_fooocus_check, _fooocus_alive, _active_fooocus_port
    now = time.time()
    if now - _last_fooocus_check < 5.0:
        return _fooocus_alive

    _last_fooocus_check = now
    for p in FOOOCUS_PORTS:
        try:
            with socket.create_connection(("127.0.0.1", p), timeout=0.15):
                _active_fooocus_port = p
                _fooocus_alive = True
                return True
        except Exception:
            continue

    _fooocus_alive = False
    return False


DEFAULT_NEGATIVE_PROMPT = (
    "ugly, deformed eyes, bad anatomy, deformed face, distorted facial features, "
    "poorly drawn face, mutated features, blurry background crowd, duplicate, "
    "morbid, mutilated, extra limbs, extra fingers, mutated hands, poorly drawn hands, "
    "poorly drawn eyes, cross-eyed, low quality, artifacts"
)


def generate_bridge_image(
    prompt: str,
    size: str = "720x1280",
    model: str = "fooocus",
    negative_prompt: str = "",
) -> str:
    # Yalnızca Yerel Fooocus (NVIDIA RTX 4050 GPU + Juggernaut XL)
    if not is_fooocus_running():
        raise RuntimeError(
            "Yerel Fooocus AI motoru (Port 7865) çalışmıyor! "
            "Lütfen masaüstünüzdeki 'Fooocus AI' kısayolunu açın."
        )

    try:
        print(f"[Bridge - Görsel] Yerel Fooocus (RTX 4050 / Port {_active_fooocus_port}) ile üretiliyor...")
        final_neg = (negative_prompt or "").strip()
        if not final_neg:
            final_neg = DEFAULT_NEGATIVE_PROMPT
        else:
            final_neg = f"{DEFAULT_NEGATIVE_PROMPT}, {final_neg}"

        clean_prompt = prompt.strip()
        face_keywords = ["face", "man", "woman", "person", "dancer", "portrait", "doctor", "physician", "peasant", "figure"]
        if any(k in clean_prompt.lower() for k in face_keywords):
            if "sharp focus" not in clean_prompt.lower() and "close-up" not in clean_prompt.lower():
                clean_prompt = f"{clean_prompt}, sharp detailed facial features, realistic skin texture, photorealistic portrait"

        req_data = json.dumps({
            "prompt": clean_prompt,
            "negative_prompt": final_neg,
            "size": size,
            "model": model or "fooocus"
        }).encode("utf-8")
        api_url = f"http://127.0.0.1:{_active_fooocus_port}/v1/images/generations"
        req = urllib.request.Request(
            api_url,
            data=req_data,
            headers={"Content-Type": "application/json"}
        )
        with urllib.request.urlopen(req, timeout=300) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if "data" in data and len(data["data"]) > 0 and "b64_json" in data["data"][0]:
                return data["data"][0]["b64_json"]
            raise ValueError(f"Fooocus beklenmeyen formatta yanıt verdi: {data}")
    except Exception as e:
        print(f"[Bridge - Görsel HATA] Fooocus üretim hatası: {e}")
        raise


class CodexBridgeHandler(http.server.BaseHTTPRequestHandler):
    def end_headers(self):
        self.send_header("Access-Control-Allow-Origin", "*")
        self.send_header("Access-Control-Allow-Methods", "GET, POST, OPTIONS")
        self.send_header("Access-Control-Allow-Headers", "*")
        super().end_headers()

    def do_OPTIONS(self):
        self.send_response(200)
        self.end_headers()

    def do_GET(self):
        clean_path = self.path.split("?")[0]
        if clean_path in ("/ping", "/health"):
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(b'{"status":"ok"}')
            return
        elif clean_path == "/status":
            auth = check_codex_auth()
            auth["image_support"] = True
            fooocus_online = is_fooocus_running()
            auth["fooocus_online"] = fooocus_online
            auth["active_engine"] = "Fooocus (RTX 4050 / Juggernaut XL)" if fooocus_online else "Fooocus (Kapalı)"
            auth["models"] = ["fooocus", "juggernaut-xl"]
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(auth).encode("utf-8"))
        elif clean_path in ("/v1/models", "/models"):
            fooocus_online = is_fooocus_running()
            models_data = {
                "object": "list",
                "data": [
                    {"id": "fooocus", "object": "model", "owned_by": "local_rtx4050", "active": fooocus_online},
                    {"id": "juggernaut-xl", "object": "model", "owned_by": "local_rtx4050", "active": fooocus_online},
                ],
            }
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(models_data).encode("utf-8"))
        elif clean_path == "/openmontage/status":
            try:
                from app.services import openmontage_adapter
                avail = openmontage_adapter.is_local_available()
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"available": avail}).encode("utf-8"))
            except Exception as e:
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"available": False, "error": str(e)}).encode("utf-8"))
        else:
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps({"status": "running", "image_support": True}).encode("utf-8"))

    def do_POST(self):
        clean_path = self.path.split("?")[0]

        # 1. OpenAI Uyumlu Görsel Üretim Uç Noktası
        if clean_path.endswith("/images/generations"):
            try:
                content_length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(content_length).decode("utf-8")
                data = json.loads(body)

                prompt = data.get("prompt", "")
                size = data.get("size", "720x1280")
                model = data.get("model", "fooocus")
                negative_prompt = data.get("negative_prompt", "")

                print(f"[Bridge - Görsel] İstek alındı: \"{prompt[:60]}...\" (Model: {model}, Boyut: {size})")
                t0 = time.time()
                b64_img = generate_bridge_image(
                    prompt=prompt,
                    size=size,
                    model=model,
                    negative_prompt=negative_prompt,
                )
                elapsed = time.time() - t0
                print(f"[Bridge - Görsel] Başarıyla üretildi! ({elapsed:.1f} sn, ~{len(b64_img)//1024} KB)")

                response_payload = {
                    "created": int(time.time()),
                    "data": [
                        {
                            "b64_json": b64_img
                        }
                    ]
                }
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps(response_payload).encode("utf-8"))
            except Exception as e:
                print(f"[Bridge - Görsel HATA] {e}")
                self.send_response(500)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                err_payload = {
                    "error": {
                        "message": f"Fooocus üretim hatası: {str(e)}",
                        "type": "bridge_error",
                    }
                }
                self.wfile.write(json.dumps(err_payload).encode("utf-8"))

        # 2. Codex LLM Metin / Senaryo Uç Noktası
        elif clean_path == "/exec":
            content_length = int(self.headers.get("Content-Length", 0))
            body = self.rfile.read(content_length).decode("utf-8")
            data = json.loads(body)
            prompt = data.get("prompt", "")
            model_name = data.get("model_name", "")
            print(f"[Bridge - Metin] ChatGPT Plus (Codex) çağrılıyor: \"{prompt[:60]}...\"")
            try:
                result = _generate_codex_response(prompt, model_name=model_name)
                print("[Bridge - Metin] Başarıyla yanıt alındı!")
                self.send_response(200)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(
                    json.dumps({"success": True, "text": result}).encode("utf-8")
                )
            except Exception as e:
                print(f"[Bridge - Metin HATA] {e}")
                self.send_response(500)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(
                    json.dumps({"success": False, "error": str(e)}).encode("utf-8")
                )

        # 3. OpenMontage Remotion Render Köprüsü (Docker -> Host)
        elif clean_path == "/openmontage/render":
            try:
                content_length = int(self.headers.get("Content-Length", 0))
                body = self.rfile.read(content_length).decode("utf-8")
                data = json.loads(body)

                task_id = data.get("task_id", "")
                print(f"[Bridge - OpenMontage] Render isteği alındı: task_id={task_id}")

                def _to_host(p):
                    if not p:
                        return ""
                    if p.startswith("/MoneyPrinterTurbo/"):
                        p = p[len("/MoneyPrinterTurbo/"):].lstrip("/\\")
                    if not os.path.isabs(p):
                        p = os.path.normpath(os.path.join(root_dir, p))
                    return p

                import importlib
                from app.services import openmontage_adapter
                from app.models.schema import VideoParams
                importlib.reload(openmontage_adapter)

                downloaded_materials = [_to_host(m) for m in data.get("downloaded_materials", [])]
                audio_path = _to_host(data.get("audio_path", ""))
                subtitle_path = _to_host(data.get("subtitle_path")) if data.get("subtitle_path") else None
                output_file = _to_host(data.get("output_file", ""))
                bgm_file_override = _to_host(data.get("bgm_file_override")) if data.get("bgm_file_override") else None
                audio_duration = float(data.get("audio_duration", 0.0))

                params_dict = data.get("params", {})
                try:
                    params_obj = VideoParams(**params_dict)
                except Exception:
                    class DictWrapper:
                        def __init__(self, d):
                            for k, v in d.items():
                                setattr(self, k, v)
                    params_obj = DictWrapper(params_dict)

                if "storyboard_plan" in params_dict and not getattr(params_obj, "storyboard_plan", None):
                    setattr(params_obj, "storyboard_plan", params_dict["storyboard_plan"])

                # Translate scene_materials.json in task_dir if present
                task_dir = os.path.join(root_dir, "storage", "tasks", task_id)
                sm_file = os.path.join(task_dir, "scene_materials.json")
                if os.path.isfile(sm_file):
                    try:
                        with open(sm_file, "r", encoding="utf-8") as smf:
                            sm_data = json.load(smf)
                        translated_sm = {}
                        for k, v in sm_data.items():
                            if isinstance(v, list):
                                translated_sm[k] = [_to_host(item) for item in v if item]
                            elif isinstance(v, str) and v:
                                translated_sm[k] = [_to_host(v)]
                        with open(sm_file, "w", encoding="utf-8") as smf:
                            json.dump(translated_sm, smf, ensure_ascii=False, indent=2)
                        print(f"[Bridge - OpenMontage] scene_materials.json host yollarına dönüştürüldü ({len(translated_sm)} sahne)")
                    except Exception as sm_err:
                        print(f"[Bridge - OpenMontage] scene_materials.json dönüştürme uyarısı: {sm_err}")

                success = openmontage_adapter._render_openmontage_local(
                    task_id=task_id,
                    downloaded_materials=downloaded_materials,
                    audio_path=audio_path,
                    subtitle_path=subtitle_path,
                    output_file=output_file,
                    params=params_obj,
                    audio_duration=audio_duration,
                    bgm_file_override=bgm_file_override,
                )

                if success:
                    print(f"[Bridge - OpenMontage] Render BAŞARILI: {output_file}")
                    self.send_response(200)
                    self.send_header("Content-type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"success": True, "output_file": output_file}).encode("utf-8"))
                else:
                    print(f"[Bridge - OpenMontage] Render BAŞARISIZ: task_id={task_id}")
                    self.send_response(500)
                    self.send_header("Content-type", "application/json")
                    self.end_headers()
                    self.wfile.write(json.dumps({"success": False, "error": "render failed"}).encode("utf-8"))
            except Exception as e:
                print(f"[Bridge - OpenMontage HATA] {e}")
                self.send_response(500)
                self.send_header("Content-type", "application/json")
                self.end_headers()
                self.wfile.write(json.dumps({"success": False, "error": str(e)}).encode("utf-8"))
        else:
            self.send_response(404)
            self.end_headers()


    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    print("=" * 65)
    print(f" MoneyPrinterTurbo - Codex & Fooocus Köprüsü")
    print(f" Adres: http://127.0.0.1:{PORT}")
    print("=" * 65)
    print(" [OK] Metin & Senaryo : ChatGPT Plus (Codex CLI)")
    if is_fooocus_running():
        print(f" [OK] Görsel Motoru    : Fooocus (NVIDIA RTX 4050 / Port {_active_fooocus_port})")
    else:
        print(" [UYARI] Görsel Motoru : Fooocus KAPALI (Masaüstünden 'Fooocus AI' başlatıcısını açın)")
    print("=" * 65)
    print(" Kapatmak için bu pencereyi kapatabilir veya Ctrl + C yapabilirsiniz.\n")
    socketserver.TCPServer.allow_reuse_address = True
    server = socketserver.ThreadingTCPServer(("0.0.0.0", PORT), CodexBridgeHandler)
    server.daemon_threads = True
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()

