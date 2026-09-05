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


def generate_flux_image(prompt: str, size: str = "1024x1536", model: str = "flux") -> str:
    """
    Pollinations Flux AI kullanarak yuksek kaliteli, 9:16 dikey gorseller uretir.
    MoneyPrinterTurbo'nun /images/generations isteklerine b64_json formatinda yanit doner.
    """
    width, height = 720, 1280  # Standart dikey (9:16)
    if "x" in size:
        try:
            w_str, h_str = size.lower().split("x")
            w, h = int(w_str), int(h_str)
            if w > h:
                width, height = 1280, 720  # Yatay
            elif w == h:
                width, height = 1024, 1024  # Kare
            else:
                width, height = 720, 1280  # Dikey
        except Exception:
            pass

    clean_prompt = prompt.strip()
    quality_terms = ["photo", "cinematic", "realistic", "4k", "8k", "render", "illustration", "anime"]
    if not any(t in clean_prompt.lower() for t in quality_terms):
        final_prompt = f"cinematic photography of {clean_prompt}, dramatic lighting, sharp focus, 8k resolution, photorealistic"
    else:
        final_prompt = f"{clean_prompt}, 8k resolution, sharp focus"

    model_name = (model or "flux").strip().lower()
    if model_name not in ["flux", "flux-realism", "flux-anime", "flux-3d", "turbo"]:
        model_name = "flux"

    seed = random.randint(1, 99999999)
    encoded_prompt = urllib.parse.quote(final_prompt)
    url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={width}&height={height}&model={model_name}&nologo=true&seed={seed}"

    req = urllib.request.Request(
        url,
        headers={
            "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36"
        },
    )

    try:
        with urllib.request.urlopen(req, timeout=45) as resp:
            image_bytes = resp.read()
            if not image_bytes:
                raise ValueError("Boş görsel verisi alındı.")
            return base64.b64encode(image_bytes).decode("utf-8")
    except Exception as e:
        if model_name != "turbo":
            print(f"[Bridge - Görsel] Flux zaman aşımı veya hata ({e}), Turbo ile yeniden deneniyor...")
            fallback_url = f"https://image.pollinations.ai/prompt/{encoded_prompt}?width={width}&height={height}&model=turbo&nologo=true&seed={seed}"
            fb_req = urllib.request.Request(
                fallback_url,
                headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64)"},
            )
            with urllib.request.urlopen(fb_req, timeout=30) as fb_resp:
                fb_bytes = fb_resp.read()
                if fb_bytes:
                    return base64.b64encode(fb_bytes).decode("utf-8")
        raise

FOOOCUS_PORTS = [7865, 7860]
_active_fooocus_port = 7865
_last_fooocus_check = 0.0
_fooocus_alive = False


def is_fooocus_running() -> bool:
    global _last_fooocus_check, _fooocus_alive, _active_fooocus_port
    now = time.time()
    if now - _last_fooocus_check < 10.0:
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
    # 1. Yerel Fooocus (NVIDIA RTX 4050 GPU + Juggernaut XL)
    if is_fooocus_running():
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
        except Exception as e:
            print(f"[Bridge - Görsel] Yerel Fooocus çağrısında hata ({e}), bulut yedeğe geçiliyor...")

    # 2. Bulut Yedek (Pollinations / Flux)
    print(f"[Bridge - Görsel] Bulut Flux servisi kullanılıyor...")
    return generate_flux_image(prompt=prompt, size=size, model=model)


class CodexBridgeHandler(http.server.BaseHTTPRequestHandler):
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
            auth["active_engine"] = "Fooocus (RTX 4050 / Juggernaut XL)" if fooocus_online else "Flux Cloud"
            auth["models"] = ["fooocus", "juggernaut-xl", "flux", "flux-realism", "turbo"]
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
                    {"id": "flux", "object": "model", "owned_by": "pollinations", "active": True},
                    {"id": "flux-realism", "object": "model", "owned_by": "pollinations", "active": True},
                    {"id": "turbo", "object": "model", "owned_by": "pollinations", "active": True},
                ],
            }
            self.send_response(200)
            self.send_header("Content-type", "application/json")
            self.end_headers()
            self.wfile.write(json.dumps(models_data).encode("utf-8"))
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
                        "message": f"Flux bridge error: {str(e)}",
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
        else:
            self.send_response(404)
            self.end_headers()

    def log_message(self, format, *args):
        pass


if __name__ == "__main__":
    print("=" * 65)
    print(f" MoneyPrinterTurbo - Codex Köprüsü")
    print(f" Adres: http://127.0.0.1:{PORT}")
    print("=" * 65)
    print(" [OK] Metin & Senaryo : ChatGPT Plus (Codex CLI)")
    if is_fooocus_running():
        print(f" [OK] Görsel Motoru    : Fooocus (NVIDIA RTX 4050 / Port {_active_fooocus_port})")
    else:
        print(" [BILGI] Görsel Motoru : Pollinations Flux (Bulut Yedek)")
    print("=" * 65)
    print(" Kapatmak için bu pencereyi kapatabilir veya Ctrl + C yapabilirsiniz.\n")
    socketserver.TCPServer.allow_reuse_address = True
    server = socketserver.ThreadingTCPServer(("0.0.0.0", PORT), CodexBridgeHandler)
    server.daemon_threads = True
    try:
        server.serve_forever()
    except KeyboardInterrupt:
        server.shutdown()

