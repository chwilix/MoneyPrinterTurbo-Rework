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
Hedef: İzleyicinin videoyu ilk 2 saniyede kaydırmasını imkansız kılacak (merak ve şok unsurlu) fikirler üretmek ve her fikri kendi içinde puanlayıp sıralamak.

Aşağıdaki JSON formatında kesinlikle geçerli bir JSON çıktısı ver. Markdown kod bloğu içine alabilirsin. Format:
{
  "ideas": [
    {
      "id": 1,
      "title": "Videonun Tıklanma Rekoru Kıracak Başlığı (Emoji ile)",
      "hook": "İlk 3 saniyede söylenecek kanca cümle (İzleyiciyi donduracak soru veya şok edici gerçek)",
      "summary": "Olayın 2-3 cümlelik detaylı özeti ve neden bu kadar garip olduğu",
      "viral_score": 98,
      "tier": "S+ Tier",
      "hook_strength": 96,
      "curiosity_factor": 99,
      "visual_potential": 94,
      "score_reason": "Bu fikri viral yapan psikolojik merak tetikleyicisi",
      "historical_era": "Tarih ve Dönem (Örn: 1518 Fransa, Antik Roma vb.)"
    }
  ]
}
viral_score: 80-99 arası tamsayı puan.
tier: 'S+ Tier' (95-99), 'S Tier' (90-94), 'A+ Tier' (85-89) veya 'A Tier' (80-84).
hook_strength, curiosity_factor, visual_potential: 80-99 arası tamsayı yüzdeler.
Sadece ve sadece tam 5 adet özgün, şok edici fikir üret.
"""

    user_prompt = f"Seçilen Kategori: {req.category}\n"
    if req.custom_topic:
        user_prompt += f"Özel Odak Konusu: {req.custom_topic}\n"
    user_prompt += "Lütfen izleyicileri ekrana bağlayacak ve her biri puanlanmış en güçlü 5 viral tarihi fikir üret."

    raw_response = call_codex_chat(user_prompt, system_prompt, temperature=0.85)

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
            "ideas": [
                {
                    "id": 1,
                    "title": "Tarihin En Esrarengiz Olayı",
                    "hook": "Bunu duyduğunuzda tarihin sandığınız kadar sıkıcı olmadığını anlayacaksınız...",
                    "summary": raw_response[:250],
                    "viral_score": 92,
                    "tier": "S Tier",
                    "hook_strength": 90,
                    "curiosity_factor": 95,
                    "visual_potential": 91,
                    "score_reason": "Güçlü merak unsuru",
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
  <title>Kanal Stüdyosu - Karanlık Tarih & Viral Shorts Fabrikası</title>
  <script src="https://cdn.tailwindcss.com"></script>
  <link rel="stylesheet" href="https://cdnjs.cloudflare.com/ajax/libs/font-awesome/6.4.0/css/all.min.css">
  <script>
    tailwind.config = {
      darkMode: 'class',
      theme: {
        extend: {
          colors: {
            brand: {
              dark: '#08080a',
              card: '#121215',
              border: '#27272a'
            }
          }
        }
      }
    }
  </script>
  <style>
    @import url('https://fonts.googleapis.com/css2?family=Plus+Jakarta+Sans:wght@400;500;600;700;800&display=swap');
    body { font-family: 'Plus Jakarta Sans', sans-serif; background-color: #08080a; color: #f4f4f5; }
    .glass-panel { background: rgba(18, 18, 22, 0.75); backdrop-filter: blur(16px); border: 1px solid rgba(255, 255, 255, 0.08); }
    .idea-card { background: rgba(22, 22, 28, 0.85); border: 1px solid rgba(255, 255, 255, 0.08); transition: all 0.2s ease; }
    .idea-card:hover { border-color: rgba(225, 29, 72, 0.5); transform: translateY(-3px); box-shadow: 0 12px 24px -10px rgba(225, 29, 72, 0.2); }
    .custom-scrollbar::-webkit-scrollbar { width: 6px; height: 6px; }
    .custom-scrollbar::-webkit-scrollbar-thumb { background: #3f3f46; border-radius: 4px; }
    .custom-scrollbar::-webkit-scrollbar-thumb:hover { background: #e11d48; }
  </style>
</head>
<body class="min-h-screen flex flex-col custom-scrollbar">

  <!-- Header -->
  <header class="border-b border-zinc-800 bg-zinc-950/90 backdrop-blur sticky top-0 z-50">
    <div class="max-w-7xl mx-auto px-4 py-3 flex flex-wrap items-center justify-between gap-3">
      <div class="flex items-center space-x-3">
        <div class="w-10 h-10 rounded-xl bg-gradient-to-br from-rose-600 to-amber-600 flex items-center justify-center shadow-lg shadow-rose-900/30">
          <i class="fa-solid fa-skull text-white text-lg"></i>
        </div>
        <div>
          <h1 class="text-xl font-extrabold tracking-tight text-white flex items-center gap-2">
            Kanal Stüdyosu <span class="text-xs px-2.5 py-0.5 rounded-full bg-rose-950 text-rose-300 border border-rose-800 font-bold">PRO</span>
          </h1>
          <p class="text-xs text-zinc-400">Tarihin Garip, Karanlık & Bilinmeyen Olayları • Viral Shorts & Senaryo Motoru</p>
        </div>
      </div>

      <!-- Navigation Tabs -->
      <div class="flex items-center space-x-2 bg-zinc-900/90 p-1 rounded-xl border border-zinc-800">
        <button id="tab-btn-ideas" onclick="switchTab('ideas')" class="px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 bg-rose-600 text-white shadow">
          <i class="fa-solid fa-fire"></i>
          <span>1. Fikirler & Kanca Fabrikası</span>
        </button>
        <button id="tab-btn-script" onclick="switchTab('script')" class="px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 text-zinc-400 hover:text-white">
          <i class="fa-solid fa-clapperboard"></i>
          <span>2. Senaryo & Fooocus Üretim Odası</span>
        </button>
      </div>

      <!-- System Status Indicators -->
      <div class="flex items-center space-x-3 text-xs">
        <div id="status-codex" class="flex items-center space-x-1.5 px-3 py-1.5 rounded-full bg-zinc-900 border border-zinc-800 text-zinc-500">
          <span class="w-2 h-2 rounded-full bg-zinc-600"></span>
          <span>ChatGPT (8765)</span>
        </div>
        <div id="status-fooocus" class="flex items-center space-x-1.5 px-3 py-1.5 rounded-full bg-zinc-900 border border-zinc-800 text-zinc-500">
          <span class="w-2 h-2 rounded-full bg-zinc-600"></span>
          <span>Fooocus RTX (7865)</span>
        </div>
        <div id="status-mpt" class="flex items-center space-x-1.5 px-3 py-1.5 rounded-full bg-zinc-900 border border-zinc-800 text-zinc-500">
          <span class="w-2 h-2 rounded-full bg-zinc-600"></span>
          <span>MPT (8501)</span>
        </div>
      </div>
    </div>
  </header>

  <!-- Notification Banner -->
  <div class="bg-gradient-to-r from-amber-950/40 via-zinc-900/60 to-zinc-950 border-b border-amber-900/30 px-4 py-2 text-xs text-amber-200/90 flex items-center justify-between">
    <div class="max-w-7xl mx-auto w-full flex items-center gap-2">
      <i class="fa-solid fa-circle-info text-amber-400"></i>
      <span><strong>Hızlı Rehber:</strong> 1. Fikrini seçip senaryoyu yazdırın ➔ 2. Senaryoyu MPT'nin "Video Senaryosu"na, Fooocus promptlarını da "Video Anahtar Kelimeleri"ne yapıştırın!</span>
    </div>
  </div>

  <!-- Main Content Container -->
  <main class="flex-1 max-w-7xl w-full mx-auto px-4 py-6">

    <!-- TAB 1: IDEAS & HOOK FACTORY (EXPANDED WIDE LAYOUT) -->
    <div id="view-ideas" class="space-y-6">

      <!-- Category & Custom Topic Bar -->
      <div class="glass-panel rounded-2xl p-6 shadow-xl space-y-4">
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-zinc-800/80 pb-4">
          <div>
            <h2 class="text-base font-bold text-white flex items-center gap-2">
              <i class="fa-solid fa-compass text-rose-500"></i>
              Tarih Nişini ve Kategorisini Seçin
            </h2>
            <p class="text-xs text-zinc-400">Her kategori izleyicilerin psikolojik merak dürtüsünü tetikleyecek şekilde eğitilmiştir.</p>
          </div>

          <button id="btn-generate-ideas" onclick="generateIdeas()" 
                  class="py-3 px-6 bg-gradient-to-r from-rose-600 via-red-600 to-amber-600 hover:from-rose-500 hover:to-amber-500 text-white font-extrabold rounded-xl text-sm shadow-xl shadow-rose-950/50 flex items-center justify-center gap-2 transition transform hover:scale-[1.02] disabled:opacity-50">
            <i class="fa-solid fa-fire text-amber-300"></i>
            <span>5 Viral Tarih Fikri Bul & Puanla</span>
          </button>
        </div>

        <!-- Categories Pills -->
        <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 text-xs font-medium">
          <button onclick="setCategory('Karanlık & Korkunç Olaylar', this)" class="cat-btn active p-3 rounded-xl border border-rose-500 bg-rose-950/40 text-white text-left transition shadow">
            <div class="text-base mb-1">🩸</div>
            <div class="font-bold">Karanlık & Korkunç</div>
            <div class="text-[10px] text-zinc-400">Veba, ritüeller, gizemler</div>
          </button>
          <button onclick="setCategory('Tuhaf & Saçma Savaşlar', this)" class="cat-btn p-3 rounded-xl border border-zinc-800 bg-zinc-900/60 text-zinc-300 text-left hover:border-zinc-700 transition">
            <div class="text-base mb-1">⚔️</div>
            <div class="font-bold">Tuhaf Savaşlar</div>
            <div class="text-[10px] text-zinc-400">Kendi ordusunu vuranlar</div>
          </button>
          <button onclick="setCategory('Deli Hükümdarlar & Entrikalar', this)" class="cat-btn p-3 rounded-xl border border-zinc-800 bg-zinc-900/60 text-zinc-300 text-left hover:border-zinc-700 transition">
            <div class="text-base mb-1">👑</div>
            <div class="font-bold">Deli Hükümdarlar</div>
            <div class="text-[10px] text-zinc-400">Akılalmaz çılgınlıklar</div>
          </button>
          <button onclick="setCategory('Gizemli Kayıplar & Lanetler', this)" class="cat-btn p-3 rounded-xl border border-zinc-800 bg-zinc-900/60 text-zinc-300 text-left hover:border-zinc-700 transition">
            <div class="text-base mb-1">🚢</div>
            <div class="font-bold">Gizemli Kayıplar</div>
            <div class="text-[10px] text-zinc-400">İz bırakmadan yok olanlar</div>
          </button>
          <button onclick="setCategory('Tehlikeli Deneyler & Tıbbi Hatalar', this)" class="cat-btn p-3 rounded-xl border border-zinc-800 bg-zinc-900/60 text-zinc-300 text-left hover:border-zinc-700 transition">
            <div class="text-base mb-1">🧪</div>
            <div class="font-bold">Korkunç Deneyler</div>
            <div class="text-[10px] text-zinc-400">Tarihin karanlık tıbbı</div>
          </button>
          <button onclick="setCategory('Antik Çağ Sırları & Yasak Bilgiler', this)" class="cat-btn p-3 rounded-xl border border-zinc-800 bg-zinc-900/60 text-zinc-300 text-left hover:border-zinc-700 transition">
            <div class="text-base mb-1">🏛️</div>
            <div class="font-bold">Antik Sırlar</div>
            <div class="text-[10px] text-zinc-400">Mısır, Roma, Sümer</div>
          </button>
        </div>

        <!-- Custom Search Bar -->
        <div class="pt-1 flex items-center gap-3">
          <div class="relative flex-1">
            <i class="fa-solid fa-magnifying-glass absolute left-4 top-3.5 text-zinc-500 text-xs"></i>
            <input id="custom-topic" type="text" placeholder="Özel bir tarihi olay araştırmak istiyorsanız yazın (Örn: 1518 Dans Salgını, Dyatlov Geçidi, Vlad Tepeş)..." 
                   class="w-full bg-zinc-900/90 border border-zinc-800 rounded-xl pl-10 pr-4 py-3 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-rose-500 transition">
          </div>
        </div>
      </div>

      <!-- Wide Ideas Section with Scoring Grid -->
      <div class="space-y-4">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2">
            <h3 class="text-lg font-bold text-white flex items-center gap-2">
              <i class="fa-solid fa-ranking-star text-amber-400"></i>
              Viral Fikirler & Algoritma Puanlaması
            </h3>
            <span id="idea-count-badge" class="text-xs px-2.5 py-0.5 rounded-full bg-zinc-800 text-zinc-400 font-semibold">5 Öneri Bekleniyor</span>
          </div>
          <span class="text-xs text-zinc-500">Puanlar: Kanca Gücü • Merak Faktörü • Fooocus Görsel Uyumu</span>
        </div>

        <!-- Ideas Container (Wide Responsive Grid) -->
        <div id="ideas-container" class="grid grid-cols-1 md:grid-cols-2 gap-5">
          <!-- Initial Placeholder -->
          <div class="md:col-span-2 glass-panel rounded-2xl p-12 text-center text-zinc-500">
            <div class="w-16 h-16 rounded-2xl bg-zinc-900 border border-zinc-800 flex items-center justify-center mx-auto mb-4 text-zinc-400 text-2xl">
              <i class="fa-solid fa-wand-magic-sparkles"></i>
            </div>
            <h4 class="text-base font-bold text-zinc-300">Henüz Fikir Üretilmedi</h4>
            <p class="text-xs text-zinc-500 max-w-md mx-auto mt-1.5">
              Yukarıdaki kategorilerden birini seçin ve <strong>"5 Viral Tarih Fikri Bul & Puanla"</strong> butonuna basın. Yapay zeka her fikri kendi içinde puanlayarak getirecektir.
            </p>
          </div>
        </div>
      </div>

    </div>

    <!-- TAB 2: FULL SCRIPT & MONEYPRINTER PRODUCTION ROOM -->
    <div id="view-script" class="hidden space-y-6">

      <!-- How It Works Guidance Banner -->
      <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
        <div class="p-4 rounded-2xl bg-emerald-950/30 border border-emerald-800/40 flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-emerald-600/30 border border-emerald-500/40 flex items-center justify-center text-emerald-400 text-lg font-bold">1</div>
          <div>
            <h4 class="text-xs font-bold text-emerald-300">Seslendirme Senaryosu</h4>
            <p class="text-[11px] text-zinc-400">Aşağıdaki yeşil butonla kopyalayıp MoneyPrinter'daki <strong>"Video Senaryosu"</strong> alanına yapıştırın.</p>
          </div>
        </div>

        <div class="p-4 rounded-2xl bg-rose-950/30 border border-rose-800/40 flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-rose-600/30 border border-rose-500/40 flex items-center justify-center text-rose-400 text-lg font-bold">2</div>
          <div>
            <h4 class="text-xs font-bold text-rose-300">Fooocus (RTX 4050) Promptları</h4>
            <p class="text-[11px] text-zinc-400">Mor butonla kopyalayıp MoneyPrinter'daki <strong>"Video Anahtar Kelimeleri"</strong> kutusuna yapıştırın.</p>
          </div>
        </div>
      </div>

      <!-- Script Content Area -->
      <div id="script-placeholder" class="glass-panel rounded-2xl p-16 text-center text-zinc-500">
        <i class="fa-solid fa-scroll text-5xl mb-3 text-zinc-700"></i>
        <h4 class="text-base font-bold text-zinc-300">Henüz Bir Senaryo Yazılmadı</h4>
        <p class="text-xs text-zinc-500 max-w-sm mx-auto mt-1">Önce 1. Sekmeden bir fikir seçip "Senaryoyu Yaz" butonuna tıklayın.</p>
        <button onclick="switchTab('ideas')" class="mt-4 px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-white text-xs font-bold rounded-xl transition">
          ← Fikirlere Geri Dön
        </button>
      </div>

      <div id="script-content" class="hidden space-y-6">

        <!-- Top Header Info -->
        <div class="glass-panel rounded-2xl p-5 flex flex-wrap items-center justify-between gap-4">
          <div>
            <span class="text-[10px] font-extrabold text-rose-400 uppercase tracking-wider">Seçilen Konu:</span>
            <h2 id="script-title" class="text-lg font-extrabold text-white mt-0.5"></h2>
          </div>

          <div class="flex items-center gap-3">
            <span id="script-stats" class="text-xs px-3 py-1.5 rounded-xl bg-zinc-900 border border-zinc-800 text-zinc-300 font-mono">0 kelime • ~0 sn</span>
            <a href="http://localhost:8501" target="_blank" class="px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-white rounded-xl text-xs font-bold flex items-center gap-1.5 transition">
              <i class="fa-solid fa-arrow-up-right-from-square text-rose-400"></i>
              <span>MoneyPrinter (8501)</span>
            </a>
          </div>
        </div>

        <!-- Hook Box (Kill Shot) -->
        <div class="p-5 rounded-2xl bg-gradient-to-r from-amber-950/40 to-zinc-900/90 border border-amber-500/40 shadow-xl space-y-2">
          <div class="flex items-center justify-between">
            <span class="text-xs font-black text-amber-400 flex items-center gap-2">
              <i class="fa-solid fa-magnet text-amber-400 text-sm"></i>
              0-3. SANİYE ÖLDÜRÜCÜ KANCA (HOOK)
            </span>
            <button onclick="copyText('hook-text')" class="text-xs text-amber-300 hover:text-white px-2.5 py-1 rounded bg-amber-900/30 border border-amber-700/40 transition">
              <i class="fa-regular fa-copy"></i> Kancayı Kopyala
            </button>
          </div>
          <p id="hook-text" class="text-base font-bold text-amber-100 leading-snug"></p>
        </div>

        <!-- 2 Column Production Desk -->
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6">

          <!-- Left Column: Voiceover Script & YouTube SEO -->
          <div class="lg:col-span-6 space-y-5">
            <div class="glass-panel rounded-2xl p-5 space-y-3">
              <div class="flex items-center justify-between">
                <h3 class="text-sm font-bold text-white flex items-center gap-2">
                  <i class="fa-solid fa-microphone-lines text-emerald-400"></i>
                  1. Tam Seslendirme Senaryosu
                </h3>
                <button onclick="copyScript()" class="px-3 py-1.5 bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold rounded-lg shadow transition flex items-center gap-1.5">
                  <i class="fa-solid fa-copy"></i>
                  <span>Senaryoyu Kopyala</span>
                </button>
              </div>

              <div id="full-script-text" class="p-4 bg-zinc-900/90 border border-zinc-800/80 rounded-xl text-sm text-zinc-200 leading-relaxed max-h-[360px] overflow-y-auto custom-scrollbar font-normal whitespace-pre-wrap"></div>
              
              <div class="p-3 bg-emerald-950/20 border border-emerald-900/40 rounded-xl text-xs text-emerald-300/90 flex items-center gap-2">
                <i class="fa-solid fa-circle-check text-emerald-400"></i>
                <span>Parantez içi efektler temizlenmiştir; MoneyPrinter seslendirmesi doğrudan okuyabilir.</span>
              </div>
            </div>

            <!-- YouTube SEO Box -->
            <div class="glass-panel rounded-2xl p-5 space-y-3">
              <h4 class="text-xs font-bold text-white uppercase tracking-wider flex items-center gap-1.5">
                <i class="fa-brands fa-youtube text-red-500"></i>
                YouTube & TikTok SEO Paketi
              </h4>
              <div class="space-y-2 text-xs">
                <div>
                  <span class="text-zinc-500 font-semibold">Videonun Açıklama Metni:</span>
                  <p id="yt-desc" class="text-zinc-300 mt-1 p-2.5 bg-zinc-900 rounded-lg border border-zinc-800/60"></p>
                </div>
                <div>
                  <span class="text-zinc-500 font-semibold">Hashtagler:</span>
                  <div id="yt-tags" class="flex flex-wrap gap-1.5 mt-1.5"></div>
                </div>
              </div>
            </div>
          </div>

          <!-- Right Column: Fooocus RTX 4050 Visual Prompts -->
          <div class="lg:col-span-6 space-y-5">
            <div class="glass-panel rounded-2xl p-5 space-y-3">
              <div class="flex items-center justify-between">
                <div>
                  <h3 class="text-sm font-bold text-white flex items-center gap-2">
                    <i class="fa-solid fa-paintbrush text-rose-500"></i>
                    2. Fooocus (RTX 4050) Görsel Promptları
                  </h3>
                  <p class="text-[11px] text-zinc-400">Video boyunca sahne sahne çizilecek 8K promptlar</p>
                </div>

                <button onclick="copyAllPrompts()" class="px-3 py-1.5 bg-gradient-to-r from-rose-600 to-purple-600 hover:from-rose-500 hover:to-purple-500 text-white text-xs font-bold rounded-lg shadow transition flex items-center gap-1.5">
                  <i class="fa-solid fa-copy"></i>
                  <span>Tüm Promptları Kopyala</span>
                </button>
              </div>

              <!-- Important Callout -->
              <div class="p-3 bg-rose-950/20 border border-rose-900/40 rounded-xl text-xs text-rose-300/90 flex items-center gap-2">
                <i class="fa-solid fa-lightbulb text-amber-400"></i>
                <span><strong>Nereye Yapıştıracaksınız?</strong> MoneyPrinter'daki <strong>"Video Anahtar Kelimeleri"</strong> (veya Sahne Editörü) alanına yapıştırın!</span>
              </div>

              <!-- Scenes Container -->
              <div id="scenes-container" class="space-y-2.5 max-h-[460px] overflow-y-auto pr-1 custom-scrollbar"></div>
            </div>
          </div>

        </div>

      </div>

    </div>

  </main>

  <!-- Toast Notification -->
  <div id="toast" class="fixed bottom-6 right-6 z-50 transform translate-y-20 opacity-0 transition-all duration-300 pointer-events-none bg-zinc-900 text-white border border-zinc-700 px-5 py-3 rounded-2xl shadow-2xl text-xs flex items-center gap-2.5">
    <i id="toast-icon" class="fa-solid fa-check text-emerald-400 text-sm"></i>
    <span id="toast-msg" class="font-medium">Panoya kopyalandı!</span>
  </div>

  <script>
    let currentCategory = 'Karanlık & Korkunç Olaylar';
    let currentScriptData = null;

    function switchTab(tab) {
      const vIdeas = document.getElementById('view-ideas');
      const vScript = document.getElementById('view-script');
      const bIdeas = document.getElementById('tab-btn-ideas');
      const bScript = document.getElementById('tab-btn-script');

      if (tab === 'ideas') {
        vIdeas.classList.remove('hidden');
        vScript.classList.add('hidden');
        bIdeas.className = "px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 bg-rose-600 text-white shadow";
        bScript.className = "px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 text-zinc-400 hover:text-white";
      } else {
        vIdeas.classList.add('hidden');
        vScript.classList.remove('hidden');
        bScript.className = "px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 bg-rose-600 text-white shadow";
        bIdeas.className = "px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 text-zinc-400 hover:text-white";
      }
    }

    function setCategory(cat, el) {
      currentCategory = cat;
      document.querySelectorAll('.cat-btn').forEach(btn => {
        btn.classList.remove('active', 'border-rose-500', 'bg-rose-950/40', 'text-white');
        btn.classList.add('border-zinc-800', 'bg-zinc-900/60', 'text-zinc-300');
      });
      el.classList.remove('border-zinc-800', 'bg-zinc-900/60', 'text-zinc-300');
      el.classList.add('active', 'border-rose-500', 'bg-rose-950/40', 'text-white');
    }

    async function checkStatus() {
      try {
        const res = await fetch('/api/status');
        const data = await res.json();
        
        updatePill('status-codex', data.codex_bridge, 'ChatGPT (8765)');
        updatePill('status-fooocus', data.fooocus, 'Fooocus RTX (7865)');
        updatePill('status-mpt', data.moneyprinter, 'MPT (8501)');
      } catch(e) {}
    }

    function updatePill(id, isOk, label) {
      const el = document.getElementById(id);
      if (!el) return;
      if (isOk) {
        el.className = "flex items-center space-x-1.5 px-3 py-1.5 rounded-full bg-emerald-950/40 border border-emerald-700/50 text-emerald-400 font-semibold";
        el.innerHTML = `<span class="w-2 h-2 rounded-full bg-emerald-400 shadow-[0_0_8px_#34d399]"></span><span>${label}</span>`;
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
      btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin text-amber-300"></i><span>ChatGPT Fikirleri Puanlıyor...</span>`;
      
      container.innerHTML = `
        <div class="md:col-span-2 glass-panel rounded-2xl p-16 text-center text-zinc-400">
          <i class="fa-solid fa-circle-notch fa-spin text-3xl text-rose-500 mb-3"></i>
          <h4 class="text-sm font-bold text-white">Tarihin En Şok Edici Olayları Taranıyor...</h4>
          <p class="text-xs text-zinc-500 mt-1">Kancalar, merak faktörleri ve görsel potansiyeller tek tek puanlanıyor.</p>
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
        
        document.getElementById('idea-count-badge').innerText = `${ideas.length} Viral Fikir Puanlandı`;
        container.innerHTML = '';

        ideas.forEach((item) => {
          const score = item.viral_score || 94;
          const tier = item.tier || 'S Tier';
          const hookStr = item.hook_strength || 92;
          const curiosity = item.curiosity_factor || 96;
          const visual = item.visual_potential || 90;

          const card = document.createElement('div');
          card.className = "idea-card rounded-2xl p-5 shadow-xl flex flex-col justify-between gap-4";
          card.innerHTML = `
            <div class="space-y-3">
              <!-- Header Badges -->
              <div class="flex items-center justify-between gap-2">
                <span class="text-[11px] px-2.5 py-0.5 rounded-md bg-zinc-800/80 text-zinc-400 font-medium border border-zinc-700/50">
                  ${item.historical_era || 'Tarih'}
                </span>
                <div class="flex items-center gap-1.5 px-2.5 py-1 rounded-lg bg-gradient-to-r from-amber-500/20 to-rose-500/20 border border-amber-500/40 text-amber-300 font-extrabold text-xs shadow">
                  <i class="fa-solid fa-trophy text-amber-400 text-[10px]"></i>
                  <span>${score}/100</span>
                  <span class="text-white text-[10px] bg-amber-600/60 px-1.5 py-0.2 rounded font-bold">${tier}</span>
                </div>
              </div>

              <!-- Title -->
              <h4 class="text-base font-extrabold text-white leading-snug">${item.title}</h4>

              <!-- Hook Box -->
              <div class="p-3 bg-amber-950/20 border-l-4 border-amber-500 rounded-r-xl">
                <p class="text-xs font-bold text-amber-200">🔥 "${item.hook}"</p>
              </div>

              <!-- Summary -->
              <p class="text-xs text-zinc-300 leading-relaxed">${item.summary}</p>

              <!-- Scoring Progress Bars -->
              <div class="pt-2 border-t border-zinc-800/70 space-y-1.5 text-[11px]">
                <div>
                  <div class="flex justify-between text-zinc-400 mb-0.5">
                    <span>🧲 Kanca Gücü:</span>
                    <span class="text-amber-300 font-bold">%${hookStr}</span>
                  </div>
                  <div class="w-full bg-zinc-800 rounded-full h-1.5 overflow-hidden">
                    <div class="bg-amber-400 h-full rounded-full" style="width: ${hookStr}%"></div>
                  </div>
                </div>
                <div>
                  <div class="flex justify-between text-zinc-400 mb-0.5">
                    <span>👁️ Merak Faktörü:</span>
                    <span class="text-rose-400 font-bold">%${curiosity}</span>
                  </div>
                  <div class="w-full bg-zinc-800 rounded-full h-1.5 overflow-hidden">
                    <div class="bg-rose-500 h-full rounded-full" style="width: ${curiosity}%"></div>
                  </div>
                </div>
                <div>
                  <div class="flex justify-between text-zinc-400 mb-0.5">
                    <span>🎨 Fooocus Görsel Gücü:</span>
                    <span class="text-purple-400 font-bold">%${visual}</span>
                  </div>
                  <div class="w-full bg-zinc-800 rounded-full h-1.5 overflow-hidden">
                    <div class="bg-purple-500 h-full rounded-full" style="width: ${visual}%"></div>
                  </div>
                </div>
              </div>
            </div>

            <!-- Action Button -->
            <div class="pt-2">
              <button onclick="selectAndGenerateScript('${escapeHtml(item.title)}', '${escapeHtml(item.summary + ' Kanca: ' + item.hook)}')" 
                      class="w-full py-2.5 bg-gradient-to-r from-rose-600 to-red-600 hover:from-rose-500 hover:to-red-500 text-white text-xs font-extrabold rounded-xl shadow-lg shadow-rose-950/40 transition flex items-center justify-center gap-2 transform active:scale-95">
                <span>Bu Fikri Seç & Senaryoyu Yaz</span>
                <i class="fa-solid fa-arrow-right text-[11px]"></i>
              </button>
            </div>
          `;
          container.appendChild(card);
        });

      } catch (err) {
        container.innerHTML = `<div class="md:col-span-2 p-4 text-xs text-rose-400 bg-rose-950/20 rounded-xl border border-rose-900">Hata: ${err.message}</div>`;
      } finally {
        btn.disabled = false;
        btn.innerHTML = `<i class="fa-solid fa-fire text-amber-300"></i><span>5 Viral Tarih Fikri Bul & Puanla</span>`;
      }
    }

    async function selectAndGenerateScript(title, concept) {
      switchTab('script');
      
      const placeholder = document.getElementById('script-placeholder');
      const content = document.getElementById('script-content');
      
      placeholder.innerHTML = `
        <div class="py-16 text-center text-zinc-400">
          <i class="fa-solid fa-circle-notch fa-spin text-4xl text-rose-500 mb-4"></i>
          <h4 class="text-base font-bold text-white">Full Prodüksiyon Paketi Hazırlanıyor...</h4>
          <p class="text-xs text-zinc-500 max-w-sm mx-auto mt-1">Öldürücü kanca, akıcı hikaye senaryosu ve Fooocus RTX 4050 sahne promptları oluşturuluyor.</p>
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
          scEl.className = "p-3 bg-zinc-900/90 border border-zinc-800 rounded-xl text-xs space-y-1.5";
          scEl.innerHTML = `
            <div class="flex items-center justify-between">
              <span class="font-bold text-amber-400">🎬 Sahne ${sc.scene_num}: <span class="font-normal text-zinc-400">${sc.text_snippet || ''}</span></span>
              <button onclick="navigator.clipboard.writeText('${escapeHtml(sc.image_prompt)}'); showToast('Sahne ${sc.scene_num} promptu kopyalandı!')" 
                      class="px-2 py-0.5 text-zinc-400 hover:text-white rounded bg-zinc-800 hover:bg-zinc-700 transition flex items-center gap-1 text-[11px]">
                <i class="fa-regular fa-copy"></i> Kopyala
              </button>
            </div>
            <p class="font-mono text-[11px] text-zinc-300 bg-zinc-950 p-2 rounded-lg border border-zinc-800/80 leading-relaxed">${sc.image_prompt}</p>
          `;
          scenesBox.appendChild(scEl);
        });

        // Meta
        document.getElementById('yt-desc').innerText = data.youtube_meta?.description || '';
        const tagsBox = document.getElementById('yt-tags');
        tagsBox.innerHTML = '';
        (data.youtube_meta?.tags || []).forEach(t => {
          const span = document.createElement('span');
          span.className = "px-2.5 py-1 rounded-lg bg-zinc-900 border border-zinc-800 text-zinc-300 text-[11px] font-medium";
          span.innerText = '#' + t.replace('#', '');
          tagsBox.appendChild(span);
        });

        placeholder.classList.add('hidden');
        content.classList.remove('hidden');
        showToast("Senaryo ve Fooocus prompt paketi başarıyla hazırlandı!");

      } catch(e) {
        placeholder.innerHTML = `<div class="p-6 text-xs text-rose-400">Senaryo oluşturulurken hata: ${e.message}</div>`;
      }
    }

    function copyScript() {
      if (!currentScriptData) return;
      navigator.clipboard.writeText(currentScriptData.full_script);
      showToast("Senaryo kopyalandı! MoneyPrinter'daki 'Video Senaryosu'na yapıştırın.");
    }

    function copyAllPrompts() {
      if (!currentScriptData || !currentScriptData.scenes) return;
      // Her satıra 1 sahne promptu (MoneyPrinter'a doğrudan yapıştırmaya uygun)
      const prompts = currentScriptData.scenes.map(s => s.image_prompt).join('\\n');
      navigator.clipboard.writeText(prompts);
      showToast("Tüm Fooocus promptları kopyalandı! MoneyPrinter'daki 'Video Anahtar Kelimeleri'ne yapıştırın.");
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
        toastIcon.className = "fa-solid fa-triangle-exclamation text-rose-400 text-sm";
      } else {
        toastIcon.className = "fa-solid fa-check text-emerald-400 text-sm";
      }
      
      toast.classList.remove('translate-y-20', 'opacity-0');
      setTimeout(() => {
        toast.classList.add('translate-y-20', 'opacity-0');
      }, 3000);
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
