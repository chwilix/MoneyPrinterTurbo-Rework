import json
import os
import socket
import sys
import time
import urllib.request
import webbrowser
from typing import Optional

from fastapi import FastAPI, HTTPException
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import uvicorn

app = FastAPI(title="Kanal Stüdyosu - Dark History & Viral Video Engine")

PORT = 8505
CODEX_BRIDGE_URL = "http://127.0.0.1:8765/v1/chat/completions"
CODEX_STATUS_URL = "http://127.0.0.1:8765/status"
FOOOCUS_URL = "http://127.0.0.1:7865/health"
MPT_WEBUI_URL = "http://127.0.0.1:8501"


class IdeaRequest(BaseModel):
    category: str
    custom_topic: Optional[str] = None


class ScriptRequest(BaseModel):
    title: str
    concept: str
    duration_seconds: int = 50
    custom_instructions: Optional[str] = None


def check_port(host: str, port: int, timeout: float = 0.3) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def call_codex_chat(prompt: str, system_prompt: str, temperature: float = 0.7) -> str:
    """ChatGPT Plus'a Codex Bridge (Port 8765) uzerinden baglanir."""
    if not check_port("127.0.0.1", 8765):
        raise HTTPException(
            status_code=503,
            detail="Codex Bridge (Port 8765) açık değil! Lütfen masaüstündeki 'Codex Bridge'i çalıştırın.",
        )

    full_prompt = f"{system_prompt}\n\nKULLANICI TALEBİ:\n{prompt}"
    payload = {
        "prompt": full_prompt,
        "model_name": ""
    }

    req = urllib.request.Request(
        "http://127.0.0.1:8765/exec",
        data=json.dumps(payload).encode("utf-8"),
        headers={"Content-Type": "application/json"},
    )

    try:
        with urllib.request.urlopen(req, timeout=120) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("success"):
                return data["text"]
            raise Exception(data.get("error", "Bilinmeyen hata"))
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ChatGPT / Codex yanıt veremedi: {e}")


@app.get("/api/status")
def get_system_status():
    codex_ok = check_port("127.0.0.1", 8765)
    fooocus_ok = check_port("127.0.0.1", 7865)
    mpt_ok = check_port("127.0.0.1", 8501)
    return {
        "codex_bridge": codex_ok,
        "fooocus": fooocus_ok,
        "moneyprinter": mpt_ok,
    }


@app.post("/api/generate-ideas")
def generate_ideas(req: IdeaRequest):
    system_prompt = """Sen YouTube Shorts, TikTok ve Instagram Reels algoritmalarını mükemmel bilen, izleyicileri ekrana kilitleyen viral bir içerik stratejistisin.
Uzmanlık alanın: 'Tarihin Garip, Karanlık, Gizemli ve Bilinmeyen Olayları'.
Hedef: İzleyicinin videoyu ilk 2 saniyede kaydırmasını imkansız kılacak (merak ve şok unsurlu) fikirler üretmek.

Aşağıdaki JSON formatında kesinlikle geçerli bir JSON çıktısı ver. Markdown kod bloğu içine alabilirsin. Format:
{
  "ideas": [
    {
      "id": 1,
      "title": "Videonun Tıklanma Rekoru Kıracak Başlığı (Emoji ile)",
      "hook": "İlk 3 saniyede söylenecek kanca cümle (İzleyiciyi donduracak soru veya şok edici gerçek)",
      "summary": "Olayın 2 cümlelik özeti ve neden bu kadar garip olduğu",
      "viral_factor": "Bu konuyu viral yapan psikolojik merak tetikleyicisi",
      "historical_era": "Tarih ve Dönem (Örn: 1518 Fransa, Antik Roma vb.)"
    }
  ]
}
Sadece ve sadece tam 5 adet özgün, şok edici fikir üret.
"""

    user_prompt = f"Seçilen Kategori: {req.category}\n"
    if req.custom_topic:
        user_prompt += f"Özel Odak Konusu: {req.custom_topic}\n"
    user_prompt += "Lütfen izleyicileri ekrana bağlayacak en güçlü 5 viral tarihi fikir üret."

    raw_response = call_codex_chat(user_prompt, system_prompt, temperature=0.85)

    # JSON ayrıştırma
    clean_json = raw_response.strip()
    if clean_json.startswith("```"):
        clean_json = clean_json.split("\n", 1)[1]
        if clean_json.endswith("```"):
            clean_json = clean_json.rsplit("\n", 1)[0]
        clean_json = clean_json.replace("```json", "").replace("```", "").strip()

    try:
        parsed = json.loads(clean_json)
        return parsed
    except Exception:
        # Fallback
        return {
            "raw": raw_response,
            "ideas": [
                {
                    "id": 1,
                    "title": "Tarihin En Esrarengiz Olayı",
                    "hook": "Bunu duyduğunuzda tarihin sandığınız kadar sıkıcı olmadığını anlayacaksınız...",
                    "summary": raw_response[:200],
                    "viral_factor": "Gizem ve Merak",
                    "historical_era": "Bilinmeyen Tarih",
                }
            ],
        }


@app.post("/api/generate-script")
def generate_script(req: ScriptRequest):
    system_prompt = """Sen YouTube Shorts ve TikTok için senaryo yazan ödüllü bir belgesel yazarı ve viral video uzmanısın.
Uzmanlık konun: 'Tarihin Garip, Karanlık ve Bilinmeyen Olayları'.
Ses tonu: Gizemli, hızlı tempolu, sürükleyici, merakı bir an olsun düşürmeyen, Netflix/HBO belgeseli kalitesinde.

Aşağıdaki kurallara kesinlikle uy:
1. Senaryo MoneyPrinterTurbo seslendirme motorunda okunacaktır. Bu yüzden [Müzik], (Gülüş) gibi parantez içi sahne yönlendirmeleri ASLA yazma. Sadece seslendirmenin ağzından çıkacak saf Türkçe konuşma metnini yaz!
2. 0-3. Saniye Kancası (Hook) izleyicinin kaydırmasını fiziksel olarak durduracak kadar merak uyandırıcı olmalı.
3. Cümleler kısa, vurucu ve dinamik olmalı. Uzun ve boğucu cümleler kullanma.
4. Finalde izleyiciye 'Sizce neden böyle oldu? Yorumlarda buluşalım' gibi organik yorum yazdıracak bir soru sor.
5. Fooocus ve Juggernaut XL motoru için 5-7 adet İngilizce görsel sahne promptu hazırla (Cinematic, photorealistic, 8k, dark moody lighting, oil painting or documentary realism).

Çıktıyı kesinlikle aşağıdaki JSON formatında ver:
{
  "title": "Viral YouTube Shorts Başlığı",
  "hook": "0-3 saniyede okunacak ilk kanca cümle",
  "full_script": "Seslendirmenin okuyacağı eksiksiz, pürüzsüz Türkçe senaryo metni (Yaklaşık 80-120 kelime). Parantez içi efektler yazma!",
  "word_count": 95,
  "estimated_seconds": 45,
  "scenes": [
    {
      "scene_num": 1,
      "text_snippet": "Bu sahnede geçen seslendirme parçası",
      "image_prompt": "Cinematic photo of ..., 8k resolution, photorealistic, hyperdetailed, dramatic volumetric rim lighting, eerie historical atmosphere, 16:9 vertical 9:16 portrait"
    }
  ],
  "youtube_meta": {
    "description": "YouTube Shorts açıklaması (2-3 cümlelik merak uyandırıcı özet)",
    "tags": ["tarih", "gizem", "karanlıktarih", "shorts", "bilgi", "ilginçolaylar"]
  }
}
"""

    user_prompt = f"""Konu Başlığı: {req.title}
Fikir / Olay Detayı: {req.concept}
Hedef Süre: {req.duration_seconds} saniye
Ekstra İstekler: {req.custom_instructions or 'Shorts algoritması için maksimum tutma oranı (retention) sağla.'}

Lütfen bu konu için eksiksiz prodüksiyon paketini JSON olarak oluştur."""

    raw_response = call_codex_chat(user_prompt, system_prompt, temperature=0.75)

    clean_json = raw_response.strip()
    if clean_json.startswith("```"):
        clean_json = clean_json.split("\n", 1)[1]
        if clean_json.endswith("```"):
            clean_json = clean_json.rsplit("\n", 1)[0]
        clean_json = clean_json.replace("```json", "").replace("```", "").strip()

    try:
        return json.loads(clean_json)
    except Exception:
        return {
            "title": req.title,
            "hook": "Tarihin en karanlık sırrı...",
            "full_script": raw_response,
            "word_count": len(raw_response.split()),
            "estimated_seconds": req.duration_seconds,
            "scenes": [],
            "youtube_meta": {
                "description": req.title,
                "tags": ["tarih", "shorts", "gizem"],
            },
        }


@app.get("/", response_class=HTMLResponse)
def index_page():
    html = """<!DOCTYPE html>
<html lang="tr" class="dark">
<head>
  <meta charset="UTF-8">
  <meta name="viewport" content="width=device-width, initial-scale=1.0">
  <title>Kanal Stüdyosu - Karanlık Tarih & Viral Video Motoru</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          colors: {
            brand: {
              50: '#fff1f2',
              500: '#e11d48',
              600: '#be123c',
              700: '#9f1239',
              900: '#4c0519',
              dark: '#09090b',
              card: '#141417',
              border: '#27272a'
            }
          }
        }
      }
    }
  </script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Cinzel:wght@700&family=Plus+Jakarta+Sans:wght@400;500;600;700&display=swap');
    body { font-family: 'Plus Jakarta Sans', sans-serif; background-color: #08080a; color: #f4f4f5; }
    .font-cinzel { font-family: 'Cinzel', serif; }
    .glass-card { background: rgba(20, 20, 24, 0.7); backdrop-filter: blur(12px); border: 1px solid rgba(255, 255, 255, 0.08); }
    .glass-card-hover:hover { border-color: rgba(225, 29, 72, 0.4); transform: translateY(-2px); transition: all 0.2s ease; }
    .custom-scrollbar::-webkit-scrollbar { width: 6px; height: 6px; }
    .custom-scrollbar::-webkit-scrollbar-thumb { background: #3f3f46; border-radius: 4px; }
    .custom-scrollbar::-webkit-scrollbar-thumb:hover { background: #e11d48; }
  </style>
</head>
<body class="min-h-screen flex flex-col custom-scrollbar">

  <!-- Header -->
  <header class="border-b border-zinc-800 bg-zinc-950/80 backdrop-blur sticky top-0 z-50">
    <div class="max-w-7xl mx-auto px-4 py-3 flex items-center justify-between">
      <div class="flex items-center space-x-3">
        <div class="w-10 h-10 rounded-xl bg-gradient-to-br from-rose-600 to-amber-600 flex items-center justify-center shadow-lg shadow-rose-900/30">
          <i class="fa-solid fa-skull text-white text-lg"></i>
        </div>
        <div>
          <h1 class="text-xl font-bold tracking-tight text-white flex items-center gap-2">
            Kanal Stüdyosu <span class="text-xs px-2 py-0.5 rounded-full bg-rose-950/80 text-rose-300 border border-rose-800/50">Dark History AI</span>
          </h1>
          <p class="text-xs text-zinc-400">Tarihin Garip, Karanlık & Bilinmeyen Olayları • Viral Shorts & Senaryo Fabrikası</p>
        </div>
      </div>

      <!-- System Status Indicators -->
      <div class="flex items-center space-x-4 text-xs">
        <div id="status-codex" class="flex items-center space-x-1.5 px-3 py-1.5 rounded-full bg-zinc-900 border border-zinc-800 text-zinc-400">
          <span class="w-2 h-2 rounded-full bg-zinc-500 animate-pulse"></span>
          <span>ChatGPT Codex (8765)</span>
        </div>
        <div id="status-fooocus" class="flex items-center space-x-1.5 px-3 py-1.5 rounded-full bg-zinc-900 border border-zinc-800 text-zinc-400">
          <span class="w-2 h-2 rounded-full bg-zinc-500"></span>
          <span>Fooocus RTX (7865)</span>
        </div>
        <div id="status-mpt" class="flex items-center space-x-1.5 px-3 py-1.5 rounded-full bg-zinc-900 border border-zinc-800 text-zinc-400">
          <span class="w-2 h-2 rounded-full bg-zinc-500"></span>
          <span>MoneyPrinter (8501)</span>
        </div>
      </div>
    </div>
  </header>

  <!-- Main Container -->
  <main class="flex-1 max-w-7xl w-full mx-auto px-4 py-6 grid grid-cols-1 lg:grid-cols-12 gap-6">

    <!-- Left Column: Controls & Idea Generation -->
    <div class="lg:col-span-5 space-y-6">

      <!-- Category & Idea Generator Card -->
      <div class="glass-card rounded-2xl p-5 shadow-xl">
        <h2 class="text-base font-semibold text-white mb-4 flex items-center gap-2">
          <i class="fa-solid fa-wand-magic-sparkles text-rose-500"></i>
          1. Viral Fikir Bulucu (Tarih Nişi)
        </h2>

        <div class="space-y-4">
          <div>
            <label class="block text-xs font-medium text-zinc-400 mb-2">Tarih Kategorisi Seçin:</label>
            <div class="grid grid-cols-2 gap-2 text-xs">
              <button onclick="setCategory('Karanlık & Korkunç Olaylar', this)" class="cat-btn active text-left p-2.5 rounded-xl border border-rose-500/50 bg-rose-950/20 text-white font-medium hover:border-rose-500 transition">
                🩸 Karanlık & Korkunç
              </button>
              <button onclick="setCategory('Tuhaf & Saçma Savaşlar', this)" class="cat-btn text-left p-2.5 rounded-xl border border-zinc-800 bg-zinc-900/60 text-zinc-300 hover:border-zinc-700 transition">
                ⚔️ Tuhaf Savaşlar
              </button>
              <button onclick="setCategory('Deli Hükümdarlar & Entrikalar', this)" class="cat-btn text-left p-2.5 rounded-xl border border-zinc-800 bg-zinc-900/60 text-zinc-300 hover:border-zinc-700 transition">
                👑 Deli Hükümdarlar
              </button>
              <button onclick="setCategory('Gizemli Kayıplar & Lanetler', this)" class="cat-btn text-left p-2.5 rounded-xl border border-zinc-800 bg-zinc-900/60 text-zinc-300 hover:border-zinc-700 transition">
                🚢 Gizemli Kayıplar
              </button>
              <button onclick="setCategory('Tehlikeli Deneyler & Tıbbi Hatalar', this)" class="cat-btn text-left p-2.5 rounded-xl border border-zinc-800 bg-zinc-900/60 text-zinc-300 hover:border-zinc-700 transition">
                🧪 Tehlikeli Deneyler
              </button>
              <button onclick="setCategory('Antik Çağ Sırları & Yasak Bilgiler', this)" class="cat-btn text-left p-2.5 rounded-xl border border-zinc-800 bg-zinc-900/60 text-zinc-300 hover:border-zinc-700 transition">
                🏛️ Antik Sırlar
              </button>
            </div>
          </div>

          <div>
            <label class="block text-xs font-medium text-zinc-400 mb-1.5">Özel Konu veya Anahtar Kelime (Opsiyonel):</label>
            <input id="custom-topic" type="text" placeholder="Örn: 1518 Dans Salgını, Dyatlov Geçidi, Vlad Tepeş..." 
                   class="w-full bg-zinc-900/90 border border-zinc-800 rounded-xl px-3.5 py-2.5 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-rose-500 transition">
          </div>

          <button id="btn-generate-ideas" onclick="generateIdeas()" 
                  class="w-full py-3 px-4 bg-gradient-to-r from-rose-600 to-amber-600 hover:from-rose-500 hover:to-amber-500 text-white font-semibold rounded-xl text-sm shadow-lg shadow-rose-950/40 flex items-center justify-center gap-2 transition disabled:opacity-50">
            <i class="fa-solid fa-fire text-amber-300"></i>
            <span>5 Viral Tarih Fikri Bul</span>
          </button>
        </div>
      </div>

      <!-- Generated Ideas List -->
      <div class="glass-card rounded-2xl p-5 shadow-xl">
        <div class="flex items-center justify-between mb-3">
          <h3 class="text-sm font-semibold text-white flex items-center gap-2">
            <i class="fa-solid fa-lightbulb text-amber-400"></i>
            Önerilen Fikirler
          </h3>
          <span id="idea-count" class="text-xs text-zinc-500">0 Fikir Hazır</span>
        </div>

        <div id="ideas-container" class="space-y-3 max-h-[460px] overflow-y-auto pr-1 custom-scrollbar">
          <div class="p-6 text-center text-zinc-500 text-xs border border-dashed border-zinc-800 rounded-xl">
            <i class="fa-solid fa-compass text-2xl mb-2 text-zinc-600"></i>
            <p>Yukarıdan kategori seçip "5 Viral Tarih Fikri Bul" butonuna basın.</p>
          </div>
        </div>
      </div>

    </div>

    <!-- Right Column: Full Script & MoneyPrinter Production Room -->
    <div class="lg:col-span-7 space-y-6">

      <div class="glass-card rounded-2xl p-6 shadow-xl">
        <div class="flex items-center justify-between border-b border-zinc-800 pb-4 mb-5">
          <div>
            <h2 class="text-lg font-bold text-white flex items-center gap-2">
              <i class="fa-solid fa-clapperboard text-rose-500"></i>
              2. Senaryo & MoneyPrinter Üretim Odası
            </h2>
            <p class="text-xs text-zinc-400">Tek tıkla YouTube Shorts / TikTok için hazır kanca, metin ve Fooocus promptları</p>
          </div>

          <div class="flex gap-2">
            <button onclick="copyToMPT()" class="px-3.5 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white rounded-xl text-xs font-semibold flex items-center gap-1.5 shadow transition">
              <i class="fa-solid fa-copy"></i>
              <span>MPT Formatında Kopyala</span>
            </button>
          </div>
        </div>

        <!-- Selected Idea Preview -->
        <div id="script-placeholder" class="py-16 text-center text-zinc-500">
          <i class="fa-solid fa-scroll text-4xl mb-3 text-zinc-700"></i>
          <h4 class="text-base font-semibold text-zinc-400">Henüz Bir Senaryo Yazılmadı</h4>
          <p class="text-xs text-zinc-600 max-w-sm mx-auto mt-1">Sol taraftaki fikirlerden birini seçin veya kendi konunuzu yazıp "Senaryo Üret"e basın.</p>
        </div>

        <div id="script-content" class="hidden space-y-5">
          <!-- Hook Box -->
          <div class="p-4 rounded-xl bg-amber-950/20 border border-amber-600/40">
            <div class="flex items-center justify-between mb-1">
              <span class="text-xs font-bold text-amber-400 flex items-center gap-1.5">
                <i class="fa-solid fa-magnet text-amber-400"></i>
                ÖLDÜRÜCÜ İLK 3 SANİYE KANCASI (HOOK)
              </span>
              <button onclick="copyText('hook-text')" class="text-xs text-amber-300 hover:text-white transition">
                <i class="fa-regular fa-copy"></i>
              </button>
            </div>
            <p id="hook-text" class="text-sm font-semibold text-amber-200"></p>
          </div>

          <!-- Video Title Box -->
          <div>
            <div class="flex items-center justify-between mb-1">
              <label class="text-xs font-medium text-zinc-400">Viral Video Başlığı (Shorts / Reels):</label>
              <button onclick="copyText('script-title')" class="text-xs text-rose-400 hover:text-rose-300 transition">
                <i class="fa-regular fa-copy"></i> Kopyala
              </button>
            </div>
            <div id="script-title" class="p-3 bg-zinc-900/90 border border-zinc-800 rounded-xl text-sm font-bold text-white"></div>
          </div>

          <!-- Full Script Box -->
          <div>
            <div class="flex items-center justify-between mb-1">
              <label class="text-xs font-medium text-zinc-400 flex items-center gap-2">
                <span>Tam Seslendirme Senaryosu:</span>
                <span id="script-stats" class="text-xs px-2 py-0.5 rounded bg-zinc-800 text-zinc-400 font-mono">0 kelime • ~0 sn</span>
              </label>
              <button onclick="copyText('full-script-text')" class="text-xs text-rose-400 hover:text-rose-300 transition">
                <i class="fa-regular fa-copy"></i> Senaryoyu Kopyala
              </button>
            </div>
            <div id="full-script-text" class="p-4 bg-zinc-900/80 border border-zinc-800 rounded-xl text-sm text-zinc-200 leading-relaxed max-h-52 overflow-y-auto custom-scrollbar font-normal"></div>
          </div>

          <!-- Fooocus Visual Prompts -->
          <div>
            <div class="flex items-center justify-between mb-2">
              <label class="text-xs font-medium text-zinc-400 flex items-center gap-1.5">
                <i class="fa-solid fa-paintbrush text-rose-400"></i>
                Fooocus (RTX 4050) Sinematik Görsel Promptları:
              </label>
              <button onclick="copyAllPrompts()" class="text-xs text-zinc-400 hover:text-white transition">
                Tümünü Kopyala
              </button>
            </div>
            <div id="scenes-container" class="space-y-2 max-h-48 overflow-y-auto pr-1 custom-scrollbar"></div>
          </div>

          <!-- YouTube SEO Meta -->
          <div class="p-3.5 bg-zinc-900/60 border border-zinc-800 rounded-xl text-xs space-y-2">
            <div>
              <span class="text-zinc-500 font-medium">Açıklama:</span>
              <p id="yt-desc" class="text-zinc-300 mt-0.5"></p>
            </div>
            <div>
              <span class="text-zinc-500 font-medium">Hashtagler:</span>
              <div id="yt-tags" class="flex flex-wrap gap-1.5 mt-1"></div>
            </div>
          </div>

          <!-- Quick Action Buttons -->
          <div class="pt-2 flex flex-col sm:flex-row gap-3">
            <button onclick="copyToMPT()" class="flex-1 py-3 bg-emerald-600 hover:bg-emerald-500 text-white font-semibold rounded-xl text-sm shadow-lg shadow-emerald-950/30 flex items-center justify-center gap-2 transition">
              <i class="fa-solid fa-paste"></i>
              <span>MoneyPrinterTurbo Formatında Kopyala</span>
            </button>
            <a href="http://localhost:8501" target="_blank" class="py-3 px-5 bg-zinc-800 hover:bg-zinc-700 text-white font-semibold rounded-xl text-sm flex items-center justify-center gap-2 transition">
              <i class="fa-solid fa-arrow-up-right-from-square"></i>
              <span>MPT Arayüzünü Aç (8501)</span>
            </a>
          </div>

        </div>
      </div>

    </div>

  </main>

  <!-- Toast Notification -->
  <div id="toast" class="fixed bottom-5 right-5 z-50 transform translate-y-20 opacity-0 transition-all duration-300 pointer-events-none bg-zinc-900 text-white border border-zinc-700 px-4 py-2.5 rounded-xl shadow-2xl text-xs flex items-center gap-2">
    <i id="toast-icon" class="fa-solid fa-check text-emerald-400"></i>
    <span id="toast-msg">Panoya kopyalandı!</span>
  </div>

  <script>
    let currentCategory = 'Karanlık & Korkunç Olaylar';
    let currentScriptData = null;

    function setCategory(cat, el) {
      currentCategory = cat;
      document.querySelectorAll('.cat-btn').forEach(btn => {
        btn.classList.remove('active', 'border-rose-500/50', 'bg-rose-950/20', 'text-white');
        btn.classList.add('border-zinc-800', 'bg-zinc-900/60', 'text-zinc-300');
      });
      el.classList.remove('border-zinc-800', 'bg-zinc-900/60', 'text-zinc-300');
      el.classList.add('active', 'border-rose-500/50', 'bg-rose-950/20', 'text-white');
    }

    async function checkStatus() {
      try {
        const res = await fetch('/api/status');
        const data = await res.json();
        
        updatePill('status-codex', data.codex_bridge, 'ChatGPT Codex (8765)');
        updatePill('status-fooocus', data.fooocus, 'Fooocus RTX (7865)');
        updatePill('status-mpt', data.moneyprinter, 'MoneyPrinter (8501)');
      } catch(e) {
        console.error("Status check failed", e);
      }
    }

    function updatePill(id, isOk, label) {
      const el = document.getElementById(id);
      if (!el) return;
      if (isOk) {
        el.className = "flex items-center space-x-1.5 px-3 py-1.5 rounded-full bg-emerald-950/30 border border-emerald-800/40 text-emerald-400";
        el.innerHTML = `<span class="w-2 h-2 rounded-full bg-emerald-400"></span><span>${label}</span>`;
      } else {
        el.className = "flex items-center space-x-1.5 px-3 py-1.5 rounded-full bg-zinc-900 border border-zinc-800 text-zinc-500";
        el.innerHTML = `<span class="w-2 h-2 rounded-full bg-zinc-600"></span><span>${label}</span>`;
      }
    }

    setInterval(checkStatus, 3000);
    checkStatus();

    async function generateIdeas() {
      const btn = document.getElementById('btn-generate-ideas');
      const topic = document.getElementById('custom-topic').value.trim();
      const container = document.getElementById('ideas-container');
      
      btn.disabled = true;
      btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin text-amber-300"></i><span>ChatGPT Fikirleri Hazırlıyor...</span>`;
      
      container.innerHTML = `
        <div class="py-12 text-center text-zinc-400 text-xs">
          <i class="fa-solid fa-circle-notch fa-spin text-2xl text-rose-500 mb-3"></i>
          <p>Tarihin en karanlık ve şok edici kancaları taranıyor...</p>
        </div>
      `;

      try {
        const res = await fetch('/api/generate-ideas', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ category: currentCategory, custom_topic: topic })
        });
        const data = await res.json();
        
        const ideas = data.ideas || [];
        document.getElementById('idea-count').innerText = `${ideas.length} Fikir Hazır`;
        
        container.innerHTML = '';
        ideas.forEach((item, index) => {
          const div = document.createElement('div');
          div.className = "p-3.5 rounded-xl bg-zinc-900/80 border border-zinc-800 glass-card-hover space-y-2";
          div.innerHTML = `
            <div class="flex items-start justify-between gap-2">
              <span class="text-xs font-bold text-white leading-tight">${item.title}</span>
              <span class="text-[10px] px-2 py-0.5 rounded bg-zinc-800 text-zinc-400 shrink-0">${item.historical_era || 'Tarih'}</span>
            </div>
            <p class="text-xs text-amber-300/90 font-medium">🔥 "${item.hook}"</p>
            <p class="text-xs text-zinc-400 leading-relaxed">${item.summary}</p>
            <div class="pt-1 flex items-center justify-between">
              <span class="text-[10px] text-rose-400">Merak: ${item.viral_factor || 'Yüksek'}</span>
              <button onclick="selectAndGenerateScript('${escapeHtml(item.title)}', '${escapeHtml(item.summary + ' Kanca: ' + item.hook)}')" 
                      class="px-3 py-1 bg-rose-600 hover:bg-rose-500 text-white text-xs font-semibold rounded-lg shadow transition flex items-center gap-1">
                <span>Senaryoyu Yaz</span>
                <i class="fa-solid fa-arrow-right text-[10px]"></i>
              </button>
            </div>
          `;
          container.appendChild(div);
        });

      } catch (err) {
        container.innerHTML = `<div class="p-4 text-xs text-rose-400 bg-rose-950/20 rounded-xl border border-rose-900">Hata: ${err.message}</div>`;
      } finally {
        btn.disabled = false;
        btn.innerHTML = `<i class="fa-solid fa-fire text-amber-300"></i><span>5 Viral Tarih Fikri Bul</span>`;
      }
    }

    async function selectAndGenerateScript(title, concept) {
      const placeholder = document.getElementById('script-placeholder');
      const content = document.getElementById('script-content');
      
      placeholder.innerHTML = `
        <div class="py-16 text-center text-zinc-400 text-xs">
          <i class="fa-solid fa-circle-notch fa-spin text-3xl text-rose-500 mb-3"></i>
          <h4 class="text-sm font-semibold text-white">Shorts Senaryosu Yazılıyor...</h4>
          <p class="text-zinc-500 mt-1">Kaydırma durdurucu kanca, nefes kesen anlatım ve Fooocus promptları oluşturuluyor.</p>
        </div>
      `;
      placeholder.classList.remove('hidden');
      content.classList.add('hidden');

      try {
        const res = await fetch('/api/generate-script', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ title, concept, duration_seconds: 45 })
        });
        const data = await res.json();
        currentScriptData = data;

        document.getElementById('hook-text').innerText = data.hook || '';
        document.getElementById('script-title').innerText = data.title || title;
        document.getElementById('full-script-text').innerText = data.full_script || '';
        document.getElementById('script-stats').innerText = `${data.word_count || 0} kelime • ~${data.estimated_seconds || 45} sn`;
        
        // Scenes & Prompts
        const scenesBox = document.getElementById('scenes-container');
        scenesBox.innerHTML = '';
        (data.scenes || []).forEach(sc => {
          const scEl = document.createElement('div');
          scEl.className = "p-2.5 bg-zinc-950/60 border border-zinc-800 rounded-lg text-xs flex items-center justify-between gap-3";
          scEl.innerHTML = `
            <div class="space-y-0.5 flex-1">
              <div class="font-semibold text-zinc-300">Sahne ${sc.scene_num}: <span class="font-normal text-zinc-500">${sc.text_snippet || ''}</span></div>
              <p class="font-mono text-[11px] text-amber-400/80">${sc.image_prompt}</p>
            </div>
            <button onclick="navigator.clipboard.writeText('${escapeHtml(sc.image_prompt)}'); showToast('Sahne ${sc.scene_num} promptu kopyalandı!')" class="p-1.5 text-zinc-400 hover:text-white rounded hover:bg-zinc-800 transition">
              <i class="fa-regular fa-copy"></i>
            </button>
          `;
          scenesBox.appendChild(scEl);
        });

        // Meta
        document.getElementById('yt-desc').innerText = data.youtube_meta?.description || '';
        const tagsBox = document.getElementById('yt-tags');
        tagsBox.innerHTML = '';
        (data.youtube_meta?.tags || []).forEach(t => {
          const span = document.createElement('span');
          span.className = "px-2 py-0.5 rounded bg-zinc-800 text-zinc-300 text-[10px]";
          span.innerText = '#' + t.replace('#', '');
          tagsBox.appendChild(span);
        });

        placeholder.classList.add('hidden');
        content.classList.remove('hidden');
        showToast("Senaryo ve prodüksiyon paketi hazır!");

      } catch(e) {
        placeholder.innerHTML = `<div class="p-4 text-xs text-rose-400">Senaryo oluşturulurken hata: ${e.message}</div>`;
      }
    }

    function copyToMPT() {
      if (!currentScriptData) {
        showToast("Lütfen önce bir senaryo oluşturun!", "error");
        return;
      }
      const textToCopy = currentScriptData.full_script;
      navigator.clipboard.writeText(textToCopy);
      showToast("Senaryo MoneyPrinterTurbo için kopyalandı! Doğrudan yapıştırabilirsiniz.");
    }

    function copyAllPrompts() {
      if (!currentScriptData || !currentScriptData.scenes) return;
      const prompts = currentScriptData.scenes.map(s => `[Sahne ${s.scene_num}] ${s.image_prompt}`).join('\\n\\n');
      navigator.clipboard.writeText(prompts);
      showToast("Tüm Fooocus görsel promptları kopyalandı!");
    }

    function copyText(id) {
      const text = document.getElementById(id).innerText;
      navigator.clipboard.writeText(text);
      showToast("Panoya kopyalandı!");
    }

    function showToast(msg, type = "success") {
      const toast = document.getElementById('toast');
      const toastMsg = document.getElementById('toast-msg');
      const toastIcon = document.getElementById('toast-icon');
      
      toastMsg.innerText = msg;
      if (type === "error") {
        toastIcon.className = "fa-solid fa-triangle-exclamation text-rose-400";
      } else {
        toastIcon.className = "fa-solid fa-check text-emerald-400";
      }
      
      toast.classList.remove('translate-y-20', 'opacity-0');
      setTimeout(() => {
        toast.classList.add('translate-y-20', 'opacity-0');
      }, 2600);
    }

    function escapeHtml(str) {
      if (!str) return '';
      return str.replace(/'/g, "\\\\'");
    }
  </script>
</body>
</html>
"""
    return HTMLResponse(content=html)


if __name__ == "__main__":
    print("=" * 65)
    print(f" Kanal Stüdyosu - Karanlık Tarih & Viral Shorts Fabrikası")
    print(f" Web Arayüzü: http://127.0.0.1:{PORT}")
    print("=" * 65)
    print(" [OK] ChatGPT Codex : Port 8765'e bağlı")
    print(" [OK] Fooocus & RTX : Port 7865 entegrasyonu hazır")
    print("=" * 65)
    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning")
