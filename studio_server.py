import json
import math
import os
import socket
import sys
import time
import urllib.request
import webbrowser
from typing import Optional

from fastapi import FastAPI, HTTPException, Response
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from pydantic import BaseModel
import uvicorn

app = FastAPI(title="Kanal Stüdyosu - Dark History & Viral Video Engine")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

PORT = 8505


class IdeaRequest(BaseModel):
    category: str
    niche: Optional[str] = "tarih"
    custom_topic: Optional[str] = None


class ScriptRequest(BaseModel):
    title: str
    concept: str
    niche: Optional[str] = "tarih"
    duration_seconds: int = 45
    clip_pace_seconds: int = 4
    custom_instructions: Optional[str] = None


class CarModeRequest(BaseModel):
    user_idea: str
    vehicle: Optional[str] = "Audi RS7 Sportback"
    material: Optional[str] = "Kesilmiş Ametist Kristalleri"


class CarItemsRequest(BaseModel):
    item_type: str  # "vehicles" or "materials"
    theme: Optional[str] = "viral"


class ModifyCarModeRequest(BaseModel):
    current_prompt: str
    instruction: str
    mode_title: Optional[str] = ""


class CarCaptionsRequest(BaseModel):
    vehicle: str
    material: str
    mode_title: Optional[str] = ""


class OpenMontageTopicRequest(BaseModel):
    category: str
    niche: Optional[str] = "zanaat"
    custom_topic: Optional[str] = None


def check_port(host: str, port: int, timeout: float = 1.0) -> bool:
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except Exception:
        return False


def check_codex_bridge(timeout: float = 1.0) -> bool:
    """Codex Bridge'in acik olup olmadigini hizli HTTP veya socket ile kontrol eder."""
    for test_url in ("http://127.0.0.1:8765/ping", "http://127.0.0.1:8765/"):
        try:
            req = urllib.request.Request(test_url, headers={"User-Agent": "Studio"})
            with urllib.request.urlopen(req, timeout=timeout) as resp:
                if resp.status == 200:
                    return True
        except Exception:
            pass
    return check_port("127.0.0.1", 8765, timeout=timeout)


def call_codex_chat(prompt: str, system_prompt: str, temperature: float = 0.7) -> str:
    """ChatGPT Plus'a Codex Bridge (Port 8765) uzerinden baglanir."""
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
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("success"):
                return data["text"]
            raise Exception(data.get("error", "Bilinmeyen hata"))
    except urllib.error.URLError as e:
        raise HTTPException(
            status_code=503,
            detail="Codex Bridge (Port 8765) açık değil veya yanıt vermiyor! Lütfen masaüstündeki 'Codex Bridge'i çalıştırın.",
        )
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"ChatGPT / Codex yanıt veremedi: {e}")


def extract_json_object(text: str) -> dict:
    """ChatGPT yanitindan markdown kod bloklari veya metin arasindaki JSON nesnesini guvenle ayiklar."""
    clean = text.strip()
    try:
        return json.loads(clean)
    except Exception:
        pass

    if "```" in clean:
        parts = clean.split("```")
        for part in parts:
            p = part.strip()
            if p.startswith("json"):
                p = p[4:].strip()
            if p.startswith("{") and p.endswith("}"):
                try:
                    return json.loads(p)
                except Exception:
                    pass

    first_brace = clean.find("{")
    last_brace = clean.rfind("}")
    if first_brace != -1 and last_brace != -1 and last_brace > first_brace:
        snippet = clean[first_brace : last_brace + 1]
        try:
            return json.loads(snippet)
        except Exception:
            pass

    raise ValueError(f"Geçerli JSON bulunamadı: {clean[:150]}")


@app.get("/api/status")
def get_system_status(response: Response):
    response.headers["Cache-Control"] = "no-cache, no-store, must-revalidate"
    response.headers["Pragma"] = "no-cache"
    response.headers["Expires"] = "0"
    codex_ok = check_codex_bridge(timeout=1.0)
    fooocus_ok = check_port("127.0.0.1", 7865, timeout=0.15)
    mpt_ok = check_port("127.0.0.1", 8501, timeout=0.5)
    return {
        "codex_bridge": codex_ok,
        "fooocus": fooocus_ok,
        "moneyprinter": mpt_ok,
    }


@app.post("/api/generate-ideas")
def generate_ideas(req: IdeaRequest):
    is_horror = (req.niche or "").lower() == "korku"

    if is_horror:
        system_prompt = """Sen YouTube Shorts, TikTok ve Instagram Reels algoritmalarını derinlemesine bilen, korku, gerilim ve paranormal içeriklerde uzmanlaşmış acımasız ve son derece OBJEKTİF bir viral video stratejistisin.
Uzmanlık alanın: 'Tüyler Ürpertici Korku Hikayeleri, Paranormal Olaylar, Gerçek Yaşanmış Dehşet, Lanetli Mekanlar ve Şehir Efsaneleri'.
Görevin: İzleyicileri ilk 3 saniyede donduracak, tüylerini diken diken edecek 5 farklı korku hikayesi fikri üretmek ve her fikri YouTube algoritması kriterlerine göre ACIMASIZCA ve GERÇEKÇİ şekilde puanlamak.

KESİNLİKLE DİKKAT ETMEN GEREKEN PUANLAMA KURALLARI (HER ŞEYE YÜKSEK PUAN VERME!):
1. Gerçek hayatta YouTube algoritmasında her video S Tier olamaz! Puan verirken cömert olma, dürüst ve eleştirel ol.
2. 5 fikirden:
   - En fazla 1 tanesi gerçekten olağanüstü ise 'S Tier' (90-95 puan) olabilir.
   - 1 veya 2 tanesi 'A Tier' (80-89 puan) - Çok güçlü ve tüyler ürpertici.
   - 2 tanesi 'B Tier' (70-79 puan) - İyi ama biraz klişe korku ögeleri içeriyor.
   - 1 tanesi 'C Tier' (60-69 puan) - Görselleştirmesi zor veya gerilimi yavaş yükselen fikir.
3. Kanca Gücü (hook_strength), Merak Faktörü (curiosity_factor) ve Fooocus Görsel Gücü (visual_potential) puanlarını bağımsız değerlendir (55-98 arası).
4. Tier dereceleri:
   - 'S Tier' (90-99): Viral dehşet patlaması, gece uykusunu kaçıracak düzeyde.
   - 'A Tier' (80-89): Yüksek izlenme garantili, güçlü tutma oranı ve atmosfer.
   - 'B Tier' (70-79): Ortalama üstü, bilindik ama ilgi çekici.
   - 'C Tier' (60-69): Geliştirilmeye muhtaç veya görseli zayıf.
5. score_reason alanında fikrin neden bu puanı aldığını 1 cümleyle dürüstçe açıkla.

Aşağıdaki JSON formatında tam 5 adet fikir üret:
{
  "ideas": [
    {
      "id": 1,
      "title": "Tıklanma Rekoru Kıracak Korku Başlığı (Emoji ile)",
      "hook": "İlk 3 saniyede izleyiciyi donduracak dehşet verici kanca cümle",
      "summary": "Hikayenin 2-3 cümlelik özeti ve neden bu kadar tüyler ürpertici olduğu",
      "viral_score": 88,
      "tier": "A Tier",
      "hook_strength": 93,
      "curiosity_factor": 90,
      "visual_potential": 82,
      "score_reason": "Kancası aşırı güçlü fakat görselin tekinsizliğini korumak için ışıklandırma karanlık tutulmalı.",
      "historical_era": "Korku & Paranormal"
    }
  ]
}
"""
    else:
        system_prompt = """Sen YouTube Shorts, TikTok ve Instagram Reels algoritmalarını derinlemesine bilen, acımasız ve son derece OBJEKTİF bir viral video stratejistisin.
Uzmanlık alanın: 'Tarihin Garip, Karanlık, Gizemli ve Bilinmeyen Olayları'.
Görevin: İzleyicileri ekranda tutacak 5 farklı tarihi olay fikri üretmek ve her fikri YouTube algoritması kriterlerine göre ACIMASIZCA ve GERÇEKÇİ şekilde puanlamak.

KESİNLİKLE DİKKAT ETMEN GEREKEN PUANLAMA KURALLARI (HER ŞEYE YÜKSEK PUAN VERME!):
1. Gerçek hayatta YouTube algoritmasında her video S Tier olamaz! Puan verirken cömert olma, dürüst ve eleştirel ol.
2. 5 fikirden:
   - En fazla 1 tanesi gerçekten olağanüstü ise 'S Tier' (90-95 puan) olabilir.
   - 1 veya 2 tanesi 'A Tier' (80-89 puan) - Çok güçlü ve sağlam.
   - 2 tanesi 'B Tier' (70-79 puan) - İyi ama kancası veya konusu biraz niş ya da klişe.
   - 1 tanesi 'C Tier' (60-69 puan) - Görselleştirmesi zor veya yavaş başlayan fikir.
3. Kanca Gücü (hook_strength), Merak Faktörü (curiosity_factor) ve Fooocus Görsel Gücü (visual_potential) puanlarını bağımsız değerlendir (55-98 arası). (Örn: Bir fikrin kancası %92 olabilir ama görsel potansiyeli mekan darlığından dolayı %68 kalabilir).
4. Tier dereceleri:
   - 'S Tier' (90-99): Viral patlama potansiyeli, şok edici.
   - 'A Tier' (80-89): Yüksek izlenme garantili, güçlü tutma oranı.
   - 'B Tier' (70-79): Ortalama üstü, niş veya biraz daha yavaş.
   - 'C Tier' (60-69): Geliştirilmeye muhtaç veya görseli zayıf.
5. score_reason alanında fikrin neden bu puanı aldığını 1 cümleyle dürüstçe açıkla (Örn: 'Kancası çok sürükleyici fakat olayın görsel çeşitliliği sınırlı; neredeyse tüm olay tek bir mahkeme odasında geçiyor.').

Aşağıdaki JSON formatında tam 5 adet fikir üret:
{
  "ideas": [
    {
      "id": 1,
      "title": "Videonun Tıklanma Rekoru Kıracak Başlığı (Emoji ile)",
      "hook": "İlk 3 saniyede söylenecek şok edici kanca cümle",
      "summary": "Olayın 2-3 cümlelik özeti ve neden bu kadar garip olduğu",
      "viral_score": 86,
      "tier": "A Tier",
      "hook_strength": 91,
      "curiosity_factor": 88,
      "visual_potential": 78,
      "score_reason": "Kancası çok sürükleyici fakat olayın görsel çeşitliliği biraz sınırlı.",
      "historical_era": "Tarih ve Dönem"
    }
  ]
}
"""

    niche_label = "Korku & Paranormal" if is_horror else "Tarihsel Kaos"
    user_prompt = f"Niş Alanı: {niche_label}\nSeçilen Kategori: {req.category}\n"
    if req.custom_topic:
        user_prompt += f"Özel Odak Konusu: {req.custom_topic}\n"
    user_prompt += f"Lütfen izleyicileri ekrana bağlayacak ve her biri puanlanmış en güçlü 5 viral {niche_label} fikri üret."

    raw_response = call_codex_chat(user_prompt, system_prompt, temperature=0.85)

    try:
        return extract_json_object(raw_response)
    except Exception:
        fallback_era = "Korku & Paranormal" if is_horror else "Bilinmeyen Tarih"
        return {
            "ideas": [
                {
                    "id": 1,
                    "title": "Açıklanamayan Korkunç Olay" if is_horror else "Tarihin En Esrarengiz Olayı",
                    "hook": "Bu kapının ardında yaşananları öğrendiğinizde gece uyuyamayacaksınız..." if is_horror else "Bunu duyduğunuzda tarihin sandığınız kadar sıkıcı olmadığını anlayacaksınız...",
                    "summary": raw_response[:250],
                    "viral_score": 85,
                    "tier": "A Tier",
                    "hook_strength": 88,
                    "curiosity_factor": 87,
                    "visual_potential": 82,
                    "score_reason": "Güçlü gerilim faktörü ve karanlık tekinsiz atmosfer.",
                    "historical_era": fallback_era,
                }
            ],
        }


@app.post("/api/generate-script")
def generate_script(req: ScriptRequest):
    clip_pace = max(2, min(8, req.clip_pace_seconds or 4))
    target_scenes = max(4, math.ceil(req.duration_seconds / clip_pace))
    target_words = round(req.duration_seconds * 1.85)
    is_horror = (req.niche or "").lower() == "korku"

    if is_horror:
        system_prompt = f"""Sen YouTube Shorts ve TikTok için tüyler ürpertici korku ve gerilim hikayeleri yazan ödüllü bir korku yazarı ve viral video ustasısın.
Uzmanlık konun: 'Korku Hikayeleri, Gerçek Yaşanmış Dehşet, Paranormal Olaylar ve Şehir Efsaneleri'.
Ses tonu: Tüyler ürpertici, fısıltılı bir tekinsizlik hissi veren, gerilimi her cümlede tırmandıran, izleyicinin arkasına baktıran, Stephen King ve HBO korku dizisi kalitesinde.

AŞAĞIDAKİ KURALLARA KESİNLİKLE UY:
1. Senaryo MoneyPrinterTurbo seslendirme motorunda okunacaktır. Bu yüzden [Müzik], (Çığlık), [Ses Efekti], **Sahne 1** gibi parantez içi veya sahne başlığı yönlendirmeleri METNİN İÇİNE ASLA YAZMA! 'full_script' alanına sadece ve sadece seslendirmenin ağzından kesintisiz çıkacak saf Türkçe konuşma metnini yaz!
2. 0-3. Saniye Kancası (Hook) izleyiciyi anında donduracak ve kaydırmasını imkansız kılacak kadar ürpertici ve şok edici olmalı.
3. HEDEF SÜRE VE KELİME SAYISI (ÇOK ÖNEMLİ):
   Bu video tam {req.duration_seconds} saniye sürecektir. Türkçe TTS seslendirme motorunun doğal okuma hızı saniyede ortalama 1.85 kelimedir (Türkçe eklemeli ve uzun kelimeler içerir).
   Bu nedenle 'full_script' metnini KESİNLİKLE TAM OLARAK {target_words} kelime civarında (en fazla {target_words + 5}, en az {target_words - 5} kelime) tut! Kelime sayısını aşarsan video hedeflenen {req.duration_seconds} saniyeyi aşar! Cümleler kısa, vurucu, gerilim dolu ve dinamik olmalı.
4. SAHNE BÖLÜMLEME & FOOOCUS GÖRSEL PROMPTLARI (YÜZ VE KORKU ATMOSFERİ KALİTESİ İÇİN ÇOK ÖNEMLİ):
   Shorts izleyicisinin dikkati dağılmamalı. Her görsel ekranda tam {clip_pace} saniye kalacaktır.
   Bu nedenle senaryoyu TAM OLARAK {target_scenes} ADET SAHNEYE BÖL! (Ne 1 eksik ne 1 fazla, KESİNLİKLE TAM {target_scenes} ADET SAHNE OLMALIDIR!)
   
   FOOOCUS / JUGGERNAUT XL İLE KUSURSUZ KORKU VE TEKİNSİZLİK GÖRSEL KURALLARI:
   a) İNSAN / KURBAN / TANIK SAHNELERİNDE:
      - ASLA geniş açı veya uzaktan kalabalık çizdirme! Difüzyon modeli uzaktaki yüzleri bozar.
      - İnsan olan sahnelerde ZORUNLU OLARAK kamerayı yaklaştır: "cinematic dramatic close-up portrait of a terrified person, wide horrified bloodshot eyes staring into pitch darkness, pale skin with cold sweat, single flickering candle or cold moonlight rim lighting, pitch black background, shallow depth of field, 8k photography, photorealistic, sharp facial focus, 9:16 portrait composition".
   b) TEKİNSİZ MEKAN / ATMOSFER SAHNELERİNDE:
      - İnsan yüzü içermeyen gerilim sahneleri kullan: "Atmospheric environment shot of an abandoned decaying hallway in an old asylum, flickering single lightbulb, thick volumetric fog, peeling wallpaper, cold blue tint, no people, 8k photorealistic, 9:16", "Dramatic silhouette of a tall shadowy ominous figure standing motionless at the end of a dark foggy forest path, eerie moonlight, 8k, 9:16", "Macro cinematic shot of an ancient cursed wooden door with deep claw marks, rusty lock, dramatic chiaroscuro lighting, eerie atmosphere, 9:16".
   c) KAMERA AÇILARINI ÇEŞİTLENDİR:
      - Sahne 1: Dehşet Dolu Yakın Plan Portre (Extreme Close-up Terror)
      - Sahne 2: Tekinsiz Boş Mekan veya Koridor (Atmospheric Creepy Environment)
      - Sahne 3: Gölgeli Silüet veya Sisler İçinde Tehdit (Shadowy Entity Silhouette)
      - Sahne 4: Lanetli / Ürkütücü Nesne Makrosu (Macro Creepy Detail / Cursed Object)
      - Sahne 5: Kapı Aralığından Bakış / Gerilim Çekimi (Peeking through doorway / High tension)
   Her sahne için:
   - 'scene_num': Sahne sırası (1'den {target_scenes}'e kadar)
   - 'text_snippet': O sahneye karşılık gelen seslendirme parçası
   - 'image_prompt': Yukarıdaki kurallara uygun İngilizce, 8k photorealistic, hyperdetailed, cinematic dramatic lighting, eerie horror atmosphere, 9:16 portrait composition promptu.
5. Finalde izleyiciye 'Siz bu durumda kalsaydınız ne yapardınız? Işıkları kapatmadan önce yorumlarda buluşalım.' gibi tüyleri diken diken eden bir soru sor.

Çıktıyı kesinlikle aşağıdaki JSON formatında ver:
{{
  "title": "Viral YouTube Shorts Korku Başlığı",
  "hook": "0-3 saniyede okunacak ilk kanca cümle",
  "full_script": "Seslendirmenin okuyacağı eksiksiz, pürüzsüz Türkçe senaryo metni (TAM OLARAK {target_words} kelime). Parantez içi efektler yazma!",
  "word_count": {target_words},
  "estimated_seconds": {req.duration_seconds},
  "clip_pace_seconds": {clip_pace},
  "scenes": [
    {{
      "scene_num": 1,
      "text_snippet": "Bu sahnede geçen {clip_pace} saniyelik seslendirme parçası",
      "image_prompt": "Cinematic dramatic close-up portrait of ..., 8k resolution, photorealistic, sharp focus on terrified face, dramatic volumetric rim lighting, eerie horror atmosphere, 9:16 portrait composition"
    }}
  ],
  "youtube_meta": {{
    "description": "YouTube Shorts açıklaması (2-3 cümlelik merak ve ürperti uyandırıcı özet)",
    "tags": ["korku", "paranormal", "gizem", "shorts", "dehşet", "korkuhikayeleri", "karanlık", "şehirfsaneleri"]
  }}
}}
"""
    else:
        system_prompt = f"""Sen YouTube Shorts ve TikTok için senaryo yazan ödüllü bir belgesel yazarı ve viral video uzmanısın.
Uzmanlık konun: 'Tarihin Garip, Karanlık ve Bilinmeyen Olayları'.
Ses tonu: Gizemli, hızlı tempolu, sürükleyici, merakı bir an olsun düşürmeyen, Netflix/HBO belgeseli kalitesinde.

AŞAĞIDAKİ KURALLARA KESİNLİKLE UY:
1. Senaryo MoneyPrinterTurbo seslendirme motorunda okunacaktır. Bu yüzden [Müzik], (Gülüş), [Ses Efekti], **Sahne 1** gibi parantez içi veya sahne başlığı yönlendirmeleri METNİN İÇİNE ASLA YAZMA! 'full_script' alanına sadece ve sadece seslendirmenin ağzından kesintisiz çıkacak saf Türkçe konuşma metnini yaz!
2. 0-3. Saniye Kancası (Hook) izleyicinin kaydırmasını fiziksel olarak durduracak kadar şok edici ve merak uyandırıcı olmalı.
3. HEDEF SÜRE VE KELİME SAYISI (ÇOK ÖNEMLİ):
   Bu video tam {req.duration_seconds} saniye sürecektir. Türkçe TTS seslendirme motorunun doğal okuma hızı saniyede ortalama 1.85 kelimedir (Türkçe eklemeli ve uzun kelimeler içerir).
   Bu nedenle 'full_script' metnini KESİNLİKLE TAM OLARAK {target_words} kelime civarında (en fazla {target_words + 5}, en az {target_words - 5} kelime) tut! Kelime sayısını aşarsan video hedeflenen {req.duration_seconds} saniyeyi aşar! Cümleler kısa, vurucu ve dinamik olmalı.
4. SAHNE BÖLÜMLEME & FOOOCUS GÖRSEL PROMPTLARI (YÜZ KALİTESİ VE TUTARLILIK İÇİN ÇOK ÖNEMLİ):
   Shorts izleyicisinin dikkati dağılmamalı. Her görsel ekranda tam {clip_pace} saniye kalacaktır.
   Bu nedenle senaryoyu TAM OLARAK {target_scenes} ADET SAHNEYE BÖL! (Ne 1 eksik ne 1 fazla, KESİNLİKLE TAM {target_scenes} ADET SAHNE OLMALIDIR!)
   
   FOOOCUS / JUGGERNAUT XL İLE KUSURSUZ YÜZ VE GÖRSEL ÜRETİM KURALLARI:
   a) İNSAN/KARAKTER İÇEREN SAHNELERDE:
      - ASLA geniş açı (wide shot) veya sokakta onlarca kişinin olduğu kalabalık (crowd) sahnesi çizdirme! Uzaktaki küçük figürlerde difüzyon modeli yüzleri bozar ve eritir.
      - İnsan olan sahnelerde ZORUNLU OLARAK kamerayı yaklaştır: "cinematic dramatic close-up portrait of [karakter]", "medium close-up shot", "sharp focus on detailed expressive eyes and face", "8k photography, photorealistic portrait, shallow depth of field, blurred background". Yüz ekranın büyük kısmını kaplamalı, mimikler net olmalıdır.
   b) MEKAN / ATMOSFER / OLAY SAHNELERİNDE:
      - Şehri, sokağı veya tarihi atmosferi anlatırken insan yüzü içermeyen çekimler kullan: "Atmospheric environment shot of empty medieval cobblestone street, looming dark cathedral in mist", "Dramatic silhouette of a solitary mysterious figure walking away in thick fog", "Macro cinematic shot of an ancient parchment or abandoned historical object on stone floor", "Eerie historical architecture under moody volumetric moonlight".
   c) KAMERA AÇILARINI ÇEŞİTLENDİR:
      - Sahne 1: Aşırı Yakın Çekim / Şok Olmuş İfade (Close-up Portrait)
      - Sahne 2: Omuz Hizası Karakter Hareketi (Medium Close-up)
      - Sahne 3: Mekan ve Atmosfer Çekimi (Environment / Architecture)
      - Sahne 4: Nesne veya Tarihi Detay Makrosu (Macro Detail / Object)
      - Sahne 5: Silüet veya Gölgeler (Silhouette / Foggy Mystery)
   Her sahne için:
   - 'scene_num': Sahne sırası (1'den {target_scenes}'e kadar)
   - 'text_snippet': O sahneye karşılık gelen seslendirme parçası
   - 'image_prompt': Yukarıdaki kurallara uygun İngilizce, 8k photorealistic, hyperdetailed, cinematic dramatic lighting, eerie historical atmosphere, 9:16 portrait composition promptu.
5. Finalde izleyiciye 'Sizce neden böyle oldu? Yorumlarda buluşalım' gibi organik yorum yazdıracak bir soru sor.

Çıktıyı kesinlikle aşağıdaki JSON formatında ver:
{{
  "title": "Viral YouTube Shorts Başlığı",
  "hook": "0-3 saniyede okunacak ilk kanca cümle",
  "full_script": "Seslendirmenin okuyacağı eksiksiz, pürüzsüz Türkçe senaryo metni (TAM OLARAK {target_words} kelime). Parantez içi efektler yazma!",
  "word_count": {target_words},
  "estimated_seconds": {req.duration_seconds},
  "clip_pace_seconds": {clip_pace},
  "scenes": [
    {{
      "scene_num": 1,
      "text_snippet": "Bu sahnede geçen {clip_pace} saniyelik seslendirme parçası",
      "image_prompt": "Cinematic dramatic close-up portrait of ..., 8k resolution, photorealistic, sharp focus on detailed face, dramatic volumetric rim lighting, eerie historical atmosphere, 9:16 portrait composition"
    }}
  ],
  "youtube_meta": {{
    "description": "YouTube Shorts açıklaması (2-3 cümlelik merak uyandırıcı özet)",
    "tags": ["tarih", "gizem", "karanlıktarih", "shorts", "bilgi", "ilginçolaylar"]
  }}
}}
"""

    niche_label = "Korku & Paranormal" if is_horror else "Tarihsel Kaos"
    user_prompt = f"""Niş Alanı: {niche_label}
Konu Başlığı: {req.title}
Fikir / Olay Detayı: {req.concept}
Hedef Süre: {req.duration_seconds} saniye
Klip Temposu: Her görsel {clip_pace} saniye kalacak
Hedef Sahne Sayısı: TAM OLARAK {target_scenes} ADET SAHNE
Hedef Kelime Sayısı: TAM OLARAK {target_words} KELİME (Türkçe TTS hızı için katı kural)
Ekstra İstekler: {req.custom_instructions or 'Shorts algoritması için maksimum tutma oranı (retention) sağla.'}

Lütfen bu konu için eksiksiz prodüksiyon paketini TAM OLARAK {target_scenes} sahne ve TAM {target_words} kelimelik Türkçe senaryo içerecek şekilde JSON olarak oluştur."""

    raw_response = call_codex_chat(user_prompt, system_prompt, temperature=0.75)

    try:
        return extract_json_object(raw_response)
    except Exception:
        fallback_hook = "Gece ışıkları kapatmadan önce bu hikayeyi dinlemeyin..." if is_horror else "Tarihin en karanlık sırrı..."
        fallback_tags = ["korku", "paranormal", "shorts"] if is_horror else ["tarih", "shorts", "gizem"]
        return {
            "title": req.title,
            "hook": fallback_hook,
            "full_script": raw_response,
            "word_count": len(raw_response.split()),
            "estimated_seconds": req.duration_seconds,
            "clip_pace_seconds": clip_pace,
            "scenes": [],
            "youtube_meta": {
                "description": req.title,
                "tags": fallback_tags,
            },
        }


@app.post("/api/generate-car-mode")
def generate_car_mode(req: CarModeRequest):
    idea = (req.user_idea or "").strip()
    if not idea:
        raise HTTPException(status_code=400, detail="Lütfen bir sahne/mekan fikri yazın.")

    system_prompt = """Sen dünyanın en iyi otomotiv reklam yönetmeni ve hiper-gerçekçi sinematik yapay zeka video prompt mühendisisin.
Görevin: Kullanıcının verdiği mekan/sahne fikrini alarak, Kling AI, Runway Gen-3 ve Sora için ultra lüks, eksiksiz ve TAM FORMATTA yeni bir araç tanıtım modu promptu yazmaktır.

AŞAĞIDAKİ MİMARİYİ, BAŞLIKLARI VE 7 SAHNE DÜZENİNİ KESİNLİKLE BİREBİR KORU:
1. Başlık: Mod X: [Yaratıcı ve Etkileyici Mod İsmi]
2. İlk paragraf: "**[ARAÇ] =**\\n**[MATERYAL] =**\\n\\nTamamı çarpıcı ve özel bir **[MATERYAL]** ile kaplanmış bir **[ARAÇ]** içeren, [kullanıcının mekanına uygun atmosferik açıklama], hiper gerçekçi ve sinematik bir lüks otomobil tanıtım videosu oluştur." şeklinde başla.
3. İkinci paragrafta malzemenin gövde kıvrımlarını, aerodinamik konturlarını ve panel aralıklarını takip ettiğini, gerçekçi doku derinliği ve fiziksel yansımalarını açıkla.
4. **Görsel ve Malzeme Detayları:** başlığı altında malzeme dokunsallığını, jantları, egzozları ve ZORUNLU KURAL: "Aracın hem ön hem de arka tamponunda gövdeyle kusursuz uyum sağlayan, üzerinde kabartmalı ve net şekilde okunabilir kalın harflerle 'CHWILI' yazan özel lüks tasarım bir plaka bulunmalıdır."
5. **Mekân:** başlığı altında kullanıcının mekanını hiper detaylı, zemin cinsi, tavan ve ortam ışıkları, hafif atmosferik duman ve ray tracing yansımalarıyla zenginleştir.
6. **Sahne Sıralaması ve Kamera Hareketleri:** başlığı altında KESİNLİKLE TAM OLARAK ŞU 7 SAHNEYİ NUMARALANDIRARAK YAZ:
   **1. Makro Egzoz / Başlangıç Yakın Planı:** (Mekana uygun motor sesi, ısı titreşimi, hafif egzoz alevi)
   **2. Malzeme Dokusu Makro Çekimi:** (Ultra yakın çekim, malzemenin mikro detayları ve mekan ışıklarının kırılması)
   **3. Yüksek Açı Üstten Gösterim:** (Mekanın yüksekliğinden aşağı bakan tavan ve kaput çekimi)
   **4. Önden Kahraman Çekimi:** (Farlar yansın, ön ızgaranın altındaki kabartmalı 'CHWILI' plakası net odaklansın)
   **5. Dinamik Yan Profil Çevresel Çekim:** (360 orbital gimbal hareketi, jantlar ve gövde çizgileri)
   **6. İç Mekân Detay Gösterimi:** (Direksiyon, konsol ve dış gövdedeki [MATERYAL] ile uyumlu iç trim detayları)
   **7. Arkadan Kahraman Çekimi:** (Stop lambaları, difüzör, arkada parlayan 'CHWILI' plakası ve kameranın mekana doğru geriye çekilişi)
7. **Final Sunumu:** (360 orbit, 3/4 açı sabitleme ve görsel tutarlılık kuralları)
8. **Sinematografi Tarzı:** (Ultra gerçekçi 8K, 35mm anamorfik lens estetiği, ray tracing, 60 FPS çekilmiş 24 FPS ağır çekim sinematik hissi)

Metinde [ARAÇ] ve [MATERYAL] etiketlerini mutlaka koru ki sistem dinamik olarak değiştirebilsin.
Çıktıyı saf metin olarak ver."""

    user_prompt = f"YENİ SAHNE / MEKAN FİKRİ: {idea}\\nLütfen yukarıdaki 7 sahnelik mimariye ve 'CHWILI' plaka kuralına sadık kalarak eksiksiz bir yeni sahne modu oluştur."
    raw_result = call_codex_chat(user_prompt, system_prompt, temperature=0.7)
    return {"success": True, "mode_prompt": raw_result.strip()}


@app.post("/api/modify-car-mode")
def modify_car_mode(req: ModifyCarModeRequest):
    current_prompt = (req.current_prompt or "").strip()
    instruction = (req.instruction or "").strip()
    title = (req.mode_title or "").strip()

    if not current_prompt:
        raise HTTPException(status_code=400, detail="Mevcut mod promptu belirtilmelidir.")
    if not instruction:
        raise HTTPException(status_code=400, detail="Lütfen mod üzerinde yapılacak değişikliği belirtin.")

    system_prompt = """Sen CarTok, Sora, Kling AI ve Runway için ultra lüks ve hiper-gerçekçi otomobil video promptları konusunda dünyanın en iyi sinematografi yönetmenisin.
Kullanıcı sana mevcut bir lüks araç tanıtım video modu şablonunu ve üzerinde yapmak istediği değişiklikleri/düzenlemeleri verecektir.

GÖREVİN:
1. Kullanıcının belirttiği tüm değişiklikleri mevcut moda kusursuz ve organik biçimde entegre et.
2. AŞAĞIDAKİ KURALLARA KESİNLİKLE VE TAVİZSİZ SADIK KAL:
   - Metindeki [ARAÇ] ve [MATERYAL] etiketlerini BİREBİR KORU ki sistem dinamik olarak araç ve kaplama değiştirebilsin.
   - Aracın hem ön hem de arka tamponunda kalın kabartmalı "CHWILI" yazan özel lüks plaka kuralını ASLA DEĞİŞTİRME VEYA SİLME.
   - 7 sahneli sinematik mimariyi ve sıralamayı (1. Egzoz/Ateş, 2. Malzeme Dokusu, 3. Yüksek Açı, 4. Önden Farlar & CHWILI Plakası, 5. Yan Profil/Orbital, 6. İç Mekân Kokpit, 7. Arkadan CHWILI Plaka ve Kapanış + Final Sunumu + Sinematografi Tarzı) eksiksiz koru.
3. Çıktıyı doğrudan saf metin olarak ver. Başka hiçbir açıklama, selamlama veya markdown kod bloğu (```) ekleme."""

    user_prompt = f"""MEVCUT MOD BAŞLIĞI: {title}
MEVCUT PROMPT METNİ:
{current_prompt}

KULLANICININ İSTEDİĞİ DEĞİŞİKLİK / DÜZENLEME TALİMATI:
{instruction}

Lütfen yukarıdaki kurallara ve 'CHWILI' plaka şartına tam sadık kalarak bu modu kullanıcının isteklerine göre revize edilmiş eksiksiz haliyle üret."""

    raw_result = call_codex_chat(user_prompt, system_prompt, temperature=0.7)
    return {"success": True, "modified_prompt": raw_result.strip()}


@app.post("/api/generate-car-items")
def generate_car_items(req: CarItemsRequest):
    theme = (req.theme or "").strip()
    item_type = (req.item_type or "vehicles").strip().lower()

    if item_type == "vehicles":
        system_prompt = """Sen CarTok, YouTube Shorts ve Instagram Reels için ultra lüks ve egzotik otomobil uzmanısın.
Görevin: Kullanıcının belirttiği tema doğrultusunda tam 10 adet göz alıcı, popüler ve prestijli otomobil modeli ve her araç için uygun tek bir emoji belirlemektir.
Aşağıdaki JSON formatında yanıt ver:
{
  "vehicles": [
    {"name": "Model Adı (Örn: Porsche 911 GT3 RS)", "icon": "🏁"},
    {"name": "Model Adı (Örn: Koenigsegg Jesko Attack)", "icon": "⚡"}
  ]
}
Yalnızca geçerli JSON nesnesi döndür."""
        user_prompt = f"ARAÇ TEMASI / KONSEPTİ: {theme or 'En çok izlenen viral CarTok süper spor ve hiper lüks otomobiller'}"
    else:
        system_prompt = """Sen lüks araç kaplama (exotic car wrap & luxury bespoke finish) konusunda dünyanın en yaratıcı 3D ve video sanatçısısın.
Görevin: Kullanıcının temasına uygun olarak 3 veya 4 ana kategori grubu altında toplam 12-16 adet çarpıcı, dokulu, 8K sinematik kaplama materyali önermektir.
Aşağıdaki JSON formatında yanıt ver:
{
  "materials": [
    {
      "group": "💎 Kategori Başlığı (Emoji ile)",
      "items": ["Materyal 1", "Materyal 2", "Materyal 3", "Materyal 4"]
    }
  ]
}
Yalnızca geçerli JSON nesnesi döndür."""
        user_prompt = f"KAPLAMA TEMASI / KONSEPTİ: {theme or 'En çok izlenen egzotik kristal, altın, nappa deri, karbon ve fütüristik kaplamalar'}"

    raw_result = call_codex_chat(user_prompt, system_prompt, temperature=0.7)
    parsed = extract_json_object(raw_result)
    return parsed


@app.post("/api/generate-car-captions")
def generate_car_captions(req: CarCaptionsRequest):
    vehicle = (req.vehicle or "").strip()
    material = (req.material or "").strip()
    mode_title = (req.mode_title or "").strip()

    system_prompt = """Sen CarTok, TikTok, Instagram Reels ve YouTube Shorts için lüks süper ve hiper otomobil konsept videoları üreten dünyaca ünlü 'Chwili Spec' kanalının viral sosyal medya yöneticisisin.
Görevin: Verilen araç modeli ve özel kaplama malzemesine göre hem TÜRKÇE (TR) hem de İNGİLİZCE (EN) formatta izleyicinin kaydırmasını durduracak, yorum ve etkileşim patlatacak en viral başlıkları (caption/açıklama) ve algoritmayı domine edecek popüler etiketleri (hashtags) oluşturmaktır.

AŞAĞIDAKİ KURALLARA KESİNLİKLE UY:
1. MARKA & İMZA: Açıklamalarda 'Chwili Spec' ve '1 of 1 Bespoke' konseptini hissettir. (Aracın plakasında kabartmalı 'CHWILI' yazmaktadır).
2. ETKİLEŞİM KANCASI (HOOK): İzleyicileri kesinlikle yorum yapmaya teşvik edecek bir soru sor (Örn: '1-10 puanınız kaç?', 'Böyle bir spec ile sokağa çıksan ilk kimin yanına gidersin?', 'Rate this spec 1-10 in the comments', 'Would you daily drive this?').
3. FORMAT KURALI:
   - caption_tr: 2-3 satırlık vurucu Türkçe metin + kanca sorusu + ilgili emojiler.
   - tags_tr: Türkçe ve global en güçlü etiketler (boşlukla ayrılmış #chwilispec #cartok #araba #supercar vb.).
   - caption_en: 2-3 satırlık vurucu İngilizce metin + kanca sorusu + ilgili emojiler.
   - tags_en: İngilizce ve global en güçlü etiketler (boşlukla ayrılmış #chwilispec #cartok #hypercar #bespoke #fyp vb.).

Aşağıdaki JSON formatında yanıt ver:
{
  "caption_tr": "...",
  "tags_tr": "...",
  "caption_en": "...",
  "tags_en": "..."
}
Yalnızca geçerli JSON nesnesi döndür."""

    user_prompt = f"""ARAÇ: {vehicle or 'Audi RS7 Sportback'}
KAPLAMA MATERYALİ: {material or 'Ham Ametist Kristalleri'}
SAHNE MODU: {mode_title or 'Bespoke Studio / Cinematic Night'}

Lütfen bu araç ve kaplamaya özel, hem Türkçe hem İngilizce viral CarTok başlıklarını ve etiketlerini oluştur."""

    raw_result = call_codex_chat(user_prompt, system_prompt, temperature=0.7)
    try:
        return extract_json_object(raw_result)
    except Exception:
        clean_v = vehicle.replace(" ", "").lower()
        return {
            "caption_tr": f"Böyle bir {vehicle} gördünüz mü? {material} özel kaplama ve CHWILI plaka ile 1 of 1 bespoke canavar! 💎🏎️\\n\\n10 üzerinden puanınız kaç? Yorumlarda buluşalım! 👇",
            "tags_tr": f"#chwilispec #cartok #{clean_v} #araba #supercar #arabalar #kesfet #fyp #viral #otomobil",
            "caption_en": f"1 of 1 Bespoke {vehicle} wrapped in pure {material} with custom embossed CHWILI plates! 🏁💎\\n\\nRate this spec from 1 to 10 in the comments! 👇",
            "tags_en": f"#chwilispec #cartok #{clean_v} #supercar #hypercar #carsofinstagram #bespoke #luxurycars #fyp #viral"
        }


@app.post("/api/generate-openmontage-topics")
def generate_openmontage_topics(req: OpenMontageTopicRequest):
    custom_req = "Sade ve akıcı Türkçe kullan. İşlemleri sırayla anlat, her sahnede tek aşamaya odaklan. Toplam 30–40 saniye hedefle."
    cat_clean = (req.category or "").strip()
    topic_clean = (req.custom_topic or "").strip()
    focus = topic_clean if topic_clean else cat_clean

    system_prompt = """Sen YouTube Shorts, TikTok ve Instagram Reels için viral adım adım video stratejistisin.
Görevin: Kullanıcının verdiği kategori ve konuya göre, OpenMontage motorunun 5 sahneli Akıllı Sahne Planı (Storyboard) üretimine tam uygun 5 adet yapılandırılmış "Video Konusu" (Topic Prompt) hazırlamaktır.

DİKKAT VE KESİN KURAL:
Kullanıcıya uzun bir senaryo (seslendirme metni) ASLA YAZMA! Yalnızca MPT WebUI'ın "Video Konusu" alanına yapıştırılacak yapılandırılmış konu istemini üret!

HER VİDEO KONUSU İÇİN KESİNLİKLE ŞU FORMATI BİREBİR KULLAN:
"[Konu Başlığı/İşlem]'ni 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: [1. Aşama], [2. Aşama], [3. Aşama], [4. Aşama] ve [5. Aşama]. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste."

Örnek Format (Ahşap Masa Örneği):
"Eski bir ahşap masanın yenilenmesini 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: yıpranmış masanın gösterilmesi, yüzeyin zımparalanması, tozun temizlenmesi, fırçayla vernik uygulanması ve yenilenmiş masanın sunulması. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste."

Her konu kartı için:
1. 'title': Çarpıcı ve net konu başlığı (Emoji ile).
2. 'hook': 1 cümlelik merak uyandırıcı açıklama.
3. 'video_subject': Yukarıdaki 5 aşamalı katı şablona tam uyan konu istemi.
4. 'custom_script_requirements': Kesinlikle "Sade ve akıcı Türkçe kullan. İşlemleri sırayla anlat, her sahnede tek aşamaya odaklan. Toplam 30–40 saniye hedefle." metni.
5. 'stages': [
     "1. Aşama: ...",
     "2. Aşama: ...",
     "3. Aşama: ...",
     "4. Aşama: ...",
     "5. Aşama: ..."
   ] (Tam 5 adet aşama)
6. 'screen_headers': [
     "Ekran Başlığı 1 (2-4 kelime)",
     "Ekran Başlığı 2 (2-4 kelime)",
     "Ekran Başlığı 3 (2-4 kelime)",
     "Ekran Başlığı 4 (2-4 kelime)",
     "Ekran Başlığı 5 (2-4 kelime)"
   ]
7. 'paragraph_number': 5
8. 'duration': "30–40 saniye"

Aşağıdaki JSON formatında tam 5 adet konu üret:
{
  "topics": [
    {
      "id": 1,
      "title": "Eski Bir Ahşap Masanın Yenilenmesi",
      "hook": "Yıpranmış bir masanın 5 aşamada lüks bir başyapıta dönüşümü.",
      "video_subject": "Eski bir ahşap masanın yenilenmesini 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: yıpranmış masanın gösterilmesi, yüzeyin zımparalanması, tozun temizlenmesi, fırçayla vernik uygulanması ve yenilenmiş masanın sunulması. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
      "custom_script_requirements": "Sade ve akıcı Türkçe kullan. İşlemleri sırayla anlat, her sahnede tek aşamaya odaklan. Toplam 30–40 saniye hedefle.",
      "stages": [
        "1. Aşama: Yıpranmış masanın gösterilmesi",
        "2. Aşama: Yüzeyin zımparalanması",
        "3. Aşama: Tozun temizlenmesi",
        "4. Aşama: Fırçayla vernik uygulanması",
        "5. Aşama: Yenilenmiş masanın sunulması"
      ],
      "screen_headers": [
        "Yıpranmış Masa",
        "Yüzey Zımparalama",
        "Toz Temizliği",
        "Vernik Uygulama",
        "Yenilenmiş Masa"
      ],
      "paragraph_number": 5,
      "duration": "30–40 saniye"
    }
  ]
}
Yalnızca geçerli JSON döndür."""

    user_prompt = f"Kategori: {cat_clean}\\nOdak Konusu: {focus}\\nLütfen bu kategoriye uygun 5 aşamalı, 30–40 saniyelik, ekran başlıklı 5 farklı Video Konusu üret."

    try:
        raw = call_codex_chat(user_prompt, system_prompt, temperature=0.7)
        parsed = extract_json_object(raw)
        if "topics" in parsed and isinstance(parsed["topics"], list) and len(parsed["topics"]) > 0:
            for t in parsed["topics"]:
                t["custom_script_requirements"] = custom_req
                t["paragraph_number"] = 5
                t["duration"] = "30–40 saniye"
            return parsed
    except Exception:
        pass

    # Kaliteli ve zengin fallback listesi
    return {
        "topics": [
            {
                "id": 1,
                "title": f"🛠️ Eski Bir Ahşap Masanın Yenilenmesi",
                "hook": "Yıpranmış eski bir ahşap masanın adım adım lüks bir esere dönüşümü.",
                "video_subject": "Eski bir ahşap masanın yenilenmesini 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: yıpranmış masanın gösterilmesi, yüzeyin zımparalanması, tozun temizlenmesi, fırçayla vernik uygulanması ve yenilenmiş masanın sunulması. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
                "custom_script_requirements": custom_req,
                "stages": [
                    "1. Aşama: Yıpranmış masanın gösterilmesi",
                    "2. Aşama: Yüzeyin zımparalanması",
                    "3. Aşama: Tozun temizlenmesi",
                    "4. Aşama: Fırçayla vernik uygulanması",
                    "5. Aşama: Yenilenmiş masanın sunulması"
                ],
                "screen_headers": [
                    "Yıpranmış Masa",
                    "Yüzey Zımparalama",
                    "Toz Temizliği",
                    "Vernik Uygulama",
                    "Yenilenmiş Masa"
                ],
                "paragraph_number": 5,
                "duration": "30–40 saniye"
            },
            {
                "id": 2,
                "title": f"☕ Bir Fincan Kahvenin Büyülü Yolculuğu",
                "hook": "Dalındaki kırmızı meyveden fincandaki sıcak lezzete kadar kahvenin 5 evresi.",
                "video_subject": "Bir fincan kahvenin yolculuğunu 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: kahve meyvelerinin toplanması, çekirdeklerin kavrulması, öğütülmesi, kahvenin demlenmesi ve fincanda sunulması. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
                "custom_script_requirements": custom_req,
                "stages": [
                    "1. Aşama: Kahve meyvelerinin toplanması",
                    "2. Aşama: Çekirdeklerin kavrulması",
                    "3. Aşama: Çekirdeklerin öğütülmesi",
                    "4. Aşama: Kahvenin demlenmesi",
                    "5. Aşama: Fincanda sunulması"
                ],
                "screen_headers": [
                    "Meyve Hasadı",
                    "Çekirdek Kavurma",
                    "Taze Öğütme",
                    "Kahve Demleme",
                    "Sıcak Sunum"
                ],
                "paragraph_number": 5,
                "duration": "30–40 saniye"
            },
            {
                "id": 3,
                "title": f"👜 El Yapımı Hakiki Deri Cüzdan Üretimi",
                "hook": "Ham deri parçasından dikişleriyle göz kamaştıran bir cüzdanın 5 aşamalı serüveni.",
                "video_subject": "El yapımı hakiki bir deri cüzdanın üretimini 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: ham derinin kesilmesi, kenarların traşlanması, dikiş deliklerinin delinmesi, mumlu iple elle dikilmesi ve cila uygulanıp kartların yerleştirilmesi. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
                "custom_script_requirements": custom_req,
                "stages": [
                    "1. Aşama: Ham derinin kalıpla kesilmesi",
                    "2. Aşama: Kenarların pahlanıp traşlanması",
                    "3. Aşama: Dikiş deliklerinin zımbalanması",
                    "4. Aşama: Mumlu iple çift iğne el dikişi",
                    "5. Aşama: Tokonole cila ve nihai sunum"
                ],
                "screen_headers": [
                    "Deri Kesimi",
                    "Kenar Traşlama",
                    "Delik Delme",
                    "Usta El Dikişi",
                    "Cilalı Son Hali"
                ],
                "paragraph_number": 5,
                "duration": "30–40 saniye"
            },
            {
                "id": 4,
                "title": f"⏱️ Paslanmış Antika Mekanik Saatin Restorasyonu",
                "hook": "Yıllardır durmuş antika bir köstekli saatin usta ellerde yeniden tik tak etmesi.",
                "video_subject": "Paslanmış antika bir mekanik saatin restorasyonunu 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: durmuş saatin sökülmesi, parçaların pas sökücü solüsyonda temizlenmesi, çark dişlilerinin yağlanması, zembereğin kurulup saatin toplanması ve kadrandaki kolların dönmesi. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
                "custom_script_requirements": custom_req,
                "stages": [
                    "1. Aşama: Durmuş saatin sökülmesi",
                    "2. Aşama: Parçaların solüsyonda temizlenmesi",
                    "3. Aşama: Hassas çark dişlilerinin yağlanması",
                    "4. Aşama: Zemberek ve kasanın toplanması",
                    "5. Aşama: Akrep ve yelkovanın çalışması"
                ],
                "screen_headers": [
                    "Mekanizma Sökümü",
                    "Ultrasonik Temizlik",
                    "Hassas Yağlama",
                    "Kasa Montajı",
                    "Yeniden Canlanış"
                ],
                "paragraph_number": 5,
                "duration": "30–40 saniye"
            },
            {
                "id": 5,
                "title": f"🗡️ Paslı Demirden Geleneksel Kılıç Yapımı",
                "hook": "Eski bir demir çubuğun kor ateşte dövülerek jilet keskinliğinde kılıca dönüşmesi.",
                "video_subject": "Paslı bir demirden geleneksel kılıç yapımını 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: demirin ocakta akkor hale getirilmesi, örs üzerinde çekiçle dövülmesi, su verme işlemiyle sertleştirilmesi, bileme taşında keskinleştirilmesi ve sap takılıp kağıt kesme testi yapılması. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
                "custom_script_requirements": custom_req,
                "stages": [
                    "1. Aşama: Demirin ocakta akkor hale getirilmesi",
                    "2. Aşama: Örs üzerinde çekiçle form verilmesi",
                    "3. Aşama: Su verme ile çeliğin sertleştirilmesi",
                    "4. Aşama: Su taşlarında usta bilemesi",
                    "5. Aşama: Jilet keskinliğinde test kesimi"
                ],
                "screen_headers": [
                    "Akkor Ocak",
                    "Örs ve Çekiç",
                    "Su Verme",
                    "Usta Bileme",
                    "Jilet Keskinlik"
                ],
                "paragraph_number": 5,
                "duration": "30–40 saniye"
            }
        ]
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
      <div id="moviepy-nav-tabs" class="flex items-center space-x-2 bg-zinc-900/90 p-1 rounded-xl border border-zinc-800">
        <button id="tab-btn-ideas" onclick="switchTab('ideas')" class="px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 bg-rose-600 text-white shadow">
          <i class="fa-solid fa-fire"></i>
          <span>1. Fikirler & Kanca Fabrikası</span>
        </button>
        <button id="tab-btn-script" onclick="switchTab('script')" class="px-4 py-2 rounded-lg text-xs font-bold transition flex items-center gap-2 text-zinc-400 hover:text-white">
          <i class="fa-solid fa-clapperboard"></i>
          <span>2. Senaryo & Fooocus Üretim Odası</span>
        </button>
      </div>
      <div id="openmontage-nav-tabs" class="hidden items-center space-x-2 bg-zinc-900/90 p-1 rounded-xl border border-zinc-800">
        <div class="px-4 py-2 rounded-lg text-xs font-bold flex items-center gap-2 bg-gradient-to-r from-cyan-600 to-blue-600 text-white shadow">
          <i class="fa-solid fa-gem text-cyan-200"></i>
          <span>5 Aşamalı Storyboard Konu Fabrikası</span>
        </div>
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
      <i id="banner-icon" class="fa-solid fa-circle-info text-amber-400"></i>
      <span id="banner-text"><strong>Hızlı Rehber:</strong> 1. Fikrini seçip senaryoyu yazdırın ➔ 2. Senaryoyu MPT'nin "Video Senaryosu"na, Fooocus promptlarını da "Video Anahtar Kelimeleri"ne yapıştırın!</span>
    </div>
  </div>

  <!-- Main Content Container -->
  <main class="flex-1 max-w-7xl w-full mx-auto px-4 py-6 space-y-6">

    <!-- Video Engine Selector (MoviePy vs OpenMontage) -->
    <div class="glass-panel rounded-2xl p-4 shadow-2xl border border-zinc-700/80 bg-gradient-to-r from-zinc-950 via-zinc-900/90 to-zinc-950 flex flex-col md:flex-row items-start md:items-center justify-between gap-3">
      <div class="flex items-center gap-3">
        <div id="engine-icon-badge" class="w-11 h-11 rounded-xl bg-gradient-to-br from-cyan-600 to-blue-600 flex items-center justify-center text-white shadow-lg shadow-cyan-950/40 shrink-0">
          <i id="engine-icon-i" class="fa-solid fa-gem text-lg"></i>
        </div>
        <div>
          <div class="flex items-center gap-2">
            <span class="text-[10px] font-extrabold uppercase tracking-wider text-zinc-400">Video Kurgu Motoru:</span>
            <span id="engine-status-pill" class="text-[10px] px-2.5 py-0.5 rounded-full bg-cyan-950 text-cyan-300 border border-cyan-800 font-bold">💎 OpenMontage Storyboard Modu</span>
          </div>
          <p id="engine-desc-text" class="text-xs text-zinc-300 font-medium mt-0.5">30–40 saniyelik 5 aşamalı yapılandırılmış Video Konusu ve Özel Senaryo Gereksinimleri üretir. MPT Akıllı Sahne Planı için doğrudan kopyalanabilir.</p>
        </div>
      </div>

      <div class="inline-flex p-1 bg-zinc-900 border border-zinc-700/80 rounded-xl shadow shrink-0">
        <button id="engine-btn-moviepy" onclick="switchEngine('moviepy')" 
                class="px-4 py-2 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white">
          <i class="fa-solid fa-film text-rose-500"></i>
          <span>🎬 MoviePy Modu</span>
        </button>
        <button id="engine-btn-openmontage" onclick="switchEngine('openmontage')" 
                class="px-4 py-2 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-cyan-600 to-blue-600 text-white shadow-md">
          <i class="fa-solid fa-gem text-cyan-200"></i>
          <span>💎 OpenMontage Modu</span>
        </button>
      </div>
    </div>

    <!-- MOVIEPY STUDIO CONTAINER -->
    <div id="view-moviepy-container" class="space-y-6 hidden">

      <!-- Global Niche Switcher -->
      <div class="glass-panel rounded-2xl p-4 shadow-xl flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 border border-zinc-800/80">
      <div class="flex flex-wrap items-center gap-2.5">
        <span class="text-xs font-bold uppercase tracking-wider text-zinc-400 flex items-center gap-1.5">
          <i class="fa-solid fa-layer-group text-rose-500"></i> Kanal Nişi:
        </span>
        <div class="inline-flex p-1 bg-zinc-900 border border-zinc-700/60 rounded-xl">
          <button id="niche-btn-tarih" onclick="selectNiche('tarih')" 
                  class="px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-rose-600 to-amber-600 text-white shadow">
            <span>🏛️ Karanlık Tarih</span>
          </button>
          <button id="niche-btn-korku" onclick="selectNiche('korku')" 
                  class="px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white">
            <span>💀 Korku & Paranormal</span>
          </button>
          <button id="niche-btn-arac" onclick="selectNiche('arac')" 
                  class="px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white">
            <span>🏎️ Lüks Araç & Kaplama (CarTok)</span>
          </button>
        </div>
      </div>
      <div id="niche-badge" class="text-xs px-3 py-1 rounded-full bg-rose-950/60 border border-rose-800/60 text-rose-300 font-semibold flex items-center gap-1.5">
        <span class="w-2 h-2 rounded-full bg-rose-500"></span>
        <span>🏛️ Tarihsel Kaos Modu Aktif</span>
      </div>
    </div>

    <!-- TAB 1: IDEAS & HOOK FACTORY (EXPANDED WIDE LAYOUT) -->
    <div id="view-ideas" class="space-y-6">

      <!-- Category & Custom Topic Bar -->
      <div class="glass-panel rounded-2xl p-6 shadow-xl space-y-4">

        <div class="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-zinc-800/80 pb-4">
          <div>
            <h2 id="niche-heading" class="text-base font-bold text-white flex items-center gap-2">
              <i class="fa-solid fa-compass text-rose-500"></i>
              <span>Tarih Nişini ve Kategorisini Seçin</span>
            </h2>
            <p id="niche-subheading" class="text-xs text-zinc-400">Her kategori izleyicilerin psikolojik merak dürtüsünü tetikleyecek şekilde eğitilmiştir.</p>
          </div>

          <button id="btn-generate-ideas" onclick="generateIdeas()" 
                  class="py-3 px-6 bg-gradient-to-r from-rose-600 via-red-600 to-amber-600 hover:from-rose-500 hover:to-amber-500 text-white font-extrabold rounded-xl text-sm shadow-xl shadow-rose-950/50 flex items-center justify-center gap-2 transition transform hover:scale-[1.02] disabled:opacity-50">
            <i class="fa-solid fa-fire text-amber-300"></i>
            <span id="btn-generate-ideas-text">5 Viral Tarih Fikri Bul & Puanla</span>
          </button>
        </div>

        <!-- Dynamic Categories Container -->
        <div id="categories-container" class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 text-xs font-medium">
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

      <!-- Production Timing & Pacing Bar -->
      <div class="glass-panel rounded-2xl p-5 shadow-xl flex flex-col lg:flex-row items-stretch lg:items-center justify-between gap-4 border border-zinc-800/80 bg-zinc-950/60">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-gradient-to-br from-indigo-600 to-purple-600 flex items-center justify-center text-white text-lg shadow-md shrink-0">
            <i class="fa-solid fa-stopwatch-20"></i>
          </div>
          <div>
            <h3 class="text-sm font-extrabold text-white flex items-center gap-2">
              <span>Shorts Süre & Sahne Ritmi Ayarı</span>
              <span class="text-[10px] bg-emerald-950/80 text-emerald-400 border border-emerald-800/50 px-2 py-0.5 rounded-full font-bold">Algoritma Kilidi</span>
            </h3>
            <p class="text-xs text-zinc-400">Videonun toplam süresini ve görsellerin ekranda kaçar saniye kalacağını belirleyin.</p>
          </div>
        </div>

        <div class="flex flex-wrap items-center gap-3 text-xs">
          <!-- Video Duration -->
          <div class="space-y-1">
            <label class="font-bold text-zinc-300 block text-[11px] flex items-center gap-1">
              <i class="fa-regular fa-clock text-amber-400"></i> Hedef Video Süresi:
            </label>
            <select id="video-duration" onchange="updatePacingCalculation()" class="bg-zinc-900 border border-zinc-700 text-white rounded-xl px-3 py-2 text-xs focus:outline-none focus:border-rose-500 font-bold">
              <option value="30">30 Saniye (Vurucu & Hızlı Shorts - ~55 kelime)</option>
              <option value="45" selected>45 Saniye (İdeal Shorts - Tavsiye Edilen - ~80-85 kelime)</option>
              <option value="60">60 Saniye (Maksimum Süre & Detaylı - ~110 kelime)</option>
            </select>
          </div>

          <!-- Clip Pace -->
          <div class="space-y-1">
            <label class="font-bold text-zinc-300 block text-[11px] flex items-center gap-1">
              <i class="fa-solid fa-bolt text-rose-400"></i> Görsel Değişim Sıklığı:
            </label>
            <select id="clip-pace" onchange="updatePacingCalculation()" class="bg-zinc-900 border border-zinc-700 text-white rounded-xl px-3 py-2 text-xs focus:outline-none focus:border-rose-500 font-bold">
              <option value="3">3 sn (Hızlı / TikTok Dinamik Ritmi)</option>
              <option value="4" selected>4 sn (İdeal Shorts - En Yüksek İzlenme)</option>
              <option value="5">5 sn (Dengeli / Sinematik Belgesel)</option>
            </select>
          </div>

          <!-- Real-time badge -->
          <div class="pt-3 lg:pt-4">
            <div id="pacing-calc-badge" class="px-3.5 py-2 rounded-xl bg-purple-950/40 border border-purple-800/40 text-purple-300 font-extrabold flex items-center gap-2 shadow text-xs">
              <i class="fa-solid fa-calculator text-purple-400"></i>
              <span id="pacing-calc-text">45 sn video ÷ 4 sn = 11 Sahne & Fooocus Görseli</span>
            </div>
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
              Yukarıdaki niş ve kategorilerden birini seçin ve <strong>"Viral Fikir Bul & Puanla"</strong> butonuna basın. Yapay zeka her fikri kendi içinde puanlayarak getirecektir.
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

              <!-- Important Callout with Sync Advice -->
              <div class="p-3.5 bg-rose-950/30 border border-rose-800/50 rounded-xl text-xs text-rose-200/95 space-y-1.5 shadow">
                <div class="flex items-center gap-2 font-bold text-amber-300">
                  <i class="fa-solid fa-triangle-exclamation text-amber-400"></i>
                  <span>Önemli MoneyPrinterTurbo Senkronizasyonu:</span>
                </div>
                <p id="mpt-sync-desc" class="text-[11px] text-zinc-300 leading-relaxed">
                  Kanal Stüdyosu bu senaryoyu <strong>4 saniyelik görsel temposuna</strong> göre sahnelere böldü.
                  MoneyPrinter WebUI'da orta paneldeki <strong>"Klip Süresi" (Clip Duration)</strong> ayarını da mutlaka <strong>4 saniye</strong> seçin; böylece her görsel tam zamanında değişir!
                </p>
                <div class="pt-1 text-[11px] text-rose-300 font-semibold flex items-center gap-1.5">
                  <i class="fa-solid fa-circle-arrow-down text-rose-400"></i>
                  <span>Promptları kopyalayıp MoneyPrinter sol paneldeki <strong>"Fooocus Sahne Promptları"</strong> kutusuna yapıştırın.</span>
                </div>
              </div>

              <!-- Scenes Container -->
              <div id="scenes-container" class="space-y-2.5 max-h-[460px] overflow-y-auto pr-1 custom-scrollbar"></div>
            </div>
          </div>

        </div>

      </div>

    </div>

    <!-- TAB 3: CARTOK LUXURY WRAP STUDIO & PROMPT FACTORY -->
    <div id="view-car-studio" class="hidden space-y-6">

      <!-- Hero Header Banner -->
      <div class="glass-panel rounded-2xl p-6 shadow-xl border border-zinc-800/80 bg-gradient-to-r from-zinc-950 via-zinc-900/90 to-zinc-950 flex flex-col md:flex-row items-start md:items-center justify-between gap-4">
        <div>
          <div class="flex items-center gap-2 mb-1">
            <span class="text-xs px-2.5 py-0.5 rounded-full bg-amber-950/80 border border-amber-800/60 text-amber-300 font-extrabold uppercase tracking-wider">
              🏎️ CarTok Viral Studio
            </span>
            <span class="text-xs px-2.5 py-0.5 rounded-full bg-zinc-800 text-zinc-400 font-bold">
              Kling AI • Sora • Runway Gen-3 Uyumlu
            </span>
          </div>
          <h2 class="text-lg font-extrabold text-white flex items-center gap-2">
            Lüks Araç & Özel Kaplama (CarTok) Fabrikası
          </h2>
          <p class="text-xs text-zinc-400 mt-0.5">
            Aracını seç, egzotik kaplama materyalini belirle, 7 sinematik moddan birine tıkla. Tüm plakalara <strong>"CHWILI"</strong> otomatik mühürlenir!
          </p>
        </div>

        <button onclick="document.getElementById('car-ai-generator-box').scrollIntoView({behavior: 'smooth'})"
                class="px-4 py-2.5 bg-gradient-to-r from-purple-600 via-indigo-600 to-amber-600 hover:from-purple-500 hover:to-amber-500 text-white text-xs font-black rounded-xl shadow-xl shadow-purple-950/40 flex items-center gap-2 transition transform hover:scale-[1.02]">
          <i class="fa-solid fa-wand-magic-sparkles text-amber-300"></i>
          <span>Yapay Zekaya Yeni Mod Yazdır</span>
        </button>
      </div>

      <!-- 2-Column Studio Desk -->
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">

        <!-- Left Column: Pickers (5 cols) -->
        <div class="lg:col-span-5 space-y-5">

          <!-- 1. Vehicle Picker Card -->
          <div class="glass-panel rounded-2xl p-5 space-y-3">
            <div class="flex items-center justify-between border-b border-zinc-800 pb-2.5">
              <div class="flex items-center gap-1.5">
                <h3 class="text-xs font-extrabold text-white uppercase tracking-wider flex items-center gap-1.5">
                  <i class="fa-solid fa-car-side text-rose-500"></i>
                  1. Lüks Araç Seçimi
                </h3>
                <button onclick="toggleAiVehiclesPanel()" title="ChatGPT ile araçları yenile veya yeni araçlar üret"
                        class="text-[10px] px-2 py-0.5 rounded-md bg-purple-950/80 hover:bg-purple-900 border border-purple-700/60 text-purple-300 font-bold flex items-center gap-1 transition">
                  <i class="fa-solid fa-wand-magic-sparkles text-amber-300"></i> AI ile Değiştir
                </button>
                <button onclick="resetCarVehicles()" title="Varsayılan araç listesine sıfırla"
                        class="text-[10px] px-1.5 py-0.5 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-400 hover:text-white transition">
                  <i class="fa-solid fa-rotate-left"></i>
                </button>
              </div>
              <span id="selected-car-badge" class="text-[11px] font-bold text-amber-300 bg-amber-950/40 border border-amber-800/50 px-2.5 py-0.5 rounded-lg truncate max-w-[150px]">
                Audi RS7 Sportback
              </span>
            </div>

            <!-- AI Vehicles Generator Drawer (Collapsible) -->
            <div id="ai-vehicles-panel" class="hidden p-3 rounded-xl bg-purple-950/30 border border-purple-800/50 space-y-2.5">
              <div class="flex items-center justify-between text-xs font-bold text-purple-200">
                <span>🤖 ChatGPT ile Yeni Araçlar Öner:</span>
                <button onclick="toggleAiVehiclesPanel()" class="text-zinc-400 hover:text-white text-sm"><i class="fa-solid fa-xmark"></i></button>
              </div>
              <div class="flex flex-wrap gap-1">
                <button onclick="quickGenerateVehicles('JDM & Drift Canavarları')" class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300">🏁 JDM & Drift</button>
                <button onclick="quickGenerateVehicles('Hiper Otomobiller (Koenigsegg, Bugatti, Pagani)')" class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300">⚡ Hiper Otomobiller</button>
                <button onclick="quickGenerateVehicles('Klasik Vintage & Muscle Cars')" class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300">👑 Klasik & Muscle</button>
                <button onclick="quickGenerateVehicles('Ultra Lüks SUV & 4x4')" class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300">🚙 Lüks SUV</button>
                <button onclick="quickGenerateVehicles('İtalyan Egzotikleri (Ferrari, Lamborghini)')" class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300">🐎 İtalyan Egzotik</button>
              </div>
              <div class="flex gap-1.5">
                <input id="ai-vehicles-theme" type="text" onkeydown="if(event.key==='Enter') generateAiVehicles()" placeholder="Veya özel bir araç teması yazın..." 
                       class="flex-1 bg-zinc-900 border border-zinc-700 rounded-lg px-2.5 py-1.5 text-xs text-white placeholder-zinc-500 focus:outline-none focus:border-purple-500">
                <button id="btn-ai-generate-vehicles" onclick="generateAiVehicles()" 
                        class="px-3 py-1.5 bg-purple-600 hover:bg-purple-500 text-white rounded-lg text-xs font-bold transition shrink-0 flex items-center gap-1.5">
                  <i class="fa-solid fa-bolt text-amber-300"></i><span>Üret</span>
                </button>
              </div>
            </div>

            <div id="car-vehicles-container" class="grid grid-cols-2 gap-2 text-xs">
              <!-- Rendered dynamically -->
            </div>

            <!-- Custom Vehicle Input with Add Button -->
            <div class="pt-1 flex gap-2">
              <div class="relative flex-1">
                <i class="fa-solid fa-pen-nib absolute left-3 top-2.5 text-zinc-500 text-xs"></i>
                <input id="custom-car-vehicle" type="text" onkeydown="if(event.key==='Enter') addNewVehicleFromInput()" oninput="setCustomVehicle(this.value)" placeholder="Veya özel model yazın (Örn: Aston Martin DBS)..."
                       class="w-full bg-zinc-900 border border-zinc-800 rounded-xl pl-9 pr-3 py-2 text-xs text-white placeholder-zinc-500 focus:outline-none focus:border-rose-500 transition">
              </div>
              <button onclick="addNewVehicleFromInput()" title="Bu aracı listeye kalıcı ekle"
                      class="px-3 py-2 bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 rounded-xl text-xs font-bold text-zinc-300 hover:text-white transition shrink-0 flex items-center gap-1">
                <i class="fa-solid fa-plus text-rose-400"></i><span>Ekle</span>
              </button>
            </div>
          </div>

          <!-- 2. Material Picker Card -->
          <div class="glass-panel rounded-2xl p-5 space-y-3">
            <div class="flex items-center justify-between border-b border-zinc-800 pb-2.5">
              <div class="flex items-center gap-1.5">
                <h3 class="text-xs font-extrabold text-white uppercase tracking-wider flex items-center gap-1.5">
                  <i class="fa-solid fa-gem text-purple-400"></i>
                  2. Kaplama & Materyal Seçimi
                </h3>
                <button onclick="toggleAiMaterialsPanel()" title="ChatGPT ile yeni kaplama materyalleri üret"
                        class="text-[10px] px-2 py-0.5 rounded-md bg-purple-950/80 hover:bg-purple-900 border border-purple-700/60 text-purple-300 font-bold flex items-center gap-1 transition">
                  <i class="fa-solid fa-wand-magic-sparkles text-amber-300"></i> AI ile Değiştir
                </button>
                <button onclick="resetCarMaterials()" title="Varsayılan materyallere sıfırla"
                        class="text-[10px] px-1.5 py-0.5 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-400 hover:text-white transition">
                  <i class="fa-solid fa-rotate-left"></i>
                </button>
              </div>
              <span id="selected-material-badge" class="text-[11px] font-bold text-purple-300 bg-purple-950/40 border border-purple-800/50 px-2.5 py-0.5 rounded-lg truncate max-w-[150px]">
                Ham Ametist Kristalleri
              </span>
            </div>

            <!-- AI Materials Generator Drawer (Collapsible) -->
            <div id="ai-materials-panel" class="hidden p-3 rounded-xl bg-purple-950/30 border border-purple-800/50 space-y-2.5">
              <div class="flex items-center justify-between text-xs font-bold text-purple-200">
                <span>🤖 ChatGPT ile Yeni Kaplama Grupları Üret:</span>
                <button onclick="toggleAiMaterialsPanel()" class="text-zinc-400 hover:text-white text-sm"><i class="fa-solid fa-xmark"></i></button>
              </div>
              <div class="flex flex-wrap gap-1">
                <button onclick="quickGenerateMaterials('Cyberpunk & Fütüristik Neon Işıltılı')" class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300">⚡ Cyberpunk & Neon</button>
                <button onclick="quickGenerateMaterials('Mistik Kristaller & Doğaüstü Mineraller')" class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300">🔮 Mistik Kristal</button>
                <button onclick="quickGenerateMaterials('24K Altın, Elmas & Kraliyet Mücevherleri')" class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300">👑 Kraliyet & Altın</button>
                <button onclick="quickGenerateMaterials('Karanlık Gotik, Obsidyen & Akkor Magma')" class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300">💀 Gotik & Magma</button>
                <button onclick="quickGenerateMaterials('Egzotik Deri, Alcantara & Dövme Karbon')" class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300">🧵 Egzotik Deri</button>
              </div>
              <div class="flex gap-1.5">
                <input id="ai-materials-theme" type="text" onkeydown="if(event.key==='Enter') generateAiMaterials()" placeholder="Veya özel bir kaplama teması yazın..." 
                       class="flex-1 bg-zinc-900 border border-zinc-700 rounded-lg px-2.5 py-1.5 text-xs text-white placeholder-zinc-500 focus:outline-none focus:border-purple-500">
                <button id="btn-ai-generate-materials" onclick="generateAiMaterials()" 
                        class="px-3 py-1.5 bg-purple-600 hover:bg-purple-500 text-white rounded-lg text-xs font-bold transition shrink-0 flex items-center gap-1.5">
                  <i class="fa-solid fa-bolt text-amber-300"></i><span>Üret</span>
                </button>
              </div>
            </div>

            <div id="car-materials-container" class="space-y-3 text-xs">
              <!-- Rendered dynamically grouped by category -->
            </div>

            <!-- Custom Material Input with Add Button -->
            <div class="pt-1 flex gap-2">
              <div class="relative flex-1">
                <i class="fa-solid fa-palette absolute left-3 top-2.5 text-zinc-500 text-xs"></i>
                <input id="custom-car-material" type="text" onkeydown="if(event.key==='Enter') addNewMaterialFromInput()" oninput="setCustomMaterial(this.value)" placeholder="Veya özel materyal yazın (Örn: Kırmızı Yakut Kristalleri)..."
                       class="w-full bg-zinc-900 border border-zinc-800 rounded-xl pl-9 pr-3 py-2 text-xs text-white placeholder-zinc-500 focus:outline-none focus:border-purple-500 transition">
              </div>
              <button onclick="addNewMaterialFromInput()" title="Bu materyali listeye kalıcı ekle"
                      class="px-3 py-2 bg-zinc-800 hover:bg-zinc-700 border border-zinc-700 rounded-xl text-xs font-bold text-zinc-300 hover:text-white transition shrink-0 flex items-center gap-1">
                <i class="fa-solid fa-plus text-purple-400"></i><span>Ekle</span>
              </button>
            </div>
          </div>

          <!-- 3. Modes Picker Card -->
          <div class="glass-panel rounded-2xl p-5 space-y-3">
            <div class="flex items-center justify-between border-b border-zinc-800 pb-2.5">
              <div class="flex items-center gap-1.5">
                <h3 class="text-xs font-extrabold text-white uppercase tracking-wider flex items-center gap-1.5">
                  <i class="fa-solid fa-clapperboard text-emerald-400"></i>
                  3. Sinematik Sahne Modları
                </h3>
                <button onclick="resetCarModes()" title="Tüm modları varsayılan 7 orijinal moda sıfırla"
                        class="text-[10px] px-1.5 py-0.5 rounded-md bg-zinc-800 hover:bg-zinc-700 text-zinc-400 hover:text-white transition flex items-center gap-1">
                  <i class="fa-solid fa-rotate-left"></i> Sıfırla
                </button>
              </div>
              <span id="modes-count-badge" class="text-[11px] font-bold text-emerald-300 bg-emerald-950/40 border border-emerald-800/50 px-2 py-0.5 rounded-lg">
                7 Hazır Mod
              </span>
            </div>

            <div id="car-modes-container" class="space-y-2 max-h-[380px] overflow-y-auto pr-1 custom-scrollbar">
              <!-- Rendered dynamically -->
            </div>
          </div>

          <!-- 4. AI Mode Studio (Modifier & Generator) (Codex Bridge) -->
          <div id="car-ai-generator-box" class="glass-panel rounded-2xl p-5 space-y-3.5 border border-purple-800/60 bg-gradient-to-br from-purple-950/20 via-zinc-900/90 to-zinc-950 shadow-xl">
            <div class="flex items-center justify-between">
              <h3 class="text-xs font-extrabold text-white uppercase tracking-wider flex items-center gap-2">
                <i class="fa-solid fa-brain text-purple-400"></i>
                🤖 Yapay Zeka Mod Stüdyosu
              </h3>
              <span class="text-[10px] bg-purple-950 text-purple-300 border border-purple-800/60 px-2 py-0.5 rounded-full font-bold">Codex 8765</span>
            </div>

            <!-- Tab Switcher: Edit vs New -->
            <div class="flex rounded-xl bg-zinc-900/90 p-1 border border-zinc-800">
              <button id="btn-tab-edit-mode" onclick="switchCarModeAiTab('edit')"
                      class="flex-1 py-1.5 rounded-lg text-xs font-bold transition flex items-center justify-center gap-1.5 bg-purple-600 text-white shadow">
                <i class="fa-solid fa-wand-magic-sparkles text-amber-300"></i>
                <span>Seçili Modu AI ile Düzenle</span>
              </button>
              <button id="btn-tab-new-mode" onclick="switchCarModeAiTab('new')"
                      class="flex-1 py-1.5 rounded-lg text-xs font-bold transition flex items-center justify-center gap-1.5 text-zinc-400 hover:text-white">
                <i class="fa-solid fa-plus text-purple-400"></i>
                <span>Sıfırdan Yeni Mod</span>
              </button>
            </div>

            <!-- TAB 1: Edit Current Mode with AI -->
            <div id="panel-ai-edit-mode" class="space-y-2.5">
              <div class="flex items-center justify-between text-xs bg-zinc-900/80 px-2.5 py-1.5 rounded-lg border border-zinc-800">
                <span class="text-zinc-400">Düzenlenen:</span>
                <span id="ai-edit-mode-target-title" class="font-extrabold text-amber-300 truncate max-w-[200px]">
                  Mod 1: Karanlık Showroom & Mimari Tavan
                </span>
              </div>

              <!-- Quick Tweak Suggestion Chips -->
              <div class="flex flex-wrap gap-1">
                <button onclick="quickTweakMode('Zemini ıslak yağmurlu yap, su birikintileri ve yansımalar ekle')" 
                        class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300 transition">🌧️ Islak & Yağmur</button>
                <button onclick="quickTweakMode('Işıkları fütüristik mor ve neon mavi yap, cyberpunk lazer çizgileri ekle')" 
                        class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300 transition">⚡ Neon Cyberpunk</button>
                <button onclick="quickTweakMode('Agresif drift sahnesi ve lastik dumanı bulutu ekle, kamera açısını hızlandır')" 
                        class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300 transition">🏁 Drift & Lastik Dumanı</button>
                <button onclick="quickTweakMode('Egzozdan alevli backfire patlamaları çıksın ve motor sesi çok vahşi olsun')" 
                        class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300 transition">🔥 Alevli Egzoz</button>
                <button onclick="quickTweakMode('Mekanı karlı ve buzlu bir dağ geçidine uyarla, kar taneleri uçuşsun')" 
                        class="text-[10px] px-2 py-0.5 bg-zinc-900 hover:bg-purple-900/60 border border-purple-700/40 rounded-lg text-purple-300 transition">❄️ Kar & Buz</button>
              </div>

              <textarea id="car-ai-edit-instruction" rows="3" placeholder="Bu modda neyi değiştirmek veya eklemek istiyorsunuz? (Örn: Işıklar kırmızı olsun, zemin ıslak mermer olsun, egzoz sesi daha tok ve vahşi olsun...)"
                        class="w-full bg-zinc-900/90 border border-zinc-700/80 rounded-xl p-3 text-xs text-white placeholder-zinc-500 focus:outline-none focus:border-purple-500 transition custom-scrollbar"></textarea>

              <button id="btn-modify-car-mode" onclick="modifyCurrentCarMode()"
                      class="w-full py-2.5 bg-gradient-to-r from-purple-600 via-indigo-600 to-amber-600 hover:from-purple-500 hover:to-amber-500 text-white text-xs font-extrabold rounded-xl shadow-lg transition flex items-center justify-center gap-2 disabled:opacity-50">
                <i class="fa-solid fa-wand-magic-sparkles text-amber-300"></i>
                <span>ChatGPT ile Bu Modu Güncelle</span>
              </button>
            </div>

            <!-- TAB 2: Create Brand New Mode from Scratch -->
            <div id="panel-ai-new-mode" class="hidden space-y-2.5">
              <p class="text-xs text-zinc-400 leading-relaxed">
                Aklınıza gelen yepyeni bir ortam veya atmosfer fikrini yazın. ChatGPT sizin için 7 sahneli ve <strong>"CHWILI"</strong> plakalı yeni bir mod üretsin:
              </p>

              <textarea id="car-ai-idea" rows="3" placeholder="Örn: Antik Mısır piramitleri önünde şiddetli bir kum fırtınasında altın sarısı kum tepeleri ve fırtına aydınlatması..."
                        class="w-full bg-zinc-900/90 border border-zinc-700/80 rounded-xl p-3 text-xs text-white placeholder-zinc-500 focus:outline-none focus:border-purple-500 transition custom-scrollbar"></textarea>

              <button id="btn-generate-car-mode" onclick="generateNewCarMode()"
                      class="w-full py-2.5 bg-gradient-to-r from-purple-600 via-indigo-600 to-amber-600 hover:from-purple-500 hover:to-amber-500 text-white text-xs font-extrabold rounded-xl shadow-lg transition flex items-center justify-center gap-2 disabled:opacity-50">
                <i class="fa-solid fa-plus text-amber-300"></i>
                <span>ChatGPT ile 7 Sahneli Yeni Mod Üret</span>
              </button>
            </div>
          </div>

        </div>

        <!-- Right Column: Final Prompt Preview & Viral Captions (7 cols) -->
        <div class="lg:col-span-7 space-y-4">

          <div class="glass-panel rounded-2xl p-5 shadow-2xl border border-zinc-800/90 space-y-4">
            
            <!-- Output Header Bar -->
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-zinc-800 pb-3">
              <div>
                <span class="text-[10px] font-extrabold text-amber-400 uppercase tracking-wider block">Oluşturulan Nihai Prompt:</span>
                <h3 id="preview-mode-title" class="text-base font-extrabold text-white">Mod 1: Karanlık Showroom & Mimari Tavan</h3>
              </div>

              <div class="flex items-center gap-2">
                <button onclick="toggleManualPromptEdit()" id="btn-manual-edit-toggle" title="Prompt şablonunu elle manuel düzenle"
                        class="px-3 py-2 bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white font-bold text-xs rounded-xl border border-zinc-700 flex items-center gap-1.5 transition">
                  <i class="fa-solid fa-pen"></i>
                  <span id="btn-manual-edit-label">Elle Düzenle</span>
                </button>
                <button onclick="copyCarPrompt()" 
                        class="px-5 py-2 bg-gradient-to-r from-emerald-600 to-teal-600 hover:from-emerald-500 hover:to-teal-500 text-white font-extrabold text-xs rounded-xl shadow-lg shadow-emerald-950/50 flex items-center justify-center gap-2 transition transform hover:scale-[1.02] active:scale-95 shrink-0">
                  <i class="fa-solid fa-copy"></i>
                  <span>Tüm Promptu Kopyala</span>
                </button>
              </div>
            </div>

            <!-- Badges Summary -->
            <div class="flex flex-wrap items-center gap-2 text-xs">
              <span id="badge-car-name" class="px-2.5 py-1 rounded-lg bg-zinc-900 border border-zinc-800 text-zinc-300 font-bold flex items-center gap-1.5">
                <i class="fa-solid fa-car text-rose-400"></i> <span>Audi RS7 Sportback</span>
              </span>
              <span id="badge-material-name" class="px-2.5 py-1 rounded-lg bg-zinc-900 border border-zinc-800 text-zinc-300 font-bold flex items-center gap-1.5">
                <i class="fa-solid fa-gem text-purple-400"></i> <span>Ham Ametist Kristalleri</span>
              </span>
              <span class="px-2.5 py-1 rounded-lg bg-amber-950/60 border border-amber-800/60 text-amber-300 font-bold flex items-center gap-1.5">
                <i class="fa-solid fa-id-card"></i> <span>Plaka: CHWILI</span>
              </span>
              <span class="px-2.5 py-1 rounded-lg bg-emerald-950/60 border border-emerald-800/60 text-emerald-300 font-bold flex items-center gap-1.5">
                <i class="fa-solid fa-check"></i> <span>7/7 Sahne Tam</span>
              </span>
            </div>

            <!-- Prompt Code Box (Read-only view) -->
            <div id="car-prompt-view-container" class="relative">
              <pre id="car-prompt-text" class="p-4 bg-zinc-950/90 border border-zinc-800 rounded-xl text-xs text-zinc-200 leading-relaxed max-h-[460px] overflow-y-auto custom-scrollbar font-mono whitespace-pre-wrap select-all"></pre>
            </div>

            <!-- Prompt Manual Edit Box (Hidden by default) -->
            <div id="car-prompt-edit-container" class="hidden space-y-2">
              <div class="flex items-center justify-between text-xs text-amber-300 font-bold bg-amber-950/30 p-2 rounded-lg border border-amber-800/50">
                <span class="flex items-center gap-1.5"><i class="fa-solid fa-pen-to-square"></i> Şablonu Elle Düzenliyorsunuz ([ARAÇ] ve [MATERYAL] etiketlerini koruyun):</span>
                <div class="flex gap-2">
                  <button onclick="saveManualPromptEdit()" class="px-3 py-1 bg-emerald-600 hover:bg-emerald-500 text-white rounded-lg text-xs font-bold transition">💾 Değişiklikleri Kaydet</button>
                  <button onclick="cancelManualPromptEdit()" class="px-2.5 py-1 bg-zinc-800 hover:bg-zinc-700 text-zinc-400 hover:text-white rounded-lg text-xs transition">Vazgeç</button>
                </div>
              </div>
              <textarea id="car-prompt-edit-textarea" rows="22"
                        class="w-full bg-zinc-950 border border-amber-500/60 rounded-xl p-4 text-xs font-mono text-zinc-200 leading-relaxed focus:outline-none focus:border-amber-400 transition custom-scrollbar"></textarea>
            </div>

            <!-- Helper Box -->
            <div class="p-3 bg-zinc-900/80 border border-zinc-800 rounded-xl text-[11px] text-zinc-400 flex items-start gap-2.5">
              <i class="fa-solid fa-circle-info text-amber-400 text-sm mt-0.5 shrink-0"></i>
              <p class="leading-relaxed">
                <strong>Nasıl Kullanılır?</strong> "Tüm Promptu Kopyala" butonuna basın ve doğrudan <strong>Kling AI (v1.5 / High Quality), Runway Gen-3 Alpha, Sora</strong> veya <strong>Luma Dream Machine</strong> prompt kutusuna yapıştırarak videonuzu 1080p/4K kalitesinde ürettirin.
              </p>
            </div>

          </div>

          <!-- Viral Title & Hashtag Generator (TR & EN) Card -->
          <div class="glass-panel rounded-2xl p-5 shadow-2xl border border-rose-900/40 bg-zinc-950/70 space-y-4">
            
            <!-- Card Header -->
            <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-3 border-b border-zinc-800 pb-3">
              <div>
                <div class="flex items-center gap-2">
                  <span class="px-2 py-0.5 rounded text-[10px] font-extrabold bg-gradient-to-r from-rose-500 to-amber-500 text-white uppercase tracking-wider">Chwili Spec</span>
                  <span class="text-xs font-bold text-rose-400">🔥 Viral Başlık & Etiket Fabrikası</span>
                </div>
                <p class="text-[11px] text-zinc-400 mt-0.5">Seçilen araba ve kaplamaya özel otomatik başlık, açıklama ve etiketler (TR & EN)</p>
              </div>

              <div class="flex items-center gap-2">
                <button onclick="generateAiCarCaptions()" id="btn-ai-captions"
                        class="px-3.5 py-1.5 bg-gradient-to-r from-rose-600 to-amber-600 hover:from-rose-500 hover:to-amber-500 text-white font-bold text-xs rounded-xl shadow-lg shadow-rose-950/40 flex items-center gap-1.5 transition transform hover:scale-[1.02] active:scale-95 shrink-0">
                  <i class="fa-solid fa-wand-magic-sparkles text-amber-200"></i>
                  <span id="btn-ai-captions-text">🤖 AI ile Yeni Başlıklar</span>
                </button>
              </div>
            </div>

            <!-- Two-Column Grid: TR & EN -->
            <div class="grid grid-cols-1 md:grid-cols-2 gap-4">
              
              <!-- 🇹🇷 Türkçe Paketi -->
              <div class="p-3.5 rounded-xl bg-zinc-900/70 border border-zinc-800/80 space-y-3 flex flex-col justify-between">
                <div class="space-y-2">
                  <div class="flex items-center justify-between">
                    <span class="text-xs font-extrabold text-zinc-200 flex items-center gap-1.5">
                      <span class="text-base">🇹🇷</span> Türkçe Başlık & Hook
                    </span>
                    <button onclick="copyCaptionOnly('tr')" title="Sadece başlık metnini kopyala"
                            class="text-[10px] px-2 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white border border-zinc-700 flex items-center gap-1 transition">
                      <i class="fa-solid fa-copy text-zinc-400"></i> Başlığı Kopyala
                    </button>
                  </div>
                  <textarea id="car-caption-tr" rows="4" readonly
                            class="w-full bg-zinc-950/80 border border-zinc-800 rounded-lg p-2.5 text-xs text-zinc-200 leading-relaxed font-sans resize-none focus:outline-none focus:border-rose-500/50 select-all"></textarea>
                  
                  <div class="flex items-center justify-between pt-1">
                    <span class="text-[11px] font-bold text-zinc-400 flex items-center gap-1">
                      <i class="fa-solid fa-hashtag text-rose-400"></i> Viral TR Etiketler
                    </span>
                    <button onclick="copyTagsOnly('tr')" title="Sadece etiketleri kopyala"
                            class="text-[10px] px-2 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white border border-zinc-700 flex items-center gap-1 transition">
                      <i class="fa-solid fa-copy text-zinc-400"></i> Etiketleri Kopyala
                    </button>
                  </div>
                  <div id="car-tags-tr" class="p-2 bg-zinc-950/80 border border-zinc-800 rounded-lg text-[11px] font-mono text-rose-300 leading-snug break-words select-all">
                    #chwilispec #cartok #araba #supercar #kesfet #fyp
                  </div>
                </div>

                <button onclick="copyFullPack('tr')"
                        class="w-full py-2 bg-gradient-to-r from-rose-700 to-rose-600 hover:from-rose-600 hover:to-rose-500 text-white font-extrabold text-xs rounded-xl shadow flex items-center justify-center gap-1.5 transition">
                  <i class="fa-solid fa-paper-plane text-rose-200"></i>
                  <span>🇹🇷 Türkçe Tümünü Kopyala (Başlık + Etiket)</span>
                </button>
              </div>

              <!-- 🇬🇧 İngilizce Paketi -->
              <div class="p-3.5 rounded-xl bg-zinc-900/70 border border-zinc-800/80 space-y-3 flex flex-col justify-between">
                <div class="space-y-2">
                  <div class="flex items-center justify-between">
                    <span class="text-xs font-extrabold text-zinc-200 flex items-center gap-1.5">
                      <span class="text-base">🇬🇧</span> English Caption & Hook
                    </span>
                    <button onclick="copyCaptionOnly('en')" title="Copy only caption text"
                            class="text-[10px] px-2 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white border border-zinc-700 flex items-center gap-1 transition">
                      <i class="fa-solid fa-copy text-zinc-400"></i> Copy Caption
                    </button>
                  </div>
                  <textarea id="car-caption-en" rows="4" readonly
                            class="w-full bg-zinc-950/80 border border-zinc-800 rounded-lg p-2.5 text-xs text-zinc-200 leading-relaxed font-sans resize-none focus:outline-none focus:border-amber-500/50 select-all"></textarea>
                  
                  <div class="flex items-center justify-between pt-1">
                    <span class="text-[11px] font-bold text-zinc-400 flex items-center gap-1">
                      <i class="fa-solid fa-hashtag text-amber-400"></i> Viral Global Tags
                    </span>
                    <button onclick="copyTagsOnly('en')" title="Copy only hashtags"
                            class="text-[10px] px-2 py-0.5 rounded bg-zinc-800 hover:bg-zinc-700 text-zinc-300 hover:text-white border border-zinc-700 flex items-center gap-1 transition">
                      <i class="fa-solid fa-copy text-zinc-400"></i> Copy Tags
                    </button>
                  </div>
                  <div id="car-tags-en" class="p-2 bg-zinc-950/80 border border-zinc-800 rounded-lg text-[11px] font-mono text-amber-300 leading-snug break-words select-all">
                    #chwilispec #cartok #supercar #hypercar #bespoke #fyp
                  </div>
                </div>

                <button onclick="copyFullPack('en')"
                        class="w-full py-2 bg-gradient-to-r from-amber-700 to-amber-600 hover:from-amber-600 hover:to-amber-500 text-white font-extrabold text-xs rounded-xl shadow flex items-center justify-center gap-1.5 transition">
                  <i class="fa-solid fa-paper-plane text-amber-200"></i>
                  <span>🇬🇧 English Copy All (Caption + Tags)</span>
                </button>
              </div>

            </div>

          </div>

        </div>

      </div>

    </div> <!-- END VIEW-CAR-STUDIO -->

  </div> <!-- END MOVIEPY STUDIO CONTAINER -->

  <!-- OPENMONTAGE STUDIO CONTAINER -->
  <div id="view-openmontage" class="space-y-6">

      <!-- OpenMontage Info Callout Banner -->
      <div class="grid grid-cols-1 md:grid-cols-3 gap-4">
        <div class="p-4 rounded-2xl bg-cyan-950/30 border border-cyan-800/40 flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-cyan-600/30 border border-cyan-500/40 flex items-center justify-center text-cyan-400 text-lg font-bold shrink-0">1</div>
          <div>
            <h4 class="text-xs font-bold text-cyan-300">5 Aşamalı Video Konusu</h4>
            <p class="text-[11px] text-zinc-400">Senaryo yerine doğrudan konuyu MPT'nin <strong>"Video Konusu"</strong> alanına yapıştırın.</p>
          </div>
        </div>

        <div class="p-4 rounded-2xl bg-teal-950/30 border border-teal-800/40 flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-teal-600/30 border border-teal-500/40 flex items-center justify-center text-teal-400 text-lg font-bold shrink-0">2</div>
          <div>
            <h4 class="text-xs font-bold text-teal-300">Özel Senaryo Gereksinimleri</h4>
            <p class="text-[11px] text-zinc-400">MPT'deki <strong>"Özel Senaryo Gereksinimleri"</strong> kutusuna yapıştırın.</p>
          </div>
        </div>

        <div class="p-4 rounded-2xl bg-blue-950/30 border border-blue-800/40 flex items-center gap-3">
          <div class="w-10 h-10 rounded-xl bg-blue-600/30 border border-blue-500/40 flex items-center justify-center text-blue-400 text-lg font-bold shrink-0">3</div>
          <div>
            <h4 class="text-xs font-bold text-blue-300">Paragraf Sayısı = 5</h4>
            <p class="text-[11px] text-zinc-400">MPT'de paragrafı <strong>5</strong> yapın ve <strong>"Akıllı Sahne Planı Oluştur"</strong>a basın.</p>
          </div>
        </div>
      </div>

      <!-- OpenMontage Niche Switcher -->
      <div class="glass-panel rounded-2xl p-4 shadow-xl flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 border border-zinc-800/80">
        <div class="flex flex-wrap items-center gap-2.5">
          <span class="text-xs font-bold uppercase tracking-wider text-zinc-400 flex items-center gap-1.5">
            <i class="fa-solid fa-layer-group text-cyan-400"></i> OpenMontage Nişi:
          </span>
          <div class="inline-flex p-1 bg-zinc-900 border border-zinc-700/60 rounded-xl">
            <button id="om-niche-btn-zanaat" onclick="selectOpenMontageNiche('zanaat')" 
                    class="px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-cyan-600 to-blue-600 text-white shadow">
              <span>🛠️ Zanaat & Restorasyon</span>
            </button>
            <button id="om-niche-btn-tarih" onclick="selectOpenMontageNiche('tarih')" 
                    class="px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white">
              <span>🏛️ Tarih & Keşif</span>
            </button>
            <button id="om-niche-btn-korku" onclick="selectOpenMontageNiche('korku')" 
                    class="px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white">
              <span>💀 Korku & Gizem</span>
            </button>
            <button id="om-niche-btn-arac" onclick="selectOpenMontageNiche('arac')" 
                    class="px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white">
              <span>🏎️ CarTok & Modifiye</span>
            </button>
          </div>
        </div>
        <div id="om-niche-badge" class="text-xs px-3 py-1 rounded-full bg-cyan-950/60 border border-cyan-800/60 text-cyan-300 font-semibold flex items-center gap-1.5">
          <span class="w-2 h-2 rounded-full bg-cyan-400"></span>
          <span>🛠️ Zanaat & Restorasyon Modu Aktif</span>
        </div>
      </div>

      <!-- Categories & Custom Topic Search Bar -->
      <div class="glass-panel rounded-2xl p-6 shadow-xl space-y-4">
        <div class="flex flex-col md:flex-row md:items-center justify-between gap-3 border-b border-zinc-800/80 pb-4">
          <div>
            <h2 id="om-niche-heading" class="text-base font-bold text-white flex items-center gap-2">
              <i class="fa-solid fa-compass text-cyan-400"></i>
              <span>Zanaat ve Restorasyon Kategorisini Seçin</span>
            </h2>
            <p id="om-niche-subheading" class="text-xs text-zinc-400">Her kategori 5 aşamalı, 2-4 kelimelik ekran başlıklı ve abone olma çağrılı konu şablonu üretir.</p>
          </div>

          <button id="btn-generate-om-topics" onclick="generateOpenMontageTopics()" 
                  class="py-3 px-6 bg-gradient-to-r from-cyan-600 via-teal-600 to-blue-600 hover:from-cyan-500 hover:to-blue-500 text-white font-extrabold rounded-xl text-sm shadow-xl shadow-cyan-950/50 flex items-center justify-center gap-2 transition transform hover:scale-[1.02] disabled:opacity-50">
            <i class="fa-solid fa-wand-magic-sparkles text-cyan-200"></i>
            <span id="btn-generate-om-topics-text">5 Aşamalı Video Konusu Üret</span>
          </button>
        </div>

        <!-- Dynamic OpenMontage Categories Container -->
        <div id="om-categories-container" class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-2.5 text-xs font-medium">
        </div>

        <!-- Custom Search Bar -->
        <div class="pt-1 flex items-center gap-3">
          <div class="relative flex-1">
            <i class="fa-solid fa-magnifying-glass absolute left-4 top-3.5 text-zinc-500 text-xs"></i>
            <input id="om-custom-topic" type="text" onkeydown="if(event.key==='Enter') generateOpenMontageTopics()"
                   placeholder="Özel bir konu araştırmak istiyorsanız yazın (Örn: Eski bir ahşap masanın yenilenmesi, Kahve yolculuğu)..." 
                   class="w-full bg-zinc-900/90 border border-zinc-800 rounded-xl pl-10 pr-4 py-3 text-sm text-white placeholder-zinc-500 focus:outline-none focus:border-cyan-500 transition">
          </div>
        </div>
      </div>

      <!-- Topics Section -->
      <div class="space-y-4">
        <div class="flex items-center justify-between">
          <div class="flex items-center gap-2">
            <h3 class="text-lg font-bold text-white flex items-center gap-2">
              <i class="fa-solid fa-list-check text-cyan-400"></i>
              <span>Yapılandırılmış Video Konuları (5 Alternatif)</span>
            </h3>
            <span id="om-topic-count-badge" class="text-xs px-2.5 py-0.5 rounded-full bg-cyan-950 text-cyan-300 border border-cyan-800/80 font-bold">5 Konu Hazır</span>
          </div>
          <span class="text-xs text-zinc-500">Paragraf: 5 • Süre: 30–40 sn • Ekran Başlıkları: 2-4 kelime</span>
        </div>

        <!-- Topics Container -->
        <div id="om-topics-container" class="space-y-5">
          <!-- Rendered dynamically -->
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
    let currentEngine = 'openmontage';
    let currentOmNiche = 'zanaat';
    let currentOmCategory = 'Ahşap Masa & Mobilya Restorasyonu';
    let currentOmLoadedTopics = [];

    function switchEngine(engine) {
      currentEngine = engine;
      const bMoviepy = document.getElementById('engine-btn-moviepy');
      const bOpenmontage = document.getElementById('engine-btn-openmontage');
      const vMoviepy = document.getElementById('view-moviepy-container');
      const vOpenmontage = document.getElementById('view-openmontage');
      const navMoviepy = document.getElementById('moviepy-nav-tabs');
      const navOpenmontage = document.getElementById('openmontage-nav-tabs');
      const badgeIcon = document.getElementById('engine-icon-badge');
      const badgeI = document.getElementById('engine-icon-i');
      const statusPill = document.getElementById('engine-status-pill');
      const descText = document.getElementById('engine-desc-text');
      const bannerText = document.getElementById('banner-text');

      if (engine === 'moviepy') {
        if (bMoviepy) bMoviepy.className = "px-4 py-2 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-rose-600 to-amber-600 text-white shadow-md";
        if (bOpenmontage) bOpenmontage.className = "px-4 py-2 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white";
        if (vMoviepy) vMoviepy.classList.remove('hidden');
        if (vOpenmontage) vOpenmontage.classList.add('hidden');
        if (navMoviepy) navMoviepy.classList.remove('hidden');
        if (navOpenmontage) navOpenmontage.classList.add('hidden');
        if (badgeIcon) badgeIcon.className = "w-11 h-11 rounded-xl bg-gradient-to-br from-rose-600 to-amber-600 flex items-center justify-center text-white shadow-lg shadow-rose-950/40 shrink-0";
        if (badgeI) badgeI.className = "fa-solid fa-film text-lg";
        if (statusPill) {
          statusPill.className = "text-[10px] px-2.5 py-0.5 rounded-full bg-rose-950 text-rose-300 border border-rose-800 font-bold";
          statusPill.innerText = "🎬 MoviePy Klasik Modu";
        }
        if (descText) descText.innerText = "Shorts için tam seslendirme senaryosu ve RTX 4050 sahne promptları üretir.";
        if (bannerText) bannerText.innerHTML = "<strong>Hızlı Rehber:</strong> 1. Fikrini seçip senaryoyu yazdırın ➔ 2. Senaryoyu MPT'nin 'Video Senaryosu'na, Fooocus promptlarını da 'Video Anahtar Kelimeleri'ne yapıştırın!";
      } else {
        if (bOpenmontage) bOpenmontage.className = "px-4 py-2 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-cyan-600 to-blue-600 text-white shadow-md";
        if (bMoviepy) bMoviepy.className = "px-4 py-2 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white";
        if (vMoviepy) vMoviepy.classList.add('hidden');
        if (vOpenmontage) vOpenmontage.classList.remove('hidden');
        if (navMoviepy) navMoviepy.classList.add('hidden');
        if (navOpenmontage) navOpenmontage.classList.remove('hidden');
        if (badgeIcon) badgeIcon.className = "w-11 h-11 rounded-xl bg-gradient-to-br from-cyan-600 to-blue-600 flex items-center justify-center text-white shadow-lg shadow-cyan-950/40 shrink-0";
        if (badgeI) badgeI.className = "fa-solid fa-gem text-lg";
        if (statusPill) {
          statusPill.className = "text-[10px] px-2.5 py-0.5 rounded-full bg-cyan-950 text-cyan-300 border border-cyan-800 font-bold";
          statusPill.innerText = "💎 OpenMontage Storyboard Modu";
        }
        if (descText) descText.innerText = "30–40 saniyelik 5 aşamalı yapılandırılmış Video Konusu ve Özel Senaryo Gereksinimleri üretir. MPT Akıllı Sahne Planı için doğrudan kopyalanabilir.";
        if (bannerText) bannerText.innerHTML = "<strong>💎 OpenMontage Rehberi:</strong> 1. Alt kategoriden konunu seç veya arat ➔ 2. 'Video Konusu' ve 'Özel Senaryo Gereksinimleri' kutularını MPT'ye kopyala ➔ 3. Paragraf sayısını 5 yapıp 'Akıllı Sahne Planı Oluştur'a bas!";
      }
    }

    let currentNiche = 'tarih';
    let currentCategory = 'Karanlık & Korkunç Olaylar';
    let currentScriptData = null;
    let currentLoadedIdeas = [];

    // ==========================================
    // CARTOK LUXURY WRAP STUDIO DATA & LOGIC
    // ==========================================
    let currentCarVehicle = "Audi RS7 Sportback";
    let customCarVehicle = "";
    let currentCarMaterial = "Ham Ametist Kristalleri";
    let customCarMaterial = "";
    let currentCarModeId = 1;

    const DEFAULT_CAR_VEHICLES = [
      { name: "Audi RS7 Sportback", icon: "🏎️" },
      { name: "Porsche 911 Turbo S", icon: "🏁" },
      { name: "BMW M8 Gran Coupe", icon: "⚡" },
      { name: "Lamborghini Revuelto", icon: "🐂" },
      { name: "Ferrari SF90 Stradale", icon: "🐎" },
      { name: "Mercedes-AMG G63", icon: "🚙" },
      { name: "Rolls-Royce Phantom", icon: "👑" },
      { name: "Bentley Continental GT", icon: "💎" },
      { name: "Nissan GT-R Nismo", icon: "🔥" },
      { name: "McLaren 720S", icon: "🚀" }
    ];

    const DEFAULT_CAR_MATERIALS = [
      {
        group: "💎 Mücevher & Mineral",
        items: [
          "Ham Ametist Kristalleri",
          "Kesilmiş Elmas Kristalleri",
          "Zümrüt Kristal Katmanı",
          "Siyah Obsidyen Taşı",
          "Buzul Mavi Safir Kristalleri"
        ]
      },
      {
        group: "👑 Metal & Varak",
        items: [
          "24 Ayar Dövme Altın Varak",
          "Sıvı Cıva Krom (Liquid Mercury)",
          "Sıvı Rose Gold Kaplama",
          "Fırçalanmış Titanyum & Altın"
        ]
      },
      {
        group: "🧵 Deri & Kumaş",
        items: [
          "El Dikişli İtalyan Nappa Derisi",
          "Siyah Timsah Derisi (Crocodile Leather)",
          "Mat Gece Mavisi Alcantara/Kadife"
        ]
      },
      {
        group: "🏛️ Taş & Kompozit",
        items: [
          "Damarlı İtalyan Carrara Mermeri",
          "Dövme Karbon Fiber (Forged Carbon)"
        ]
      }
    ];

    function loadSavedCarVehicles() {
      try {
        const saved = localStorage.getItem('mpt_car_vehicles');
        if (saved) {
          const parsed = JSON.parse(saved);
          if (Array.isArray(parsed) && parsed.length > 0) return parsed;
        }
      } catch (e) {
        console.warn("Storage vehicles error:", e);
      }
      return JSON.parse(JSON.stringify(DEFAULT_CAR_VEHICLES));
    }

    function loadSavedCarMaterials() {
      try {
        const saved = localStorage.getItem('mpt_car_materials');
        if (saved) {
          const parsed = JSON.parse(saved);
          if (Array.isArray(parsed) && parsed.length > 0) return parsed;
        }
      } catch (e) {
        console.warn("Storage materials error:", e);
      }
      return JSON.parse(JSON.stringify(DEFAULT_CAR_MATERIALS));
    }

    let CAR_VEHICLES = loadSavedCarVehicles();
    let CAR_MATERIALS = loadSavedCarMaterials();

    function saveCarVehiclesToStorage() {
      try {
        localStorage.setItem('mpt_car_vehicles', JSON.stringify(CAR_VEHICLES));
      } catch (e) {}
    }

    function saveCarMaterialsToStorage() {
      try {
        localStorage.setItem('mpt_car_materials', JSON.stringify(CAR_MATERIALS));
      } catch (e) {}
    }

    const DEFAULT_CAR_MODES = [
      {
        id: 1,
        title: "Mod 1: Karanlık Showroom & Mimari Tavan",
        icon: "🏢",
        desc: "Karanlık elit stüdyo, geometrik tavan ışıkları ve kusursuz yansımalar (Orijinal).",
        template: `**[ARAÇ] =** 
**[MATERYAL] =** 

Tamamı çarpıcı ve özel bir **[MATERYAL]** ile kaplanmış bir **[ARAÇ]** içeren, hiper gerçekçi ve sinematik bir lüks otomobil tanıtım videosu oluştur.

Malzeme, aracın tüm dış gövdesini eksiksiz ve kusursuz şekilde kaplamalı; aracın her kıvrımını, gövde konturunu, panel aralığını ve aerodinamik tasarım çizgisini doğal biçimde takip etmelidir. Yüzey, gerçekçi doku derinliğine, premium işçiliğe ve fiziksel olarak doğru yansımalara sahip olmalıdır.

**Görsel ve Malzeme Detayları:**

**[MATERYAL]** kaplama son derece detaylı ve dokunsal görünmelidir. Gerçekçi yüzey derinliği, hafif doğal kusurlar, keskin speküler yansımalar ve aracın tüm gövdesine uygulanmış kusursuz ve kesintisiz bir kaplama görünümü sunmalıdır.

Dış tasarımı; cilalı krom veya altın detaylar, yüksek parlaklığa sahip aksesuarlar, agresif özel egzoz çıkışları, genel renk ve malzeme temasına uyum sağlayan premium özel jantlar ve kristal berraklığında hafif renkli camlarla tamamla.

Aracın hem ön hem de arka tamponunda gövdeyle kusursuz uyum sağlayan, üzerinde kabartmalı ve net şekilde okunabilir kalın harflerle "CHWILI" yazan özel lüks tasarım bir plaka bulunmalıdır.

Aracın her bir parçası lüks, profesyonel şekilde üretilmiş ve görsel olarak birbiriyle uyumlu hissettirmelidir.

**Mekân:**

Aracı ultra temiz, karanlık ve lüks bir otomobil showroomunun içine yerleştir.

Showroomda premium siyah veya antrasit renkli bir zemin, minimum seviyede çevresel detay, hafif atmosferik sis ve üst düzey mimari tavan ışıkları bulunmalıdır.

Yumuşak üst aydınlatmalar aracın şekillendirilmiş gövde çizgileri üzerinde doğal biçimde hareket eden keskin yansımalar oluşturmalı; kontrollü ışık vurguları ise malzemenin dokusunu ve premium detayları öne çıkarmalıdır.

**Sahne Sıralaması ve Kamera Hareketleri:**

**1. Makro Egzoz Yakın Planı:**
Videoya aracın özel arka egzoz çıkışlarının aşırı yakın makro çekimiyle başla.
Motor çalışırken güçlü bir egzoz sesi duyulsun. Hafif ısı dalgalanması ve kontrollü, kısa bir egzoz alevi oluşsun.
Kamera egzoz uçlarına doğru yavaşça yaklaşırken gerçekçi metalik yansımaları, sıcaklık nedeniyle oluşan hava titreşimlerini ve kızgın egzoz detaylarını görüntüle.

**2. Malzeme Dokusu Makro Çekimi:**
Ultra yakın bir makro çekime geç ve kamerayı **[MATERYAL]** yüzeyi üzerinde yavaşça hareket ettir.
Malzemenin karmaşık dokusunu, katmanlı derinliğini, ince işçiliğini, mikro detaylarını ve gerçekçi speküler yansımalarını göster.
Kamera aracın gövde kıvrımları boyunca son derece akıcı şekilde ilerlesin.

**3. Yüksek Açı Üstten Gösterim:**
Yüksek açılı, yukarıdan aşağıya bakan bir kamera görüntüsüne geç ve kamerayı yavaşça aracın ön tarafına doğru hareket ettir.
Aracın kaputunu, tavan çizgisini, aerodinamik tasarımını ve özel kaplamasını tamamen göster.
Showroom tavanındaki geometrik ışık ızgaralarının yansımaları aracın yüzeyi üzerinde doğal şekilde hareket etsin.

**4. Önden Kahraman Çekimi:**
Dramatik, alçak açılı ve tamamen ortalanmış bir ön çekime geç.
Aracın farları ve gündüz sürüş farları aynı anda yansın.
Işıkların oluşturduğu keskin yansımalar **[MATERYAL]** yüzeyi üzerinde belirgin şekilde görülsün.
Ön ızgaranın altındaki özel "CHWILI" plakası kameranın tam odağında net ve prestijli şekilde parlasın.
Araç karanlık, sofistike ve lüks showroom atmosferinin merkezinde güçlü bir şekilde konumlandırılsın.

**5. Dinamik Yan Profil Çevresel Çekim:**
Aracın yan profili boyunca akıcı ve sinematik bir orbital kamera hareketi gerçekleştir.
Aracın şekillendirilmiş gövde çizgilerini, özel jantlarını, çamurluk kemerlerini, yan tasarım detaylarını, yansıtıcı malzeme yüzeyini ve premium trim parçalarını yavaş yavaş ortaya çıkar.
Kamera odağını hassas biçimde korusun ve showroom ışıklarının zarif yansımaları araç üzerinde sürekli görülsün.

**6. İç Mekân Detay Gösterimi:**
İç mekân görüntüsü uygunsa premium bir makro iç mekân çekimine geç.
Gösterge panelini, direksiyonu, dijital gösterge ekranlarını, orta konsolu, koltukları ve dış tasarımdaki **[MATERYAL]** ile uyum sağlayan iç trim detaylarını göster.
İşçiliği ve lüks hissini vurgulamak için kontrollü aydınlatma ve sığ alan derinliği kullan.

**7. Arkadan Kahraman Çekimi:**
Videonun ana sekansını ortalanmış, alçak açılı bir arka çekimle tamamla.
Aracın şekillendirilmiş arka tamponunu, yanan stop lambalarını, özel difüzörünü, cilalı egzoz sistemini, tamamen **[MATERYAL]** ile kaplanmış dış gövdesini ve arka bagaj kapağının altındaki "CHWILI" plakasını göster.
Kamera aracı sürekli tam merkezde tutarak yavaşça geriye doğru hareket etsin.
Kamera uzaklaştıkça lüks showroomun tamamı ve aracın yüzeyi üzerindeki dramatik yansımalar daha görünür hale gelsin.

**Final Sunumu:**
Videonun sonunda tamamen özelleştirilmiş aracın çevresinde yavaş ve zarif bir sinematik orbit hareketi gerçekleştir.
Aracın önünü, yanını ve arkasını premium kahraman çekim açılarıyla kısa kısa göster.
Son olarak etkileyici bir üç çeyrek açı kompozisyonunda kamerayı sabitle.
Araç tüm sekans boyunca görsel olarak tamamen tutarlı kalmalıdır.
Aracın oranlarında, gövde tasarımında, kullanılan malzemede, jantlarında, aydınlatmasında veya bulunduğu ortamda hiçbir değişiklik olmamalıdır.

**Sinematografi Tarzı:**
Ultra gerçekçi 8K otomotiv sinematografisi, fotogerçekçi render kalitesi, fiziksel olarak doğru ray tracing yansımaları, hiper detaylı malzeme dokuları, gerçekçi metalik yüzeyler, premium stüdyo aydınlatması, hafif volumetrik sis, kontrollü gölgeler, sığ alan derinliği, profesyonel ticari otomobil fotoğrafçılığı, 35mm anamorfik lens estetiği, son derece akıcı ve stabilize kamera hareketleri.
60 FPS çekilmiş fakat rafine 24 FPS ağır çekim sinematik hissi verecek şekilde yorumlanmış görüntüler.
Lüks otomobil reklamı kalitesinde prodüksiyon, dramatik fakat gerçekçi kontrast, kusursuz görsel süreklilik ve premium üst düzey showroom sunumu.`
      },
      {
        id: 2,
        title: "Mod 2: Billionaire's Vault (Yeraltı Banka Kasası)",
        icon: "🏦",
        desc: "Zırhlı çelik kasa kapıları, altın külçeleri ve paha biçilmez sanat eseri aurası.",
        template: `**[ARAÇ] =** 
**[MATERYAL] =** 

Tamamı paha biçilmez ve çarpıcı bir **[MATERYAL]** ile kaplanmış bir **[ARAÇ]** içeren, dünyanın en güvenli ve gizli yeraltı hazine kasasının içinde geçen, hiper gerçekçi ve sinematik bir lüks otomobil tanıtım videosu oluştur.

Malzeme, aracın tüm dış gövdesini eksiksiz ve kusursuz şekilde kaplamalı; aracın her kıvrımını, agresif gövde konturunu, panel aralığını ve aerodinamik tasarım çizgisini bir mücevher ustası titizliğiyle takip etmelidir. Yüzey; mikroskobik doku derinliğine, paha biçilmez el işçiliğine ve fiziksel olarak kusursuz ışık kırılmalarına sahip olmalıdır.

**Görsel ve Malzeme Detayları:**

**[MATERYAL]** kaplama son derece dokunsal ve büyüleyici görünmelidir. Malzemenin yüzey derinliği, mikro katmanları, keskin speküler parlamaları ve aracın tüm panellerine uygulanan kesintisiz kaplama bütünlüğü izleyicide dokunma hissi uyandırmalıdır.

Dış tasarımı; fırçalanmış titanyum veya 24 ayar altın detaylar, yüksek parlaklığa sahip siyah aksesuarlar, özel yapım agresif egzoz çıkışları, genel tema ile kusursuz uyum sağlayan dövme alaşım özel jantlar ve koyu tonlu gizemli camlarla tamamla.

Aracın hem ön hem de arka tamponunda zırhlı gövdeyle bütünleşen, üzerinde kabartmalı ve net şekilde okunabilir altın/metalik harflerle "CHWILI" yazan özel lüks plaka bulunmalıdır.

Aracın her bir parçası dünyanın en pahalı sanat eseri gibi korunmuş, lüks ve görsel olarak kusursuz hissettirmelidir.

**Mekân:**

Aracı devasa, ağır zırhlı çelik kapıları yarı aralanmış bir yeraltı banka kasasının merkezine yerleştir.

Kasada parlatılmış siyah granit mermer zemin, minimum seviyede çevresel detay, arka planda güvenli şekilde istiflenmiş altın külçeleri, titanyum kasa duvarları ve hafif atmosferik duman bulunmalıdır.

Tavandaki gizli mimari spot ışıkları ve kasa güvenlik aydınlatmaları aracın kıvrımlı gövde çizgileri üzerinde dramatik altın ve beyaz yansımalar oluşturmalı; kontrollü ışık huzmeleri malzemenin zenginliğini ve detaylarını öne çıkarmalıdır.

**Sahne Sıralaması ve Kamera Hareketleri:**

**1. Makro Kasa Mekanizması ve Egzoz Çekimi:**
Videoya devasa çelik kasa kilidinin dişlilerinin arasından süzülerek aracın özel arka egzoz çıkışlarının aşırı yakın makro çekimiyle başla.
Kasa akustiğinde motor çalışırken tok, derin bir egzoz homurtusu yankılansın. Hafif ısı dalgalanması ve kontrollü, kısa bir alev parlaması oluşsun.
Kamera egzoz uçlarına doğru yavaşça yaklaşırken metalin kızarmasını ve havadaki ısı titreşimini görüntüle.

**2. Malzeme Dokusu Makro Çekimi:**
Ultra yakın bir makro çekime geç ve kamerayı **[MATERYAL]** yüzeyi üzerinde mikroskobik akıcılıkla hareket ettir.
Malzemenin karmaşık desenlerini, katmanlı derinliğini, faset kesimlerini veya lüks lif dokusunu ve kasa spotlarının malzeme üzerindeki keskin parlamalarını göster.
Kamera aracın gövde hatları boyunca pürüzsüzce süzülsün.

**3. Yüksek Açı Kasa İçi Gösterimi:**
Yüksek açılı, zırhlı tavan kirişlerinin arasından aşağıya bakan bir kamera görüntüsüne geç ve kamerayı yavaşça aracın ön tarafına doğru alçalt.
Aracın kaputunu, tavan çizgisini, aerodinamik tasarımını ve özel kaplamasını altın külçelerinin yansımasıyla birlikte tamamen göster.
Kasa ışıklarının mermer zemin ve araç üzerindeki simetrik geometrisi net şekilde görülsün.

**4. Önden Kahraman Çekimi:**
Dramatik, alçak açılı ve tamamen ortalanmış bir ön çekime geç.
Aracın lazer farları ve gündüz LED'leri aynı anda yansın.
Ön ızgaranın altındaki kabartmalı "CHWILI" plakası kasa aydınlatmasının tam odağında parıldasın.
Araç yeraltı hazinesinin tek koruyucusu gibi karanlık ve heybetli şekilde konumlandırılsın.

**5. Dinamik Yan Profil Çevresel Çekim:**
Kasa kolonlarının arasından geçerek aracın yan profili boyunca akıcı ve sinematik bir orbital kamera hareketi gerçekleştir.
Aracın şekillendirilmiş gövde çizgilerini, özel jantlarını, genişletilmiş çamurluklarını, yan hava girişlerini ve yansıtıcı malzeme yüzeyini sergile.
Kamera odağını korurken çelik kasa duvarlarının yansımaları araç üzerinde sürekli aksın.

**6. İç Mekân Detay Gösterimi:**
Zırhlı camdan süzülerek premium bir makro iç mekân çekimine geç.
Konsolu, özel dikişli direksiyonu, dijital ekranları ve dış gövdedeki **[MATERYAL]** ile mükemmel uyum sağlayan lüks iç trim detaylarını göster.
Kasa aydınlatmasının oluşturduğu gölge oyunlarıyla işçiliği vurgula.

**7. Arkadan Kahraman Çekimi:**
Videonun ana sekansını ortalanmış, alçak açılı bir arka çekimle tamamla.
Aracın şekillendirilmiş arka difüzörünü, yanan keskin stop lambalarını, titanyum egzozlarını ve bagaj kapağındaki parlayan "CHWILI" plakasını göster.
Kamera aracı tam merkezde tutarak dev çelik kasa kapılarına doğru yavaşça geriye doğru çekilsin.
Kamera uzaklaştıkça kasanın tüm ihtişamı ve aracın yüzeyindeki altın yansımalar daha belirgin hale gelsin.

**Final Sunumu:**
Videonun sonunda hazine kasasının ortasındaki aracın çevresinde yavaş ve zarif bir sinematik orbit hareketi gerçekleştir.
Aracın önünü, yanını ve arkasını kahraman çekim açılarıyla kısa kısa gösterip etkileyici bir üç çeyrek açı kompozisyonunda kamerayı sabitle.
Araç tüm sekans boyunca görsel olarak tamamen tutarlı kalmalıdır.

**Sinematografi Tarzı:**
Ultra gerçekçi 8K sinematografi, fotogerçekçi render kalitesi, fiziksel ray tracing yansımaları, sıcak altın ve soğuk çelik kontrastı, 35mm anamorfik lens estetiği, 60 FPS çekilmiş rafine 24 FPS ağır çekim sinematik akıcılık.`
      },
      {
        id: 3,
        title: "Mod 3: Monaco Mega-Yacht Deck (Süperyat Helipadi)",
        icon: "🛥️",
        desc: "Akdeniz'in karanlık suları, Monte Carlo sahil bokeh'i ve ıslak tik ağacı zemin.",
        template: `**[ARAÇ] =** 
**[MATERYAL] =** 

Tamamı göz alıcı ve özel bir **[MATERYAL]** ile kaplanmış bir **[ARAÇ]** içeren, gece Monaco açıklarında demirlemiş 100 metrelik lüks bir mega yatın helikopter pistinde geçen, hiper gerçekçi ve sinematik bir tanıtım videosu oluştur.

Malzeme, aracın tüm dış gövdesini eksiksiz ve kusursuz şekilde kaplamalı; tuzlu deniz meltemi, ay ışığı ve yat aydınlatması altında olağanüstü bir dokusal zenginlik sunmalıdır. Yüzey, aracın her aerodinamik çizgisini doğal biçimde takip etmeli, fiziksel olarak doğru su ve ışık yansımalarına sahip olmalıdır.

**Görsel ve Malzeme Detayları:**

**[MATERYAL]** kaplama son derece detaylı ve dokunsal görünmelidir. Malzemenin derin dokusu, deniz üzerindeki yumuşak ışık kırılmaları ve gövde boyunca kesintisiz uzanan kusursuz kaplama işçiliği göz kamaştırmalıdır.

Dış tasarımı; korozyona dayanıklı cilalı denizcilik sınıfı krom veya gümüş detaylar, yüksek parlaklığa sahip karbon aksesuarlar, özel denizci egzoz uçları, lüks jantlar ve kristal berraklığında hafif renkli camlarla tamamla.

Aracın ön ve arka tamponunda gövdeye kusursuz entegre edilmiş, cilalı çerçeve içinde kabartmalı harflerle "CHWILI" yazan özel lüks tasarım bir plaka yer almalıdır.

Aracın her bir parçası bir süperyatın lüksüyle yarışacak kalitede ve görsel olarak kusursuz bir uyum içinde olmalıdır.

**Mekân:**

Aracı açık denizdeki mega yatın ıslak tik ağacı kaplamalı özel helipad pistinin tam ortasına yerleştir.

Zeminde hafif deniz serpintisiyle parlayan tik ağacı dokusu, arka planda karanlık Akdeniz suları, uzakta flu parıldayan Monte Carlo kumarhane ve sahil ışıkları ile hafif bir deniz sisi bulunmalıdır.

Yatın güverte LED aydınlatmaları ve gökyüzündeki dolunay ışığı aracın şekillendirilmiş gövdesi üzerinde doğal yansımalar oluşturmalı; serin mavi tonlar ve sıcak güverte ışıkları malzemenin dokusunu öne çıkarmalıdır.

**Sahne Sıralaması ve Kamera Hareketleri:**

**1. Okyanus Seviyesi & Egzoz Yakın Planı:**
Videoya karanlık deniz yüzeyinden yükselerek helipadin ucundaki aracın özel arka egzoz çıkışlarının aşırı yakın makro çekimiyle başla.
Açık denizin dalga sesleri arasında motor çalışsın; tok, gürleyen bir egzoz sesi duyulsun. Isı dalgalanması deniz havasında titreşsin.
Kamera egzoz uçlarına yaklaşırken metalin ve karbon difüzörün üzerindeki ince su buğusunu görüntüle.

**2. Malzeme Dokusu Makro Çekimi:**
Ultra yakın bir makro çekime geç ve kamerayı **[MATERYAL]** yüzeyi üzerinde yavaşça hareket ettir.
Malzemenin mikro detaylarını, katmanlı derinliğini ve ay ışığının malzeme yüzeyinde bıraktığı soğuk gümüşi yansımaları göster.
Kamera gövde kıvrımlarını bir su damlası gibi akıcı şekilde takip etsin.

**3. Drone İle Yüksek Açı Gösterimi:**
Mega yatın direklerinden helipade doğru süzülen havadan yüksek açılı bir kamera görüntüsüne geç.
Aracın tavanını, aerodinamik kaputunu, tik zemin üzerindeki helipad çemberini ve etrafı saran sonsuz denizi göster.
Yatın tavan projektörlerinin malzeme üzerindeki yumuşak akışı sergilensin.

**4. Önden Kahraman Çekimi:**
Dramatik, alçak açılı ve ortalanmış bir ön çekime geç.
Aracın farları ve gündüz LED'leri yanarak ıslak tik zemini aydınlatsın.
Ön tamponun merkezindeki "CHWILI" plakası uzaktaki Monaco şehir ışıklarının bokeh parıltısı önünde net şekilde parlasın.
Araç okyanusun ortasında bağımsız bir güç simgesi gibi dursun.

**5. Dinamik Güverte Yörüngesi:**
Helipad çevresinde akıcı ve sinematik bir orbital kamera hareketi gerçekleştir.
Aracın yan profilini, rüzgar kanatçıklarını, özel jantlarını ve yatın güverte korkuluklarından süzülen ışıkların kaplama üzerindeki dansını ortaya çıkar.
Kamera odağını bozmadan deniz esintisinin atmosferini hissettirsin.

**6. İç Mekân & Deniz Manzarası Çekimi:**
Yan camdan lüks kokpitin içine doğru makro bir geçiş yap.
Dümen simidini andıran özel direksiyonu, konsolu, deri dikişleri ve dış tasarımdaki **[MATERYAL]** ile uyumlu marin detayları göster; ön camdan uzaktaki liman ışıkları görünsün.
Sığ alan derinliğiyle el işçiliğini vurgula.

**7. Arkadan Kahraman Çekimi:**
Videonun ana sekansını ortalanmış, alçak açılı bir arka çekimle tamamla.
Yanan keskin stop lambalarını, agresif difüzörü, cilalı egzoz sistemini ve bagaj kapağında parlayan "CHWILI" plakasını göster.
Kamera aracı merkezde tutarak yavaşça geriye, denizin karanlık sularına doğru havadan süzülsün.
Uzaklaştıkça yatın helipadi, araç ve Monaco silüeti tek bir sinematik tabloda birleşsin.

**Final Sunumu:**
Videonun sonunda yatın üzerindeki aracın çevresinde zarif bir sinematik orbit hareketi gerçekleştir. Son olarak etkileyici bir üç çeyrek açı kompozisyonunda kamerayı sabitle. Araç tüm sekans boyunca görsel olarak tamamen tutarlı kalmalıdır.

**Sinematografi Tarzı:**
Ultra gerçekçi 8K sinematografi, fotogerçekçi ray tracing kırılmaları, derin deniz mavisi ve sıcak güverte ışıkları kontrastı, 35mm anamorfik lens parlamaları, 60 FPS çekilmiş rafine 24 FPS ağır çekim sinematik akıcılık.`
      },
      {
        id: 4,
        title: "Mod 4: Infinity Mirror & Crystal Palace (Sonsuz Ayna Odası)",
        icon: "🪞",
        desc: "Dev kristal avizeler, barok saray zarafeti ve sonsuz ayna kırılmaları.",
        template: `**[ARAÇ] =** 
**[MATERYAL] =** 

Tamamı büyüleyici ve sıra dışı bir **[MATERYAL]** ile kaplanmış bir **[ARAÇ]** içeren, barok saray mimarisi ve modern sonsuz ayna labirentinde geçen, optik olarak hipnotize edici hiper gerçekçi ve sinematik bir lüks otomobil tanıtım videosu oluştur.

Malzeme, aracın tüm dış gövdesini eksiksiz ve kusursuz şekilde kaplamalı; yüzlerce aynadan ve dev kristal avizelerden yansıyan ışıkları sonsuz bir optik şölene dönüştürmelidir. Yüzey, gerçekçi doku derinliğine, kristal berraklığında speküler yansımalara ve kusursuz gövde uyumuna sahip olmalıdır.

**Görsel ve Malzeme Detayları:**

**[MATERYAL]** kaplama son derece detaylı ve göz alıcı görünmelidir. Aynalarda sonsuza çoğalan katmanlı yüzey derinliği, ışık kırılmaları ve gövde konturlarını saran pürüzsüz malzeme işçiliği ön planda olmalıdır.

Dış tasarımı; ayna parlaklığında cilalı krom detaylar, kristalize edilmiş özel aksesuarlar, geometrik egzoz çıkışları, ayna temasıyla uyumlu parlak çok kollu özel jantlar ve saf cam berraklığıyla tamamla.

Aracın hem ön hem de arka tamponunda aynalı krom çerçeve içinde, kabartmalı kalın harflerle net ve parlak şekilde "CHWILI" yazan özel lüks plaka bulunmalıdır.

Aracın her bir parçası saray estetiğine ve sonsuzluk illüzyonuna uyum sağlayan kusursuz bir lüks hissi vermelidir.

**Mekân:**

Aracı devasa kristal avizelerle donatılmış, zemin ve duvarları kusursuz cilalı aynalardan oluşan sonsuz bir saray salonunun merkezine yerleştir.

Salonda siyah ayna mermer zemin, tavanda sarkan yüzlerce kristal prizma avize, altın varaklı tavan silüetleri ve hafif parıltılı atmosferik bir sis bulunmalıdır.

Avizelerden kırılan binlerce küçük ışık noktası aracın şekillendirilmiş gövdesi ve **[MATERYAL]** kaplaması üzerinde sonsuz yansımalar oluşturmalı; her ayna paneli aracı farklı bir açıyla çoğaltmalıdır.

**Sahne Sıralaması ve Kamera Hareketleri:**

**1. Kristal Avizeden Egzoza Düşüş Çekimi:**
Videoya tavanda asılı dev bir kristal avize prizmasının aşırı yakın makro çekimiyle başla; kristalin içinden kırılarak netleşen aracın arka egzoz çıkışlarına doğru hızla in.
Aynalı salonda motorun ilk marş sesi yankılansın, egzozdan çıkan kısa alev ve ısı dalgalanması aynalarda onlarca kez çoğalsın.
Kamera egzoz uçlarına odaklanırken krom difüzördeki sonsuz yansımaları görüntüle.

**2. Malzeme Dokusu ve Optik Kırılma Makrosu:**
Ultra yakın bir makro çekime geç ve kamerayı **[MATERYAL]** yüzeyi üzerinde süzdür.
Malzemenin dokusunu, aynadaki yansımasıyla gerçek yüzeyin birbirine karıştığı optik derinliği ve kristal ışıkların yüzeyde oluşturduğu pırıltıları göster.
Kamera gövde kıvrımları boyunca akıcı bir illüzyonla ilerlesin.

**3. Geometrik Üstten Sonsuzluk Gösterimi:**
Tavandaki aynalardan aşağıya doğru bakan simetrik bir kamera görüntüsüne geç.
Aracın tavanını, kaputunu ve zemin aynasındaki kusursuz yansımasını aynı anda göstererek aracı iki ayna arasında asılı gibi konumlandır.
Avize ışıklarının malzeme üzerinde oluşturduğu geometrik ışık şebekesi aksın.

**4. Önden Kahraman Çekimi & Çoklu Yansıma:**
Dramatik, alçak açılı ve tamamen ortalanmış bir ön çekime geç.
Aracın farları ve gündüz LED'leri yansın; ışık huzmeleri salonun sonsuz aynalarında uzayıp gitsin.
Ön ızgaranın altındaki kabartmalı "CHWILI" plakası kameranın tam merkezinde parlarken, aynalarda sonsuz sayıda "CHWILI" plakalı aracın dizildiği görülsün.

**5. Aynalar Arası Orbital Gezinme:**
Ayna panellerinin arasından kıvrılarak geçen akıcı bir orbital kamera hareketi gerçekleştir.
Aracın yan profilini, jantlarını, gövde hatlarını ve her aynadan yansıyan farklı bir kaplama açısını tek bir dinamik sekansla sergile.
Kamera odağını korurken optik derinlik izleyiciyi büyülesin.

**6. İç Mekân & Kristal Avize Yansıması:**
Ön camdan içeri süzülerek lüks kabinin içine makro odaklanma yap.
Konsolu, özel kaplama direksiyonu, göstergeleri ve dışarıdaki **[MATERYAL]** ile uyum sağlayan iç trim parçalarını göster; tavandaki kristaller ön camdan kabine ışık saçsın.
Sığ alan derinliğiyle saray işçiliğini vurgula.

**7. Arkadan Kahraman Çekimi & Sonsuz Kapanış:**
Videonun ana sekansını ortalanmış, alçak açılı bir arka çekimle tamamla.
Yanan kırmızı stop lambalarının aynalarda sonsuz bir ışık tüneli oluşturmasını, difüzörü ve parlayan "CHWILI" plakasını göster.
Kamera aracı merkezde tutarak avizelerin arasına doğru yukarı süzülsün ve sahneyi sonsuz aynaların derinliğinde bıraksın.

**Final Sunumu:**
Videonun sonunda aynalı sarayın ortasındaki aracın çevresinde zarif bir sinematik orbit hareketi gerçekleştir. Etkileyici bir üç çeyrek açı kompozisyonunda kamerayı sabitle. Araç tüm sekans boyunca görsel olarak tamamen tutarlı kalmalıdır.

**Sinematografi Tarzı:**
Ultra gerçekçi 8K sinematografi, fotogerçekçi ray tracing ve refraction kırılmaları, kusursuz simetrik kompozisyon, 35mm anamorfik lens estetiği, 60 FPS çekilmiş rafine 24 FPS ağır çekim sinematik akıcılık.`
      },
      {
        id: 5,
        title: "Mod 5: Private Jet Runway & Hangar (Özel Jet Hangarı)",
        icon: "✈️",
        desc: "Gulfstream özel jeti, türbin sıcak hava titreşimi ve endüstriyel lüks.",
        template: `**[ARAÇ] =** 
**[MATERYAL] =** 

Tamamı kusursuz ve aerodinamik bir **[MATERYAL]** ile kaplanmış bir **[ARAÇ]** içeren, çalışan özel jetlerin bulunduğu mat siyah endüstriyel bir uçak hangarında geçen, hiper gerçekçi, agresif ve maskülen bir lüks otomobil tanıtım videosu oluştur.

Malzeme, aracın tüm dış gövdesini eksiksiz ve kusursuz şekilde kaplamalı; havacılık mühendisliğinin aerodinamik tasarım hatlarını ve rüzgar tüneli konturlarını doğal biçimde takip etmelidir. Yüzey; endüstriyel doku derinliğine, yüksek mukavemet hissi veren işçiliğe ve doğru yansımalara sahip olmalıdır.

**Görsel ve Malzeme Detayları:**

**[MATERYAL]** kaplama son derece keskin, dokunsal ve güçlü görünmelidir. Malzemenin yüzey dayanıklılığı, hafif endüstriyel doku detayları, speküler yansımaları ve aracın tüm gövdesine pürüzsüz uygulanmış kusursuz kaplama kalitesi vurgulanmalıdır.

Dış tasarımı; havacılık sınıfı fırçalanmış titanyum detaylar, mat karbon fiber ekler, jet türbinini andıran agresif özel egzoz çıkışları, hafif alaşım aerodinamik jantlar ve koyu renkli gizlilik camlarıyla tamamla.

Aracın ön ve arka tamponunda havacılık tipografisiyle işlenmiş, üzerinde kabartmalı ve net şekilde okunabilir "CHWILI" yazan mat antrasit zeminli özel lüks plaka bulunmalıdır.

Aracın her bir parçası bir süpersonik jet gibi kusursuz, profesyonelce monte edilmiş ve güçlü hissettirmelidir.

**Mekân:**

Aracı mat siyah epoksi zeminli, devasa ve minimalist bir özel jet hangarının merkezine yerleştir.

Arka planda motorları rölantide hafifçe çalışan mat siyah lüks bir Gulfstream özel jeti, pistten hangara doğru süzülen hafif sis ve jet türbinlerinden yayılan sıcak hava titreşimleri (heat haze) bulunmalıdır.

Hangar tavanındaki endüstriyel lineer LED ışık şeritleri aracın keskin omuz çizgileri boyunca güçlü ve kesintisiz ışık çizgileri oluşturmalı; kontrollü stüdyo projektörleri malzemenin dokusunu öne çıkarmalıdır.

**Sahne Sıralaması ve Kamera Hareketleri:**

**1. Jet Türbininden Egzoza Isı Dalgası Çekimi:**
Videoya arka plandaki jet motorunun dönen türbin kanatlarının ve yaydığı sıcak hava dalgasının aşırı yakın çekimiyle başla; hava dalgasının içinden süzülerek aracın egzoz çıkışlarına odaklan.
Hangarda yankılanan güçlü bir motor marşı duyulsun, egzozdan tok bir ses ve kontrollü kısa bir alev çıksın.
Kamera egzoz uçlarına yaklaşırken metalik genleşmeyi ve sıcak hava titreşimlerini görüntüle.

**2. Malzeme Dokusu ve Aerodinamik Akış Makrosu:**
Ultra yakın bir makro çekime geç ve kamerayı **[MATERYAL]** yüzeyi üzerinde rüzgar gibi hızla süzdür.
Malzemenin mikro liflerini, doku derinliğini, hava kanallarını ve lineer hangar ışıklarının malzeme üzerindeki keskin akışını göster.
Kamera gövde çizgilerini sarsıntısız bir hızla takip etsin.

**3. Geniş Açılı Hangar & Jet Planı:**
Yüksek açılı, hangarın dev kapılarına bakan geniş bir kamera görüntüsüne geç.
Özel jet ile yan yana duran aracın kaputunu, tavanını, aerodinamik duruşunu ve özel kaplamasını epoksi zemindeki parlak yansımalarıyla birlikte göster.
Lineer tavan ışıklarının araç üzerindeki kusursuz simetrisi sergilensin.

**4. Önden Kahraman Çekimi & Jet İtişi:**
Dramatik, alçak açılı ve tamamen ortalanmış bir ön çekime geç.
Aracın lazer farları ve hava girişi LED'leri aynı anda yansın.
Ön ızgaranın altındaki "CHWILI" plakası keskin hangar ışıklarının altında bir uçak tescil kodu gibi net ve prestijli şekilde parlasın.
Araç piste çıkmaya hazır bir avcı uçağı gibi konumlandırılsın.

**5. Hızlı Yan Profil Takip Çekimi:**
Hangarda sanki araç hareket ediyormuş hissi veren dinamik ve akıcı bir yan profil kamera takibi gerçekleştir.
Gövde hatlarını, dönen özel jantları, yan marşpiyelleri, aerodinamik aynaları ve yansıtıcı kaplama yüzeyini sergile.
Kamera odağını bozmadan hız ve güç hissini yansıtsın.

**6. Kokpit & Havacılık İç Mekân Gösterimi:**
Yan camdan içeri süzülerek havacılık esintili premium bir iç mekân çekimine geç.
F1 tarzı direksiyonu, dijital göstergeleri, karbon konsolu ve dış tasarımdaki **[MATERYAL]** ile uyumlu spor dikiş detaylarını göster; ön camdan dışarıdaki özel jetin silüeti görünsün.
Kontrollü ışıklandırmayla kokpit lüksünü vurgula.

**7. Arkadan Kahraman Çekimi & Kapanış:**
Videonun ana sekansını ortalanmış, alçak açılı bir arka çekimle tamamla.
Stop lambalarının kesintisiz LED şeridini, karbon difüzörü, egzoz sistemini ve bagaj kapağında parlayan "CHWILI" plakasını göster.
Kamera aracı merkezde tutarak jetin kanadının altına doğru geriye çekilsin ve pistin sisli derinliğinde sahneyi sonlandırsın.

**Final Sunumu:**
Videonun sonunda hangardaki aracın çevresinde akıcı ve zarif bir sinematik orbit hareketi gerçekleştir. Son olarak etkileyici bir üç çeyrek açı kompozisyonunda kamerayı sabitle. Araç tüm sekans boyunca görsel olarak tamamen tutarlı kalmalıdır.

**Sinematografi Tarzı:**
Ultra gerçekçi 8K sinematografi, endüstriyel yüksek kontrast, havacılık reklamı kalitesi, 35mm anamorfik lens estetiği, 60 FPS çekilmiş rafine 24 FPS ağır çekim sinematik akıcılık.`
      },
      {
        id: 6,
        title: "Mod 6: Dubai Sky-Penthouse (80. Kat Bulut Üstü)",
        icon: "🏙️",
        desc: "Bulutların üzerinde gökdelen çatı helipadi ve alacakaranlık Dubai silüeti.",
        template: `**[ARAÇ] =** 
**[MATERYAL] =** 

Tamamı ultra lüks ve göz alıcı bir **[MATERYAL]** ile kaplanmış bir **[ARAÇ]** içeren, Dubai'de 80 katlı fütüristik bir gökdelenin bulutlar üzerindeki çatı helipadinde geçen, nefes kesici hiper gerçekçi ve sinematik bir tanıtım videosu oluştur.

Malzeme, aracın tüm dış gövdesini eksiksiz ve kusursuz şekilde kaplamalı; yüksek irtifa gökyüzünün altın saat ve gece tonlarını üzerinde kusursuzca yansıtmalıdır. Yüzey, aracın her aerodinamik kıvrımını doğal biçimde sarmalı, gökdelen silüetinin ışıklarını gerçekçi şekilde yansıtmalıdır.

**Görsel ve Malzeme Detayları:**

**[MATERYAL]** kaplama son derece zengin, dokunsal ve parlak görünmelidir. Malzemenin derinliği, mikro detayları, gün batımından geceye geçişin mor ve altın ışıklarıyla etkileşimi ve kusursuz panel montajı izleyicide zirve lüks hissi uyandırmalıdır.

Dış tasarımı; 24 ayar altın veya parlak bronz detaylar, yüksek parlaklıkta siyah aerodinamik trimler, özel egzoz çıkışları, gökdelen ışıklarını yansıtan özel tasarım jantlar ve hafif renkli camlarla tamamla.

Aracın hem ön hem de arka tamponunda gövdeyle bütünleşen, üzerinde kabartmalı ve net şekilde parlayan altın harflerle "CHWILI" yazan özel lüks plaka bulunmalıdır.

Aracın her bir parçası dünyanın zirvesinde duran bir milyarderin yaşam tarzını yansıtacak kadar kusursuz olmalıdır.

**Mekân:**

Aracı Dubai'de 80 katlı fütüristik bir gökdelenin dairesel çatı helikopter pistinin tam merkezine yerleştir.

Pistin çevresinde gökdelen kenarı boşluğu, aşağıda ayaklar altına serilmiş pamuksu bir sis/bulut tabakası, uzakta parıldayan Burj Khalifa ve fütüristik gökdelenlerin neon ışıkları bulunmalıdır.

Helipadin zeminindeki dairesel neon güvenlik ışıkları ve gökyüzündeki alacakaranlık aracın kıvrımlı hatları üzerinde büyüleyici yansımalar oluşturmalı; hafif yüksek irtifa rüzgarı atmosferi canlandırmalıdır.

**Sahne Sıralaması ve Kamera Hareketleri:**

**1. Uçurum Kenarından Egzoza Yükseliş:**
Videoya helipadin boşluğa bakan kenarından başlayıp yukarı doğru yükselerek aracın özel arka egzoz çıkışlarının aşırı yakın makro çekimiyle başla.
Rüzgar uğultusu eşliğinde motor çalışsın; gökyüzünde yankılanan derin ve tok bir egzoz gürlemesi duyulsun. Isı dalgalanması şehir ışıklarını flulaştırsın.
Kamera egzoz uçlarına kilitlenirken titanyum detayları ve ısı titreşimini görüntüle.

**2. Malzeme Dokusu & Alacakaranlık Makrosu:**
Ultra yakın bir makro çekime geç ve kamerayı **[MATERYAL]** yüzeyi üzerinde süzdür.
Malzemenin zengin dokusunu, katmanlarını ve Dubai ufkunun altın/mor tonlarının malzeme üzerindeki speküler yansımalarını göster.
Kamera gövde çizgilerini akıcı şekilde takip etsin.

**3. Drone İle Boşluktan Helipade Yaklaşma:**
Gökdelenin dışından, bulutların arasından hızla yükselen bir drone kamera açısına geç.
Helipad üzerinde tek başına duran aracın kaputunu, tavanını ve altındaki sonsuz sis denizini göster.
Helipadin dairesel zemin ışıklarının kaplama üzerindeki yansıması sergilensin.

**4. Önden Kahraman Çekimi & Dubai Silüeti:**
Dramatik, alçak açılı ve tamamen ortalanmış bir ön çekime geç.
Aracın farları ve gündüz LED'leri yanarak akşam karanlığını yarsın.
Ön ızgaranın merkezindeki altın kabartmalı "CHWILI" plakası arkadaki parlayan gökdelenlerin bokehi önünde net ve asil şekilde parlasın.
Araç bulutların üzerindeki tek hakim gibi konumlandırılsın.

**5. Dairesel Helipad Yörünge Çekimi:**
Helipadin dairesel sınırları boyunca 360 derece dönen akıcı ve sarsıntısız bir orbital kamera hareketi gerçekleştir.
Aracın şekillendirilmiş yan profilini, jantlarını, aerodinamik hatlarını ve şehir ışıklarının kaplama üzerinde bir nehir gibi akışını sergile.
Kamera odağı araçtayken arkadaki gökdelen silüeti yavaşça dönsün.

**6. İç Mekân & Gökyüzü Manzarası:**
Yan camdan lüks kokpitin içine doğru makro bir geçiş yap.
Özel deri direksiyonu, altın dikişli konsolu, dijital ekranları ve dışarıdaki **[MATERYAL]** ile uyumlu iç detayları göster; ön camdan 80 kat aşağıdaki şehir manzarası görünsün.
Sığ alan derinliğiyle prestiji vurgula.

**7. Arkadan Kahraman Çekimi & Boşluğa Geri Çekiliş:**
Videonun ana sekansını ortalanmış, alçak açılı bir arka çekimle tamamla.
Aracın yanan stop lambalarını, difüzörünü, egzozlarını ve arkadaki parlayan "CHWILI" plakasını göster.
Kamera aracı merkezde tutarak helipadden gökyüzü boşluğuna doğru geriye ve yukarıya doğru süzülsün.
Uzaklaştıkça helipad, araç ve Dubai'nin tüm gece silüeti tek bir nefes kesici tabloda birleşsin.

**Final Sunumu:**
Videonun sonunda bulutlar üzerindeki aracın çevresinde zarif bir sinematik orbit hareketi gerçekleştir. Son olarak etkileyici bir üç çeyrek açı kompozisyonunda kamerayı sabitle. Araç tüm sekans boyunca görsel olarak tamamen tutarlı kalmalıdır.

**Sinematografi Tarzı:**
Ultra gerçekçi 8K sinematografi, altın saat ve gece kontrastı, nefes kesici yükseklik hissi, 35mm anamorfik lens estetiği, 60 FPS çekilmiş rafine 24 FPS ağır çekim sinematik akıcılık.`
      },
      {
        id: 7,
        title: "Mod 7: Obsidian & Magma Glow (Volkanik Bazalt Krater)",
        icon: "🌋",
        desc: "Simsiyah bazalt taşları, yerdeki lav çatlakları ve akkor kızıl kor aydınlatması.",
        template: `**[ARAÇ] =** 
**[MATERYAL] =** 

Tamamı tekinsiz ve büyüleyici bir **[MATERYAL]** ile kaplanmış bir **[ARAÇ]** içeren, volkanik bazalt taşları ve lav çatlaklarıyla kaplı karanlık bir krater platosunda geçen, hiper gerçekçi, agresif ve sinematik bir tanıtım videosu oluştur.

Malzeme, aracın tüm dış gövdesini eksiksiz ve kusursuz şekilde kaplamalı; zemindeki kızıl akkor lav ışıkları ile soğuk gece gökyüzünün oluşturduğu dramatik kontrastı üzerinde taşımalıdır. Yüzey, aracın her keskin hattını doğal biçimde sarmalı, fiziksel olarak kusursuz ısı ve ışık yansımalarına sahip olmalıdır.

**Görsel ve Malzeme Detayları:**

**[MATERYAL]** kaplama son derece derin, dokunsal ve güçlü görünmelidir. Malzemenin yüzey dokusu, mikro çatlakları veya mineral katmanları, zeminden vuran kızıl magma parıltılarıyla aydınlanmalı ve kesintisiz gövde işçiliği öne çıkmalıdır.

Dış tasarımı; mat siyah volkanik taş dokulu trimler, dövme karbon detaylar, alev tonlarıyla uyumlu özel egzoz çıkışları, koyu antrasit agresif jantlar ve gizemli koyu camlarla tamamla.

Aracın hem ön hem de arka tamponunda volkanik zeminle bütünleşen, üzerinde kabartmalı ve akkor kızıl parlayan harflerle "CHWILI" yazan özel lüks tasarım bir plaka bulunmalıdır.

Aracın her bir parçası lavların içinden çıkmış bir canavar kadar güçlü, lüks ve görsel olarak kusursuz bir uyum içinde olmalıdır.

**Mekân:**

Aracı simsiyah donmuş lav ve bazalt taşlarıyla kaplı geniş bir volkanik krater platosunun merkezine yerleştir.

Zeminde derin çatlaklardan sızan akkor kırmızı ve turuncu magma parıltıları, hafif lav dumanları ve havada süzülen mikro kıvılcımlar bulunmalıdır.

Zemindeki lav çatlaklarından yükselen kızıl kor ışıklar aracın alt panelleri ve şekillendirilmiş gövdesi üzerinde dramatik gölgeler oluşturmalı; soğuk gece göğünün soluk ışığı ile zeminin cehennemi parıltısı güçlü bir chiaroscuro kontrastı yaratmalıdır.

**Sahne Sıralaması ve Kamera Hareketleri:**

**1. Magma Çatlağından Egzoza Yükseliş Çekimi:**
Videoya yerdeki akkor lav çatlağının içinden yükselen kıvılcımların aşırı yakın makro çekimiyle başla; dumanların arasından süzülerek aracın arka egzoz çıkışlarına kilitlen.
Kraterde yankılanan agresif ve hırçın bir motor marşı duyulsun, egzozdan güçlü bir homurtu ve kısa bir alev çıksın.
Kamera egzoz uçlarına yaklaşırken metalik genleşmeyi ve kızıl ışık yansımalarını görüntüle.

**2. Malzeme Dokusu & Kızıl Kor Yansıması:**
Ultra yakın bir makro çekime geç ve kamerayı **[MATERYAL]** yüzeyi üzerinde süzdür.
Malzemenin dokusunu, katmanlı derinliğini ve zemindeki magma çatlaklarının kaplama üzerinde oluşturduğu kızıl kor çizgilerini göster.
Kamera gövde kıvrımlarını keskin ve akıcı şekilde takip etsin.

**3. Krater Tepesinden Havadan Gösterim:**
Volkanik kayalıkların üzerinden araca doğru süzülen yüksek açılı bir hava çekimine geç.
Siyah krater zemininde parlayan kızıl çatlakların ortasındaki aracın kaputunu, tavanını ve özel kaplamasını göster.
Zemindeki lav desenlerinin malzeme üzerindeki organik yansıması sergilensin.

**4. Önden Yırtıcı Kahraman Çekimi:**
Dramatik, alçak açılı ve tamamen ortalanmış bir ön çekime geç.
Aracın farları ve gündüz LED'leri yanarak dumanlı krateri aydınlatsın.
Ön ızgaranın altındaki akkor parlayan "CHWILI" plakası kırmızı zemin ışıklarıyla yıkanarak net ve vahşi şekilde parlasın.
Araç karanlık kraterin mutlak hakimi gibi heybetle dursun.

**5. Lav Çatlakları Boyunca Yan Profil Takibi:**
Yerdeki lav çatlaklarının hizasından akıcı bir orbital kamera hareketi gerçekleştir.
Aracın yan profilini, agresif çamurluklarını, özel jantlarını ve alttan vuran kızıl magma ışıklarının kaplama panelleri üzerindeki dramatik yükselişini sergile.
Kamera odağını bozmadan ateş ve metalin kontrastını hissettirsin.

**6. İç Mekân & Volkanik Ambiyans Çekimi:**
Yan camdan lüks kokpitin içine doğru makro bir geçiş yap.
Konsolu, özel spor direksiyonu, göstergeleri ve dışarıdaki **[MATERYAL]** ile uyumlu kırmızı dikişli iç trim detaylarını göster; dışarıdaki lav parıltısı kabin içine süzülsün.
Sığ alan derinliğiyle el işçiliğini vurgula.

**7. Arkadan Kahraman Çekimi & Dumanlı Kapanış:**
Videonun ana sekansını ortalanmış, alçak açılı bir arka çekimle tamamla.
Aracın yanan kırmızı stop lambalarını, difüzörünü, egzozlarını ve arkadaki akkor parlayan "CHWILI" plakasını göster.
Kamera aracı merkezde tutarak yükselen volkanik dumanların arasına doğru yavaşça geriye çekilsin.
Uzaklaştıkça araç, siyah bazalt zemin ve kızıl magma çatlakları epik bir tabloda birleşsin.

**Final Sunumu:**
Videonun sonunda kraterdeki aracın çevresinde akıcı ve zarif bir sinematik orbit hareketi gerçekleştir. Son olarak etkileyici bir üç çeyrek açı kompozisyonunda kamerayı sabitle. Araç tüm sekans boyunca görsel olarak tamamen tutarlı kalmalıdır.

**Sinematografi Tarzı:**
Ultra gerçekçi 8K sinematografi, ateş ve karanlık kontrastı, fotogerçekçi ray tracing, 35mm anamorfik lens estetiği, 60 FPS çekilmiş rafine 24 FPS ağır çekim sinematik akıcılık.`
      }
    ];

    function loadSavedCarModes() {
      try {
        const saved = localStorage.getItem('mpt_car_modes');
        if (saved) {
          const parsed = JSON.parse(saved);
          if (Array.isArray(parsed) && parsed.length > 0) return parsed;
        }
      } catch (e) {
        console.warn("Storage modes error:", e);
      }
      return JSON.parse(JSON.stringify(DEFAULT_CAR_MODES));
    }

    let CAR_MODES = loadSavedCarModes();

    function saveCarModesToStorage() {
      try {
        localStorage.setItem('mpt_car_modes', JSON.stringify(CAR_MODES));
      } catch (e) {}
    }

    function selectCarVehicle(name) {
      currentCarVehicle = name;
      customCarVehicle = "";
      const inp = document.getElementById('custom-car-vehicle');
      if (inp) inp.value = "";
      renderCarVehicles();
      updateCarPromptPreview();
    }

    function setCustomVehicle(val) {
      customCarVehicle = val.trim();
      updateCarPromptPreview();
    }

    function selectCarMaterial(name) {
      currentCarMaterial = name;
      customCarMaterial = "";
      const inp = document.getElementById('custom-car-material');
      if (inp) inp.value = "";
      renderCarMaterials();
      updateCarPromptPreview();
    }

    function setCustomMaterial(val) {
      customCarMaterial = val.trim();
      updateCarPromptPreview();
    }

    function selectCarMode(id) {
      currentCarModeId = id;
      renderCarModes();
      updateCarPromptPreview();
    }

    function toggleAiVehiclesPanel() {
      const p = document.getElementById('ai-vehicles-panel');
      if (p) p.classList.toggle('hidden');
    }

    function toggleAiMaterialsPanel() {
      const p = document.getElementById('ai-materials-panel');
      if (p) p.classList.toggle('hidden');
    }

    function quickGenerateVehicles(theme) {
      const inp = document.getElementById('ai-vehicles-theme');
      if (inp) inp.value = theme;
      generateAiVehicles();
    }

    function quickGenerateMaterials(theme) {
      const inp = document.getElementById('ai-materials-theme');
      if (inp) inp.value = theme;
      generateAiMaterials();
    }

    async function generateAiVehicles() {
      const inp = document.getElementById('ai-vehicles-theme');
      const theme = (inp ? inp.value : "").trim() || "Süper Spor & Hiper Otomobiller";
      const btn = document.getElementById('btn-ai-generate-vehicles');
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin text-amber-300"></i><span>Üretiyor...</span>`;
      }
      showToast("ChatGPT yeni araç modellerini oluşturuyor...", "info");

      try {
        const res = await fetch('/api/generate-car-items', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ item_type: 'vehicles', theme: theme })
        });
        if (!res.ok) throw new Error("Sunucu hatası: " + res.status);
        const data = await res.json();
        if (data && data.vehicles && Array.isArray(data.vehicles) && data.vehicles.length > 0) {
          CAR_VEHICLES = data.vehicles;
          saveCarVehiclesToStorage();
          currentCarVehicle = CAR_VEHICLES[0].name;
          customCarVehicle = "";
          renderCarVehicles();
          updateCarPromptPreview();
          showToast(`✅ "${theme}" temalı ${CAR_VEHICLES.length} yeni araç yüklendi!`);
          const p = document.getElementById('ai-vehicles-panel');
          if (p) p.classList.add('hidden');
        } else {
          showToast("Araç listesi üretilemedi: " + (data.detail || "Geçersiz format"), "error");
        }
      } catch (e) {
        console.error("AI vehicles error:", e);
        showToast("Hata: " + e.message, "error");
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.innerHTML = `<i class="fa-solid fa-bolt text-amber-300"></i><span>Üret</span>`;
        }
      }
    }

    async function generateAiMaterials() {
      const inp = document.getElementById('ai-materials-theme');
      const theme = (inp ? inp.value : "").trim() || "Mistik Kristaller & Egzotik Materyaller";
      const btn = document.getElementById('btn-ai-generate-materials');
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin text-amber-300"></i><span>Üretiyor...</span>`;
      }
      showToast("ChatGPT yeni kaplama materyallerini oluşturuyor...", "info");

      try {
        const res = await fetch('/api/generate-car-items', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({ item_type: 'materials', theme: theme })
        });
        if (!res.ok) throw new Error("Sunucu hatası: " + res.status);
        const data = await res.json();
        if (data && data.materials && Array.isArray(data.materials) && data.materials.length > 0) {
          CAR_MATERIALS = data.materials;
          saveCarMaterialsToStorage();
          if (CAR_MATERIALS[0].items && CAR_MATERIALS[0].items.length > 0) {
            currentCarMaterial = CAR_MATERIALS[0].items[0];
          }
          customCarMaterial = "";
          renderCarMaterials();
          updateCarPromptPreview();
          showToast(`✅ "${theme}" temalı yeni kaplama grupları yüklendi!`);
          const p = document.getElementById('ai-materials-panel');
          if (p) p.classList.add('hidden');
        } else {
          showToast("Materyal listesi üretilemedi: " + (data.detail || "Geçersiz format"), "error");
        }
      } catch (e) {
        console.error("AI materials error:", e);
        showToast("Hata: " + e.message, "error");
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.innerHTML = `<i class="fa-solid fa-bolt text-amber-300"></i><span>Üret</span>`;
        }
      }
    }

    function addNewVehicleFromInput() {
      const inp = document.getElementById('custom-car-vehicle');
      const val = (inp ? inp.value : "").trim();
      if (!val) {
        showToast("Lütfen eklenecek araç modelini yazın!", "error");
        return;
      }
      if (CAR_VEHICLES.some(v => v.name.toLowerCase() === val.toLowerCase())) {
        showToast("Bu araç zaten listede mevcut!", "error");
        return;
      }
      const icons = ["🏎️", "⚡", "🏁", "🔥", "👑", "🚀", "💎", "🐎", "🐂"];
      const icon = icons[Math.floor(Math.random() * icons.length)];
      CAR_VEHICLES.unshift({ name: val, icon: icon });
      saveCarVehiclesToStorage();
      currentCarVehicle = val;
      customCarVehicle = "";
      if (inp) inp.value = "";
      renderCarVehicles();
      updateCarPromptPreview();
      showToast(`"${val}" listeye eklendi ve seçildi!`);
    }

    function deleteCarVehicle(name, e) {
      if (e && e.stopPropagation) e.stopPropagation();
      if (CAR_VEHICLES.length <= 1) {
        showToast("En az 1 araç listede bulunmalıdır!", "error");
        return;
      }
      CAR_VEHICLES = CAR_VEHICLES.filter(v => v.name !== name);
      saveCarVehiclesToStorage();
      if (currentCarVehicle === name || customCarVehicle === name) {
        currentCarVehicle = CAR_VEHICLES[0].name;
        customCarVehicle = "";
      }
      renderCarVehicles();
      updateCarPromptPreview();
      showToast(`"${name}" araç listesinden silindi.`);
    }

    function resetCarVehicles() {
      if (confirm("Araç listesini varsayılan fabrika ayarlarına sıfırlamak istiyor musunuz?")) {
        CAR_VEHICLES = JSON.parse(JSON.stringify(DEFAULT_CAR_VEHICLES));
        saveCarVehiclesToStorage();
        if (!CAR_VEHICLES.some(v => v.name === currentCarVehicle)) {
          currentCarVehicle = CAR_VEHICLES[0].name;
        }
        customCarVehicle = "";
        renderCarVehicles();
        updateCarPromptPreview();
        showToast("Araç listesi varsayılana sıfırlandı.");
      }
    }

    function addNewMaterialFromInput() {
      const inp = document.getElementById('custom-car-material');
      const val = (inp ? inp.value : "").trim();
      if (!val) {
        showToast("Lütfen eklenecek materyali yazın!", "error");
        return;
      }
      let exists = false;
      CAR_MATERIALS.forEach(g => {
        if (g.items && g.items.some(m => m.toLowerCase() === val.toLowerCase())) exists = true;
      });
      if (exists) {
        showToast("Bu materyal zaten listede mevcut!", "error");
        return;
      }
      let customGroup = CAR_MATERIALS.find(g => g.group && g.group.includes("Özel"));
      if (!customGroup) {
        customGroup = { group: "✨ Özel Eklenenler", items: [] };
        CAR_MATERIALS.unshift(customGroup);
      }
      customGroup.items.unshift(val);
      saveCarMaterialsToStorage();
      currentCarMaterial = val;
      customCarMaterial = "";
      if (inp) inp.value = "";
      renderCarMaterials();
      updateCarPromptPreview();
      showToast(`"${val}" materyali eklendi ve seçildi!`);
    }

    function deleteCarMaterial(groupTitle, matName, e) {
      if (e && e.stopPropagation) e.stopPropagation();
      let totalMats = 0;
      CAR_MATERIALS.forEach(g => totalMats += (g.items ? g.items.length : 0));
      if (totalMats <= 1) {
        showToast("En az 1 materyal listede bulunmalıdır!", "error");
        return;
      }
      CAR_MATERIALS.forEach(g => {
        if (g.group === groupTitle && g.items) {
          g.items = g.items.filter(m => m !== matName);
        }
      });
      CAR_MATERIALS = CAR_MATERIALS.filter(g => g.items && g.items.length > 0);
      saveCarMaterialsToStorage();
      if (currentCarMaterial === matName || customCarMaterial === matName) {
        if (CAR_MATERIALS.length > 0 && CAR_MATERIALS[0].items && CAR_MATERIALS[0].items.length > 0) {
          currentCarMaterial = CAR_MATERIALS[0].items[0];
        }
        customCarMaterial = "";
      }
      renderCarMaterials();
      updateCarPromptPreview();
      showToast(`"${matName}" materyali silindi.`);
    }

    function resetCarMaterials() {
      if (confirm("Materyal listesini varsayılan fabrika ayarlarına sıfırlamak istiyor musunuz?")) {
        CAR_MATERIALS = JSON.parse(JSON.stringify(DEFAULT_CAR_MATERIALS));
        saveCarMaterialsToStorage();
        currentCarMaterial = CAR_MATERIALS[0].items[0];
        customCarMaterial = "";
        renderCarMaterials();
        updateCarPromptPreview();
        showToast("Materyal listesi varsayılana sıfırlandı.");
      }
    }

    function renderCarVehicles() {
      const box = document.getElementById('car-vehicles-container');
      if (!box) return;
      box.innerHTML = '';
      CAR_VEHICLES.forEach(v => {
        const isActive = (v.name === (customCarVehicle || currentCarVehicle));
        const btn = document.createElement('div');
        btn.onclick = () => selectCarVehicle(v.name);
        btn.className = `group relative p-2 rounded-xl border text-left transition flex items-center justify-between font-bold cursor-pointer ${
          isActive 
            ? 'border-amber-500 bg-amber-950/40 text-amber-200 shadow-md' 
            : 'border-zinc-800 bg-zinc-900/70 text-zinc-300 hover:border-zinc-700 hover:text-white'
        }`;
        
        const leftDiv = document.createElement('div');
        leftDiv.className = "flex items-center gap-2 min-w-0 flex-1";
        leftDiv.innerHTML = `<span class="text-base shrink-0">${v.icon || '🏎️'}</span><span class="truncate">${escapeHtml(v.name)}</span>`;
        btn.appendChild(leftDiv);

        const delBtn = document.createElement('button');
        delBtn.type = "button";
        delBtn.title = `"${escapeHtml(v.name)}" aracını listeden kaldır`;
        delBtn.className = "text-zinc-600 hover:text-rose-400 opacity-0 group-hover:opacity-100 transition p-1 text-xs shrink-0";
        delBtn.innerHTML = '<i class="fa-solid fa-xmark"></i>';
        delBtn.onclick = (e) => {
          deleteCarVehicle(v.name, e);
        };
        btn.appendChild(delBtn);

        box.appendChild(btn);
      });
      const badge = document.getElementById('selected-car-badge');
      if (badge) badge.innerText = customCarVehicle || currentCarVehicle;
    }

    function renderCarMaterials() {
      const box = document.getElementById('car-materials-container');
      if (!box) return;
      box.innerHTML = '';
      CAR_MATERIALS.forEach(cat => {
        const groupDiv = document.createElement('div');
        groupDiv.className = "space-y-1.5";
        groupDiv.innerHTML = `<div class="text-[10px] font-bold text-zinc-400 uppercase tracking-wider">${escapeHtml(cat.group)}</div>`;
        const pills = document.createElement('div');
        pills.className = "flex flex-wrap gap-1.5";
        (cat.items || []).forEach(m => {
          const isActive = (m === (customCarMaterial || currentCarMaterial));
          const pill = document.createElement('div');
          pill.onclick = () => selectCarMaterial(m);
          pill.className = `group/m inline-flex items-center gap-1.5 px-2.5 py-1 rounded-lg border text-[11px] font-semibold transition cursor-pointer ${
            isActive 
              ? 'border-purple-500 bg-purple-950/60 text-purple-200 shadow-sm' 
              : 'border-zinc-800 bg-zinc-900/60 text-zinc-300 hover:border-zinc-700 hover:text-white'
          }`;
          
          const labelSpan = document.createElement('span');
          labelSpan.innerText = m;
          pill.appendChild(labelSpan);

          const delBtn = document.createElement('button');
          delBtn.type = "button";
          delBtn.title = `"${escapeHtml(m)}" materyalini kaldır`;
          delBtn.className = "text-zinc-600 hover:text-rose-400 opacity-0 group-hover/m:opacity-100 transition text-[10px] ml-0.5";
          delBtn.innerHTML = '<i class="fa-solid fa-xmark"></i>';
          delBtn.onclick = (e) => {
            deleteCarMaterial(cat.group, m, e);
          };
          pill.appendChild(delBtn);

          pills.appendChild(pill);
        });
        groupDiv.appendChild(pills);
        box.appendChild(groupDiv);
      });
      const badge = document.getElementById('selected-material-badge');
      if (badge) badge.innerText = customCarMaterial || currentCarMaterial;
    }

    function deleteCarMode(id, e) {
      if (e && e.stopPropagation) e.stopPropagation();
      if (CAR_MODES.length <= 1) {
        showToast("En az 1 sahne modu listede bulunmalıdır!", "error");
        return;
      }
      const target = CAR_MODES.find(m => m.id === id);
      const title = target ? target.title : `Mod ${id}`;
      if (!confirm(`"${title}" sahne modunu silmek istediğinizden emin misiniz?`)) {
        return;
      }
      CAR_MODES = CAR_MODES.filter(m => m.id !== id);
      saveCarModesToStorage();
      if (currentCarModeId === id) {
        currentCarModeId = CAR_MODES[0].id;
      }
      renderCarModes();
      updateCarPromptPreview();
      showToast(`"${title}" silindi.`);
    }

    function resetCarModes() {
      if (confirm("Tüm modları varsayılan 7 orijinal moda sıfırlamak istiyor musunuz? (Özel oluşturduğunuz modlar silinecektir)")) {
        CAR_MODES = JSON.parse(JSON.stringify(DEFAULT_CAR_MODES));
        saveCarModesToStorage();
        currentCarModeId = CAR_MODES[0].id;
        renderCarModes();
        updateCarPromptPreview();
        showToast("Tüm modlar varsayılan listeye sıfırlandı.");
      }
    }

    function switchCarModeAiTab(tab) {
      const pEdit = document.getElementById('panel-ai-edit-mode');
      const pNew = document.getElementById('panel-ai-new-mode');
      const bEdit = document.getElementById('btn-tab-edit-mode');
      const bNew = document.getElementById('btn-tab-new-mode');

      if (tab === 'edit') {
        if (pEdit) pEdit.classList.remove('hidden');
        if (pNew) pNew.classList.add('hidden');
        if (bEdit) bEdit.className = "flex-1 py-1.5 rounded-lg text-xs font-bold transition flex items-center justify-center gap-1.5 bg-purple-600 text-white shadow";
        if (bNew) bNew.className = "flex-1 py-1.5 rounded-lg text-xs font-bold transition flex items-center justify-center gap-1.5 text-zinc-400 hover:text-white";
      } else {
        if (pEdit) pEdit.classList.add('hidden');
        if (pNew) pNew.classList.remove('hidden');
        if (bNew) bNew.className = "flex-1 py-1.5 rounded-lg text-xs font-bold transition flex items-center justify-center gap-1.5 bg-purple-600 text-white shadow";
        if (bEdit) bEdit.className = "flex-1 py-1.5 rounded-lg text-xs font-bold transition flex items-center justify-center gap-1.5 text-zinc-400 hover:text-white";
      }
    }

    function openAiEditForMode(id, e) {
      if (e && e.stopPropagation) e.stopPropagation();
      selectCarMode(id);
      switchCarModeAiTab('edit');
      const genBox = document.getElementById('car-ai-generator-box');
      if (genBox) genBox.scrollIntoView({ behavior: 'smooth', block: 'center' });
      const inp = document.getElementById('car-ai-edit-instruction');
      if (inp) inp.focus();
    }

    function quickTweakMode(instruction) {
      const inp = document.getElementById('car-ai-edit-instruction');
      if (inp) inp.value = instruction;
      modifyCurrentCarMode();
    }

    async function modifyCurrentCarMode() {
      const currentMode = CAR_MODES.find(m => m.id === currentCarModeId) || CAR_MODES[0];
      const inp = document.getElementById('car-ai-edit-instruction');
      const instruction = (inp ? inp.value : "").trim();
      if (!instruction) {
        showToast("Lütfen modda yapılmasını istediğiniz düzenlemeyi yazın!", "error");
        return;
      }

      const btn = document.getElementById('btn-modify-car-mode');
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin text-amber-300"></i><span>ChatGPT Modu Düzenliyor...</span>`;
      }
      showToast("ChatGPT modu istekleriniz doğrultusunda güncelliyor...", "info");

      try {
        const res = await fetch('/api/modify-car-mode', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            current_prompt: currentMode.template,
            instruction: instruction,
            mode_title: currentMode.title
          })
        });
        if (!res.ok) {
          let errDetail = `Hata (${res.status})`;
          try { const errData = await res.json(); if (errData.detail) errDetail = errData.detail; } catch(_) {}
          throw new Error(errDetail);
        }
        const data = await res.json();
        if (!data || !data.modified_prompt) {
          throw new Error("Geçersiz yanıt alındı.");
        }

        currentMode.template = data.modified_prompt;
        saveCarModesToStorage();
        renderCarModes();
        updateCarPromptPreview();
        showToast(`✅ "${currentMode.title}" başarıyla güncellendi!`);
        if (inp) inp.value = "";
      } catch (err) {
        console.error("Modify mode error:", err);
        showToast("Mod düzenlenemedi: " + err.message, "error");
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.innerHTML = `<i class="fa-solid fa-wand-magic-sparkles text-amber-300"></i><span>ChatGPT ile Bu Modu Güncelle</span>`;
        }
      }
    }

    function toggleManualPromptEdit() {
      const viewContainer = document.getElementById('car-prompt-view-container');
      const editContainer = document.getElementById('car-prompt-edit-container');
      const editArea = document.getElementById('car-prompt-edit-textarea');
      const btnLabel = document.getElementById('btn-manual-edit-label');
      const currentMode = CAR_MODES.find(m => m.id === currentCarModeId) || CAR_MODES[0];

      if (editContainer && editContainer.classList.contains('hidden')) {
        editContainer.classList.remove('hidden');
        if (viewContainer) viewContainer.classList.add('hidden');
        if (editArea) editArea.value = currentMode.template;
        if (btnLabel) btnLabel.innerText = "Düzenlemeyi Kapat";
      } else {
        cancelManualPromptEdit();
      }
    }

    function cancelManualPromptEdit() {
      const viewContainer = document.getElementById('car-prompt-view-container');
      const editContainer = document.getElementById('car-prompt-edit-container');
      const btnLabel = document.getElementById('btn-manual-edit-label');

      if (editContainer) editContainer.classList.add('hidden');
      if (viewContainer) viewContainer.classList.remove('hidden');
      if (btnLabel) btnLabel.innerText = "Elle Düzenle";
    }

    function saveManualPromptEdit() {
      const editArea = document.getElementById('car-prompt-edit-textarea');
      const currentMode = CAR_MODES.find(m => m.id === currentCarModeId) || CAR_MODES[0];
      const newText = (editArea ? editArea.value : "").trim();
      if (!newText) {
        showToast("Prompt şablonu boş bırakılamaz!", "error");
        return;
      }
      currentMode.template = newText;
      saveCarModesToStorage();
      cancelManualPromptEdit();
      updateCarPromptPreview();
      showToast("✅ Mod şablonu elle güncellendi ve kaydedildi!");
    }

    function renderCarModes() {
      const box = document.getElementById('car-modes-container');
      if (!box) return;
      box.innerHTML = '';
      CAR_MODES.forEach(m => {
        const isActive = (m.id === currentCarModeId);
        const card = document.createElement('div');
        card.onclick = () => selectCarMode(m.id);
        card.className = `group/card relative p-2.5 rounded-xl border cursor-pointer transition flex items-start gap-2.5 ${
          isActive 
            ? 'border-emerald-500 bg-emerald-950/30 text-white shadow-lg' 
            : 'border-zinc-800 bg-zinc-900/50 text-zinc-400 hover:border-zinc-700 hover:text-zinc-200'
        }`;
        card.innerHTML = `
          <div class="text-lg shrink-0 mt-0.5">${m.icon || '🎬'}</div>
          <div class="flex-1 min-w-0 pr-12">
            <div class="font-extrabold text-xs text-white leading-snug flex items-center gap-1.5">
              <span class="truncate">${escapeHtml(m.title)}</span>
              ${isActive ? '<i class="fa-solid fa-circle-check text-emerald-400 text-xs shrink-0"></i>' : ''}
            </div>
            <div class="text-[10px] text-zinc-400 truncate mt-0.5">${escapeHtml(m.desc || '')}</div>
          </div>
          <div class="absolute right-2 top-2 flex items-center gap-1 opacity-0 group-hover/card:opacity-100 transition">
            <button type="button" title="Bu modu AI ile düzenle" onclick="openAiEditForMode(${m.id}, event)"
                    class="p-1.5 rounded-lg text-zinc-400 hover:text-purple-300 hover:bg-zinc-800 text-xs transition">
              <i class="fa-solid fa-wand-magic-sparkles text-amber-300"></i>
            </button>
            <button type="button" title="Bu modu sil" onclick="deleteCarMode(${m.id}, event)"
                    class="p-1.5 rounded-lg text-zinc-500 hover:text-rose-400 hover:bg-zinc-800 text-xs transition">
              <i class="fa-solid fa-trash-can"></i>
            </button>
          </div>
        `;
        box.appendChild(card);
      });
      const badge = document.getElementById('modes-count-badge');
      if (badge) badge.innerText = `${CAR_MODES.length} Hazır Mod`;

      const targetTitleEl = document.getElementById('ai-edit-mode-target-title');
      const activeMode = CAR_MODES.find(m => m.id === currentCarModeId) || CAR_MODES[0];
      if (targetTitleEl && activeMode) {
        targetTitleEl.innerText = activeMode.title;
      }
    }

    function updateCarPromptPreview() {
      const mode = CAR_MODES.find(m => m.id === currentCarModeId) || CAR_MODES[0];
      const vehicle = customCarVehicle || currentCarVehicle || "Audi RS7 Sportback";
      const material = customCarMaterial || currentCarMaterial || "Ham Ametist Kristalleri";

      let text = mode.template;
      text = text.replaceAll("**[ARAÇ] =**", `**[ARAÇ] = ${vehicle}**`);
      text = text.replaceAll("**[MATERYAL] =**", `**[MATERYAL] = ${material}**`);
      text = text.replaceAll("[ARAÇ]", vehicle);
      text = text.replaceAll("[MATERYAL]", material);

      const codeBox = document.getElementById('car-prompt-text');
      if (codeBox) codeBox.innerText = text;

      const titleEl = document.getElementById('preview-mode-title');
      if (titleEl) titleEl.innerText = mode.title;

      const bCar = document.getElementById('badge-car-name');
      if (bCar) bCar.innerHTML = `<i class="fa-solid fa-car text-rose-400"></i> <span>${vehicle}</span>`;

      const bMat = document.getElementById('badge-material-name');
      if (bMat) bMat.innerHTML = `<i class="fa-solid fa-gem text-purple-400"></i> <span>${material}</span>`;

      const sCarBadge = document.getElementById('selected-car-badge');
      if (sCarBadge) sCarBadge.innerText = vehicle;

      const sMatBadge = document.getElementById('selected-material-badge');
      if (sMatBadge) sMatBadge.innerText = material;

      const targetTitleEl = document.getElementById('ai-edit-mode-target-title');
      if (targetTitleEl && mode) {
        targetTitleEl.innerText = mode.title;
      }

      // If manual edit area is open, keep its value synced if not dirty
      const editContainer = document.getElementById('car-prompt-edit-container');
      const editArea = document.getElementById('car-prompt-edit-textarea');
      if (editContainer && !editContainer.classList.contains('hidden') && editArea) {
        editArea.value = mode.template;
      }

      // Update local TR & EN viral captions and hashtags
      updateCarCaptionsLocal(vehicle, material, mode.title);
    }

    function copyCarPrompt() {
      const codeBox = document.getElementById('car-prompt-text');
      if (!codeBox || !codeBox.innerText) return;
      navigator.clipboard.writeText(codeBox.innerText);
      showToast("Tüm CarTok promptu panoya kopyalandı! Kling AI veya Sora'ya yapıştırabilirsiniz.");
    }

    function extractCarTags(vehicle, material) {
      const v = (vehicle || "").trim();
      const m = (material || "").trim();

      // Clean material tag: remove parentheses and non-alphanumeric chars
      const matClean = m.replace(/[()]/g, ' ').split(/\\s+/).filter(w => w.length > 2);
      const matTag = matClean[0] ? matClean[0].toLowerCase().replace(/[^a-z0-9ğüşıöç]/gi, '') : 'customwrap';

      const vClean = v.replace(/[^a-zA-Z0-9\\s]/g, '').trim();
      const vParts = vClean.split(/\\s+/);
      const brand = (vParts[0] || "car").toLowerCase();
      const model = vParts.slice(1).join('').toLowerCase();
      const brandModel = (brand + (vParts[1] || '')).toLowerCase();

      const trTags = `#chwilispec #cartok #araba #${brand} ${model ? '#' + model : ''} ${brandModel && brandModel !== brand && brandModel !== model ? '#' + brandModel : ''} #${matTag} #supercar #arabalar #kesfet #fyp #viral #otomobil`.replace(/\\s+/g, ' ').trim();
      const enTags = `#chwilispec #cartok #${brand} ${model ? '#' + model : ''} ${brandModel && brandModel !== brand && brandModel !== model ? '#' + brandModel : ''} #${matTag} #supercar #hypercar #carsofinstagram #bespoke #luxurycars #fyp #viral`.replace(/\\s+/g, ' ').trim();

      return { trTags, enTags };
    }

    function updateCarCaptionsLocal(vehicle, material, modeTitle) {
      const v = vehicle || customCarVehicle || currentCarVehicle || "Audi RS7 Sportback";
      const m = material || customCarMaterial || currentCarMaterial || "Ham Ametist Kristalleri";

      const { trTags, enTags } = extractCarTags(v, m);

      const trTemplates = [
        `Böyle bir ${v} gördünüz mü? ${m} özel kaplama ve CHWILI plaka ile 1 of 1 bespoke canavar! 💎🏎️\n\n10 üzerinden puanınız kaç? Yorumlarda buluşalım! 👇`,
        `1 of 1 Bespoke Canavar! 🔥 ${m} kaplama ${v} hakkında ne düşünüyorsunuz?\n\nBu arabaya sahip olsanız ilk nereye sürerdiniz? Yorumları görelim! 💬👇`,
        `Dünyada tek! 👑 Özel ${m} gövde ve CHWILI imzasıyla ${v} karşınızda.\n\nFavori renginiz ve puanınız nedir? 1-10 arası oylayın! ⚡🏁`,
        `Bu araba başka bir seviye! 🌪️ ${v} + ${m} kombinasyonu sizce nasıl olmuş?\n\nBunu garajınıza koyar mıydınız? Yorumlarda tartışalım! 👇🔥`
      ];

      const enTemplates = [
        `Have you ever seen a ${v} like this? 1 of 1 bespoke build wrapped in pure ${m} with custom CHWILI plate! 💎🏎️\n\nRate this spec from 1 to 10 in the comments! 👇`,
        `Ultimate dream spec! 🔥 Would you daily drive this ${v} in ${m}?\n\nWhere is the first place you're taking this? Let me know below! 💬👇`,
        `1 of 1 Bespoke Masterpiece! 👑 The iconic ${v} finished in stunning ${m} with signature CHWILI plates.\n\nDrop your honest rating 1-10! ⚡🏁`,
        `Is this the cleanest ${v} build ever? 🌪️ That ${m} finish hits different under the studio lights.\n\nWould you take the keys? Comment below! 👇🔥`
      ];

      const seed = Math.abs(v.split('').reduce((acc, c) => acc + c.charCodeAt(0), 0));
      const idx = seed % trTemplates.length;

      const captionTrEl = document.getElementById('car-caption-tr');
      const tagsTrEl = document.getElementById('car-tags-tr');
      const captionEnEl = document.getElementById('car-caption-en');
      const tagsEnEl = document.getElementById('car-tags-en');

      if (captionTrEl) captionTrEl.value = trTemplates[idx];
      if (tagsTrEl) tagsTrEl.innerText = trTags;
      if (captionEnEl) captionEnEl.value = enTemplates[idx];
      if (tagsEnEl) tagsEnEl.innerText = enTags;
    }

    function copyCaptionOnly(lang) {
      const el = document.getElementById(lang === 'tr' ? 'car-caption-tr' : 'car-caption-en');
      if (!el || !el.value) return;
      navigator.clipboard.writeText(el.value);
      showToast(lang === 'tr' ? "🇹🇷 Türkçe başlık metni kopyalandı!" : "🇬🇧 English caption copied!");
    }

    function copyTagsOnly(lang) {
      const el = document.getElementById(lang === 'tr' ? 'car-tags-tr' : 'car-tags-en');
      if (!el || !el.innerText) return;
      navigator.clipboard.writeText(el.innerText);
      showToast(lang === 'tr' ? "🇹🇷 Türkçe etiketler kopyalandı!" : "🇬🇧 English hashtags copied!");
    }

    function copyFullPack(lang) {
      const captionEl = document.getElementById(lang === 'tr' ? 'car-caption-tr' : 'car-caption-en');
      const tagsEl = document.getElementById(lang === 'tr' ? 'car-tags-tr' : 'car-tags-en');
      if (!captionEl || !tagsEl) return;
      const fullText = `${captionEl.value.trim()}\n\n${tagsEl.innerText.trim()}`;
      navigator.clipboard.writeText(fullText);
      showToast(lang === 'tr' ? "🇹🇷 Türkçe Paket (Başlık + Etiket) kopyalandı!" : "🇬🇧 English Pack (Caption + Tags) copied!");
    }

    async function generateAiCarCaptions() {
      const vehicle = customCarVehicle || currentCarVehicle || "Audi RS7 Sportback";
      const material = customCarMaterial || currentCarMaterial || "Ham Ametist Kristalleri";
      const activeMode = CAR_MODES.find(m => m.id === currentCarModeId) || CAR_MODES[0];
      const modeTitle = activeMode ? activeMode.title : "";

      const btn = document.getElementById('btn-ai-captions');
      const btnText = document.getElementById('btn-ai-captions-text');
      if (btn) {
        btn.disabled = true;
        if (btnText) btnText.innerText = "ChatGPT Başlıkları Yazıyor...";
      }
      showToast("ChatGPT viral başlık ve etiketleri hazırlıyor...", "info");

      try {
        const res = await fetch('/api/generate-car-captions', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            vehicle: vehicle,
            material: material,
            mode_title: modeTitle
          })
        });

        if (!res.ok) {
          let errDetail = `Hata (${res.status})`;
          try { const d = await res.json(); if (d.detail) errDetail = d.detail; } catch (_) {}
          throw new Error(errDetail);
        }

        const data = await res.json();
        if (data.caption_tr) {
          const cTr = document.getElementById('car-caption-tr');
          if (cTr) cTr.value = data.caption_tr;
        }
        if (data.tags_tr) {
          const tTr = document.getElementById('car-tags-tr');
          if (tTr) tTr.innerText = data.tags_tr;
        }
        if (data.caption_en) {
          const cEn = document.getElementById('car-caption-en');
          if (cEn) cEn.value = data.caption_en;
        }
        if (data.tags_en) {
          const tEn = document.getElementById('car-tags-en');
          if (tEn) tEn.innerText = data.tags_en;
        }

        showToast("✅ ChatGPT viral başlık ve etiketleri başarıyla güncelledi!");
      } catch (err) {
        showToast("Başlık üretilemedi: " + err.message, "error");
      } finally {
        if (btn) {
          btn.disabled = false;
          if (btnText) btnText.innerText = "🤖 AI ile Yeni Başlıklar";
        }
      }
    }

    async function generateNewCarMode() {
      const ideaInput = document.getElementById('car-ai-idea');
      const idea = (ideaInput ? ideaInput.value : "").trim();
      if (!idea) {
        showToast("Lütfen aklınızdaki sahne/mekan fikrini yazın!", "error");
        return;
      }
      const btn = document.getElementById('btn-generate-car-mode');
      if (btn) {
        btn.disabled = true;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin text-amber-300"></i><span>ChatGPT Yeni Modu Yazıyor...</span>`;
      }
      showToast("ChatGPT yeni sahne modunu oluşturuyor...", "info");
      
      try {
        const res = await fetch('/api/generate-car-mode', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({
            user_idea: idea,
            vehicle: customCarVehicle || currentCarVehicle,
            material: customCarMaterial || currentCarMaterial
          })
        });
        if (!res.ok) {
          let errDetail = `Hata (${res.status})`;
          try { const errData = await res.json(); if (errData.detail) errDetail = errData.detail; } catch(_) {}
          throw new Error(errDetail);
        }
        const data = await res.json();
        const newId = Date.now();
        const firstLine = (data.mode_prompt || "").split(String.fromCharCode(10))[0] || "";
        const titleText = (firstLine.includes("Mod") ? firstLine : `Mod: ${idea.slice(0, 25)}...`).replace(/[*#]/g, '').trim();
        const newMode = {
          id: newId,
          title: titleText,
          icon: "✨",
          desc: idea.slice(0, 65) + "...",
          template: data.mode_prompt
        };
        CAR_MODES.push(newMode);
        saveCarModesToStorage();
        currentCarModeId = newId;
        renderCarModes();
        updateCarPromptPreview();
        showToast(`✅ Yeni mod (${newMode.title}) başarıyla oluşturuldu!`);
        ideaInput.value = "";
      } catch (err) {
        showToast("Mod üretilemedi: " + err.message, "error");
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.innerHTML = `<i class="fa-solid fa-plus text-amber-300"></i><span>ChatGPT ile 7 Sahneli Yeni Mod Üret</span>`;
        }
      }
    }

    function initCarStudio() {
      if (!CAR_VEHICLES.some(v => v.name === currentCarVehicle) && CAR_VEHICLES.length > 0) {
        currentCarVehicle = CAR_VEHICLES[0].name;
      }
      let matExists = false;
      CAR_MATERIALS.forEach(g => {
        if (g.items && g.items.includes(currentCarMaterial)) matExists = true;
      });
      if (!matExists && CAR_MATERIALS.length > 0 && CAR_MATERIALS[0].items && CAR_MATERIALS[0].items.length > 0) {
        currentCarMaterial = CAR_MATERIALS[0].items[0];
      }
      if (!CAR_MODES.some(m => m.id === currentCarModeId) && CAR_MODES.length > 0) {
        currentCarModeId = CAR_MODES[0].id;
      }
      renderCarVehicles();
      renderCarMaterials();
      renderCarModes();
      updateCarPromptPreview();
    }

    const NICHES_DATA = {
      tarih: {
        title: "Tarih Nişini ve Kategorisini Seçin",
        subtitle: "Her kategori izleyicilerin psikolojik merak dürtüsünü tetikleyecek şekilde eğitilmiştir.",
        btnText: "5 Viral Tarih Fikri Bul & Puanla",
        placeholder: "Özel bir tarihi olay araştırmak istiyorsanız yazın (Örn: 1518 Dans Salgını, Dyatlov Geçidi, Vlad Tepeş)...",
        badge: '<span class="w-2 h-2 rounded-full bg-rose-500"></span><span>🏛️ Tarihsel Kaos Modu Aktif</span>',
        badgeClass: 'text-xs px-3 py-1 rounded-full bg-rose-950/60 border border-rose-800/60 text-rose-300 font-semibold flex items-center gap-1.5',
        categories: [
          { name: 'Karanlık & Korkunç Olaylar', icon: '🩸', short: 'Karanlık & Korkunç', desc: 'Veba, ritüeller, gizemler' },
          { name: 'Tuhaf & Saçma Savaşlar', icon: '⚔️', short: 'Tuhaf Savaşlar', desc: 'Kendi ordusunu vuranlar' },
          { name: 'Deli Hükümdarlar & Entrikalar', icon: '👑', short: 'Deli Hükümdarlar', desc: 'Akılalmaz çılgınlıklar' },
          { name: 'Gizemli Kayıplar & Lanetler', icon: '🚢', short: 'Gizemli Kayıplar', desc: 'İz bırakmadan yok olanlar' },
          { name: 'Tehlikeli Deneyler & Tıbbi Hatalar', icon: '🧪', short: 'Korkunç Deneyler', desc: 'Tarihin karanlık tıbbı' },
          { name: 'Antik Çağ Sırları & Yasak Bilgiler', icon: '🏛️', short: 'Antik Sırlar', desc: 'Mısır, Roma, Sümer' }
        ]
      },
      korku: {
        title: "Korku & Paranormal Kategorisini Seçin",
        subtitle: "Her kategori izleyicilerin tüylerini diken diken edecek ve ekrana kilitleyecek psikolojik korku ögeleri içerir.",
        btnText: "5 Viral Korku Fikri Bul & Puanla",
        placeholder: "Özel bir korku/paranormal konu araştırmak istiyorsanız yazın (Örn: Dyatlov Geçidi Laneti, Backrooms, Cursed VHS, Robert Bebek)...",
        badge: '<span class="w-2 h-2 rounded-full bg-purple-500"></span><span>💀 Korku & Paranormal Modu Aktif</span>',
        badgeClass: 'text-xs px-3 py-1 rounded-full bg-purple-950/60 border border-purple-800/60 text-purple-300 font-semibold flex items-center gap-1.5',
        categories: [
          { name: 'Gerçek Yaşanmış Korkunç Olaylar', icon: '👁️', short: 'Gerçek Yaşanmış', desc: 'Tanıkların dehşet anıları' },
          { name: 'Şehir Efsaneleri & Creepypasta', icon: '🕯️', short: 'Şehir Efsaneleri', desc: 'Karanlık halk kabusları' },
          { name: 'Lanetli & Terk Edilmiş Yerler', icon: '🏚️', short: 'Lanetli Mekanlar', desc: 'Girenlerin çıkamadığı yerler' },
          { name: 'Paranormal & Açıklanamayan Varlıklar', icon: '👻', short: 'Paranormal Varlıklar', desc: 'Açıklanamayan gölgeler' },
          { name: 'Karanlık Web & Dijital Korku', icon: '💻', short: 'Dijital Korku & Kasetler', desc: 'Kayıp kasetler, şifreler' },
          { name: 'Korkunç Mitoloji & Yaratıklar', icon: '🐺', short: 'Mitoloji & Yaratıklar', desc: 'Wendigo, cinler, canavarlar' }
        ]
      }
    };

    function selectNiche(niche) {
      currentNiche = niche;
      const tBtn = document.getElementById('niche-btn-tarih');
      const kBtn = document.getElementById('niche-btn-korku');
      const aBtn = document.getElementById('niche-btn-arac');
      const badge = document.getElementById('niche-badge');
      const heading = document.getElementById('niche-heading');
      const subheading = document.getElementById('niche-subheading');
      const btnIdeasText = document.getElementById('btn-generate-ideas-text');
      const customTopic = document.getElementById('custom-topic');

      const viewIdeas = document.getElementById('view-ideas');
      const viewScript = document.getElementById('view-script');
      const viewCar = document.getElementById('view-car-studio');

      if (niche === 'arac') {
        if (aBtn) aBtn.className = "px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-amber-600 via-orange-600 to-rose-600 text-white shadow";
        if (tBtn) tBtn.className = "px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white";
        if (kBtn) kBtn.className = "px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white";
        if (badge) {
          badge.className = "text-xs px-3 py-1 rounded-full bg-amber-950/60 border border-amber-800/60 text-amber-300 font-semibold flex items-center gap-1.5";
          badge.innerHTML = '<span class="w-2 h-2 rounded-full bg-amber-400"></span><span>🏎️ CarTok Lüks Kaplama Modu Aktif</span>';
        }
        if (viewIdeas) viewIdeas.classList.add('hidden');
        if (viewScript) viewScript.classList.add('hidden');
        if (viewCar) viewCar.classList.remove('hidden');
        initCarStudio();
        return;
      }

      // If tarih or korku
      if (viewCar) viewCar.classList.add('hidden');
      if (viewIdeas) viewIdeas.classList.remove('hidden');
      if (viewScript) viewScript.classList.add('hidden');
      if (aBtn) aBtn.className = "px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white";

      const data = NICHES_DATA[niche];

      if (niche === 'tarih') {
        if (tBtn) tBtn.className = "px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-rose-600 to-amber-600 text-white shadow";
        if (kBtn) kBtn.className = "px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white";
      } else {
        if (kBtn) kBtn.className = "px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-purple-600 to-rose-600 text-white shadow";
        if (tBtn) tBtn.className = "px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white";
      }

      if (badge) {
        badge.className = data.badgeClass;
        badge.innerHTML = data.badge;
      }
      if (heading) {
        heading.innerHTML = `<i class="fa-solid fa-compass ${niche === 'korku' ? 'text-purple-500' : 'text-rose-500'}"></i><span>${data.title}</span>`;
      }
      if (subheading) {
        subheading.innerText = data.subtitle;
      }
      if (btnIdeasText) {
        btnIdeasText.innerText = data.btnText;
      }
      if (customTopic) {
        customTopic.placeholder = data.placeholder;
      }

      currentCategory = data.categories[0].name;
      renderCategories();
    }

    function renderCategories() {
      const container = document.getElementById('categories-container');
      if (!container) return;
      const cats = NICHES_DATA[currentNiche].categories;
      container.innerHTML = '';
      
      const activeBorderClass = currentNiche === 'korku' ? 'border-purple-500' : 'border-rose-500';
      const activeBgClass = currentNiche === 'korku' ? 'bg-purple-950/40' : 'bg-rose-950/40';

      cats.forEach((cat, idx) => {
        const isActive = (cat.name === currentCategory) || (!currentCategory && idx === 0);
        const btn = document.createElement('button');
        btn.onclick = () => setCategory(cat.name, btn);
        btn.className = `cat-btn p-3 rounded-xl border text-left transition shadow ${
          isActive 
            ? `active ${activeBorderClass} ${activeBgClass} text-white` 
            : 'border-zinc-800 bg-zinc-900/60 text-zinc-300 hover:border-zinc-700'
        }`;
        btn.innerHTML = `
          <div class="text-base mb-1">${cat.icon}</div>
          <div class="font-bold">${cat.short}</div>
          <div class="text-[10px] text-zinc-400">${cat.desc}</div>
        `;
        container.appendChild(btn);
      });
    }

    function selectIdeaByIndex(idx) {
      if (!currentLoadedIdeas || !currentLoadedIdeas[idx]) return;
      const item = currentLoadedIdeas[idx];
      const title = item.title || '';
      const concept = (item.summary || '') + (item.hook ? (' Kanca: ' + item.hook) : '');
      selectAndGenerateScript(title, concept);
    }

    function switchTab(tab) {
      const vIdeas = document.getElementById('view-ideas');
      const vScript = document.getElementById('view-script');
      const vCar = document.getElementById('view-car-studio');
      const bIdeas = document.getElementById('tab-btn-ideas');
      const bScript = document.getElementById('tab-btn-script');

      if (vCar) vCar.classList.add('hidden');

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
      const activeBorderClass = currentNiche === 'korku' ? 'border-purple-500' : 'border-rose-500';
      const activeBgClass = currentNiche === 'korku' ? 'bg-purple-950/40' : 'bg-rose-950/40';

      document.querySelectorAll('.cat-btn').forEach(btn => {
        btn.classList.remove('active', 'border-rose-500', 'bg-rose-950/40', 'border-purple-500', 'bg-purple-950/40', 'text-white');
        btn.classList.add('border-zinc-800', 'bg-zinc-900/60', 'text-zinc-300');
      });
      el.classList.remove('border-zinc-800', 'bg-zinc-900/60', 'text-zinc-300');
      el.classList.add('active', activeBorderClass, activeBgClass, 'text-white');
    }

    async function checkStatus() {
      try {
        const res = await fetch('/api/status?_t=' + Date.now(), { cache: 'no-store' });
        if (!res.ok) throw new Error("Status failed: " + res.status);
        const data = await res.json();
        
        updatePill('status-codex', !!data.codex_bridge, 'ChatGPT (8765)');
        updatePill('status-fooocus', !!data.fooocus, 'Fooocus RTX (7865)');
        updatePill('status-mpt', !!data.moneyprinter, 'MPT (8501)');
      } catch(e) {
        console.warn("Status check failed:", e);
        updatePill('status-codex', false, 'ChatGPT (8765)');
        updatePill('status-fooocus', false, 'Fooocus RTX (7865)');
        updatePill('status-mpt', false, 'MPT (8501)');
      }
    }

    function updatePill(id, isOk, label) {
      const el = document.getElementById(id);
      if (!el) return;
      if (isOk) {
        el.className = "flex items-center space-x-1.5 px-3 py-1.5 rounded-full font-semibold transition-all";
        el.style.backgroundColor = "rgba(6, 78, 59, 0.45)";
        el.style.borderColor = "#059669";
        el.style.borderWidth = "1px";
        el.style.borderStyle = "solid";
        el.style.color = "#34d399";
        el.innerHTML = `<span style="width:8px; height:8px; border-radius:9999px; background-color:#34d399; box-shadow:0 0 10px #34d399; display:inline-block;"></span><span>${label}</span>`;
      } else {
        el.className = "flex items-center space-x-1.5 px-3 py-1.5 rounded-full transition-all";
        el.style.backgroundColor = "#18181b";
        el.style.borderColor = "#27272a";
        el.style.borderWidth = "1px";
        el.style.borderStyle = "solid";
        el.style.color = "#71717a";
        el.innerHTML = `<span style="width:8px; height:8px; border-radius:9999px; background-color:#52525b; display:inline-block;"></span><span>${label}</span>`;
      }
    }

    setInterval(checkStatus, 5000);
    checkStatus();

    function updatePacingCalculation() {
      const dur = parseInt(document.getElementById('video-duration').value) || 45;
      const pace = parseInt(document.getElementById('clip-pace').value) || 4;
      const scenes = Math.max(4, Math.round(dur / pace));
      const el = document.getElementById('pacing-calc-text');
      if (el) {
        el.innerText = `${dur} sn video ÷ ${pace} sn = ${scenes} Sahne & Fooocus Görseli`;
      }
    }

    function getTierStyle(score, tier) {
      const t = (tier || '').toUpperCase();
      if (t.includes('S+') || (t.includes('S') && !t.includes('A')) || score >= 90) {
        return {
          wrap: 'bg-gradient-to-r from-amber-500/20 to-rose-500/20 border-amber-500/40 text-amber-300',
          icon: 'fa-solid fa-trophy text-amber-400',
          badge: 'bg-amber-600 text-white',
          name: 'S Tier'
        };
      } else if (t.includes('A') || score >= 80) {
        return {
          wrap: 'bg-gradient-to-r from-emerald-500/20 to-teal-500/20 border-emerald-500/40 text-emerald-300',
          icon: 'fa-solid fa-star text-emerald-400',
          badge: 'bg-emerald-600 text-white',
          name: 'A Tier'
        };
      } else if (t.includes('B') || score >= 70) {
        return {
          wrap: 'bg-gradient-to-r from-blue-500/20 to-indigo-500/20 border-blue-500/40 text-blue-300',
          icon: 'fa-solid fa-bullseye text-blue-400',
          badge: 'bg-blue-600 text-white',
          name: 'B Tier'
        };
      } else {
        return {
          wrap: 'bg-zinc-800/80 border-zinc-700 text-zinc-300',
          icon: 'fa-solid fa-circle-exclamation text-zinc-400',
          badge: 'bg-zinc-700 text-zinc-200',
          name: 'C Tier'
        };
      }
    }

    async function generateIdeas() {
      const btn = document.getElementById('btn-generate-ideas');
      const topic = document.getElementById('custom-topic').value.trim();
      const container = document.getElementById('ideas-container');
      const isHorror = currentNiche === 'korku';
      
      btn.disabled = true;
      btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin text-amber-300"></i><span>${isHorror ? 'Korku Fikirleri Taranıyor...' : 'Tarih Fikirleri Taranıyor...'}</span>`;
      
      container.innerHTML = `
        <div class="md:col-span-2 glass-panel rounded-2xl p-16 text-center text-zinc-400">
          <i class="fa-solid fa-circle-notch fa-spin text-3xl ${isHorror ? 'text-purple-500' : 'text-rose-500'} mb-3"></i>
          <h4 class="text-sm font-bold text-white">${isHorror ? 'Korku & Paranormal Arşivleri Taranıyor...' : 'Tarihin En Şok Edici Olayları Taranıyor...'}</h4>
          <p class="text-xs text-zinc-500 mt-1">${isHorror ? 'Korku kancaları, gerilim atmosferi ve tüyler ürpertici görsel potansiyeller puanlanıyor.' : 'Kancalar, merak faktörleri ve görsel potansiyeller tek tek puanlanıyor.'}</p>
        </div>
      `;

      try {
        const res = await fetch('/api/generate-ideas', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ niche: currentNiche, category: currentCategory, custom_topic: topic })
        });
        if (!res.ok) {
          let errDetail = `Sunucu Hatası (HTTP ${res.status})`;
          try {
            const errData = await res.json();
            if (errData.detail) errDetail = errData.detail;
          } catch (_) {}
          throw new Error(errDetail);
        }
        const data = await res.json();
        const ideas = data.ideas || [];
        if (ideas.length === 0) {
          throw new Error("ChatGPT geçerli bir fikir listesi döndüremedi. Lütfen tekrar deneyin.");
        }
        
        document.getElementById('idea-count-badge').innerText = `${ideas.length} Fikir Analiz Edildi`;
        container.innerHTML = '';

        currentLoadedIdeas = ideas;
        ideas.forEach((item, index) => {
          const score = item.viral_score || 82;
          const tier = item.tier || 'A Tier';
          const hookStr = item.hook_strength || 88;
          const curiosity = item.curiosity_factor || 85;
          const visual = item.visual_potential || 78;
          const tStyle = getTierStyle(score, tier);

          const card = document.createElement('div');
          card.className = "idea-card rounded-2xl p-5 shadow-xl flex flex-col justify-between gap-4";
          card.innerHTML = `
            <div class="space-y-3">
              <!-- Header Badges -->
              <div class="flex items-center justify-between gap-2">
                <span class="text-[11px] px-2.5 py-0.5 rounded-md bg-zinc-800/80 text-zinc-400 font-medium border border-zinc-700/50">
                  ${item.historical_era || 'Tarih'}
                </span>
                <div class="flex items-center gap-1.5 px-2.5 py-1 rounded-lg border ${tStyle.wrap} font-extrabold text-xs shadow">
                  <i class="${tStyle.icon} text-[10px]"></i>
                  <span>${score}/100</span>
                  <span class="text-[10px] px-1.5 py-0.2 rounded font-bold ${tStyle.badge}">${tStyle.name}</span>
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

              <!-- Score Reason / Critic Feedback -->
              ${item.score_reason ? `
              <div class="p-2.5 bg-zinc-950/70 border border-zinc-800/80 rounded-xl text-[11px] text-zinc-400 flex items-start gap-2">
                <i class="fa-solid fa-chart-simple text-amber-400/80 mt-0.5 text-xs"></i>
                <span class="leading-snug"><strong class="text-zinc-300">Objektif Değerlendirme:</strong> ${item.score_reason}</span>
              </div>
              ` : ''}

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
              <button onclick="selectIdeaByIndex(${index})" 
                      class="w-full py-2.5 bg-gradient-to-r from-rose-600 to-red-600 hover:from-rose-500 hover:to-red-500 text-white text-xs font-extrabold rounded-xl shadow-lg shadow-rose-950/40 transition flex items-center justify-center gap-2 transform active:scale-95">
                <span>Bu Fikri Seç & Senaryoyu Yaz</span>
                <i class="fa-solid fa-arrow-right text-[11px]"></i>
              </button>
            </div>
          `;
          container.appendChild(card);
        });

      } catch (err) {
        container.innerHTML = `
          <div class="md:col-span-2 p-6 text-center text-xs text-rose-300 bg-rose-950/30 rounded-2xl border border-rose-800/60 shadow-lg space-y-3">
            <i class="fa-solid fa-triangle-exclamation text-3xl text-rose-500"></i>
            <h4 class="text-sm font-bold text-white">Fikirler Alınamadı</h4>
            <p class="text-xs text-rose-200">${err.message}</p>
            <div class="pt-1">
              <button onclick="generateIdeas()" class="px-4 py-2 bg-rose-600 hover:bg-rose-500 text-white rounded-xl font-bold transition inline-flex items-center gap-1.5">
                <i class="fa-solid fa-rotate-right"></i> Tekrar Dene
              </button>
            </div>
          </div>
        `;
      } finally {
        btn.disabled = false;
        btn.innerHTML = `<i class="fa-solid fa-fire text-amber-300"></i><span id="btn-generate-ideas-text">${NICHES_DATA[currentNiche].btnText}</span>`;
      }
    }

    async function selectAndGenerateScript(title, concept) {
      switchTab('script');
      
      const duration = parseInt(document.getElementById('video-duration').value) || 45;
      const pace = parseInt(document.getElementById('clip-pace').value) || 4;
      const expectedScenes = Math.max(4, Math.round(duration / pace));
      const isHorror = currentNiche === 'korku';

      const placeholder = document.getElementById('script-placeholder');
      const content = document.getElementById('script-content');
      
      placeholder.innerHTML = `
        <div class="py-16 text-center text-zinc-400">
          <i class="fa-solid fa-circle-notch fa-spin text-4xl ${isHorror ? 'text-purple-500' : 'text-rose-500'} mb-4"></i>
          <h4 class="text-base font-bold text-white">${isHorror ? 'Korku Prodüksiyon Paketi Hazırlanıyor...' : 'Full Prodüksiyon Paketi Hazırlanıyor...'}</h4>
          <p class="text-xs text-zinc-500 max-w-sm mx-auto mt-1">
            ${duration} saniyelik senaryo ve ${expectedScenes} adet Fooocus sahne promptu (her ${pace} saniyede 1 görsel) oluşturuluyor.
          </p>
        </div>
      `;
      placeholder.classList.remove('hidden');
      content.classList.add('hidden');

      try {
        const res = await fetch('/api/generate-script', {
          method: 'POST',
          headers: {'Content-Type': 'application/json'},
          body: JSON.stringify({ niche: currentNiche, title, concept, duration_seconds: duration, clip_pace_seconds: pace })
        });
        if (!res.ok) {
          let errDetail = `Sunucu Hatası (HTTP ${res.status})`;
          try {
            const errData = await res.json();
            if (errData.detail) errDetail = errData.detail;
          } catch (_) {}
          throw new Error(errDetail);
        }
        const data = await res.json();
        currentScriptData = data;

        const scenes = data.scenes || [];
        const actualPace = data.clip_pace_seconds || pace;

        document.getElementById('hook-text').innerText = data.hook || '';
        document.getElementById('script-title').innerText = data.title || title;
        document.getElementById('full-script-text').innerText = data.full_script || '';
        document.getElementById('script-stats').innerText = `${data.estimated_seconds || duration} sn • ${data.word_count || 0} kelime • 🎬 ${scenes.length} Sahne (${actualPace} sn/klip)`;
        
        // Update MPT Sync Desc
        const syncDesc = document.getElementById('mpt-sync-desc');
        if (syncDesc) {
          syncDesc.innerHTML = `Kanal Stüdyosu bu senaryoyu <strong>${actualPace} saniyelik görsel temposuna</strong> göre tam <strong>${scenes.length} sahneye</strong> böldü. MoneyPrinter WebUI'da orta paneldeki <strong>"Klip Süresi" (Clip Duration)</strong> ayarını da mutlaka <strong>${actualPace} saniye</strong> olarak seçin!`;
        }

        // Scenes & Prompts
        const scenesBox = document.getElementById('scenes-container');
        scenesBox.innerHTML = '';
        scenes.forEach(sc => {
          const scEl = document.createElement('div');
          scEl.className = "p-3 bg-zinc-900/90 border border-zinc-800 rounded-xl text-xs space-y-1.5";
          scEl.innerHTML = `
            <div class="flex items-center justify-between">
              <span class="font-bold text-amber-400">🎬 Sahne ${sc.scene_num}: <span class="font-normal text-zinc-400"></span></span>
              <button onclick="copyScenePrompt(${sc.scene_num})" 
                      class="px-2 py-0.5 text-zinc-400 hover:text-white rounded bg-zinc-800 hover:bg-zinc-700 transition flex items-center gap-1 text-[11px]">
                <i class="fa-regular fa-copy"></i> Kopyala
              </button>
            </div>
            <p class="font-mono text-[11px] text-zinc-300 bg-zinc-950 p-2 rounded-lg border border-zinc-800/80 leading-relaxed whitespace-pre-wrap"></p>
          `;
          scEl.querySelector('.text-zinc-400').innerText = sc.text_snippet || '';
          scEl.querySelector('p').innerText = sc.image_prompt || '';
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
        showToast(`${scenes.length} sahnelik senaryo ve Fooocus prompt paketi hazır!`);

      } catch(e) {
        placeholder.innerHTML = `
          <div class="py-12 text-center text-rose-400 p-6 bg-rose-950/20 border border-rose-900/50 rounded-2xl space-y-3">
            <i class="fa-solid fa-triangle-exclamation text-3xl text-rose-500"></i>
            <h4 class="text-base font-bold text-white">Senaryo Üretilirken Hata Oluştu</h4>
            <p class="text-xs text-rose-300">${e.message}</p>
            <button onclick="switchTab('ideas')" class="mt-4 px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-white text-xs font-bold rounded-xl transition">
              ← Fikirlere Geri Dön
            </button>
          </div>
        `;
      }
    }

    function copyScript() {
      if (!currentScriptData) return;
      navigator.clipboard.writeText(currentScriptData.full_script);
      showToast("Senaryo kopyalandı! MoneyPrinter'daki 'Video Senaryosu'na yapıştırın.");
    }

    function copyAllPrompts() {
      if (!currentScriptData || !currentScriptData.scenes || currentScriptData.scenes.length === 0) return;
      // Her satira 1 sahne promptu (MoneyPrinter'a dogrudan yapistirmaya uygun)
      const prompts = currentScriptData.scenes.map(s => s.image_prompt).join(String.fromCharCode(10));
      navigator.clipboard.writeText(prompts);
      showToast(`${currentScriptData.scenes.length} sahnenin tüm Fooocus promptları kopyalandı! MoneyPrinter'a yapıştırın.`);
    }

    function copyScenePrompt(num) {
      if (!currentScriptData || !currentScriptData.scenes) return;
      const sc = currentScriptData.scenes.find(s => s.scene_num === num);
      if (sc && sc.image_prompt) {
        navigator.clipboard.writeText(sc.image_prompt);
        showToast(`Sahne ${num} promptu kopyalandı!`);
      }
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
      return String(str).replace(/'/g, "&#39;").replace(/"/g, "&quot;");
    }

    // ==========================================
    // OPENMONTAGE 5-STAGE TOPIC STUDIO LOGIC
    // ==========================================
    const DEFAULT_OM_TOPICS = [
      {
        id: 1,
        title: "🛠️ Eski Bir Ahşap Masanın Yenilenmesi",
        hook: "Yıpranmış eski bir masanın 5 aşamada lüks bir başyapıta dönüşümü.",
        video_subject: "Eski bir ahşap masanın yenilenmesini 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: yıpranmış masanın gösterilmesi, yüzeyin zımparalanması, tozun temizlenmesi, fırçayla vernik uygulanması ve yenilenmiş masanın sunulması. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
        custom_script_requirements: "Sade ve akıcı Türkçe kullan. İşlemleri sırayla anlat, her sahnede tek aşamaya odaklan. Toplam 30–40 saniye hedefle.",
        stages: [
          "1. Aşama: Yıpranmış masanın gösterilmesi",
          "2. Aşama: Yüzeyin zımparalanması",
          "3. Aşama: Tozun temizlenmesi",
          "4. Aşama: Fırçayla vernik uygulanması",
          "5. Aşama: Yenilenmiş masanın sunulması"
        ],
        screen_headers: [
          "Yıpranmış Masa",
          "Yüzey Zımparalama",
          "Toz Temizliği",
          "Vernik Uygulama",
          "Yenilenmiş Masa"
        ],
        paragraph_number: 5,
        duration: "30–40 saniye"
      },
      {
        id: 2,
        title: "☕ Bir Fincan Kahvenin Büyülü Yolculuğu",
        hook: "Dalındaki kırmızı meyveden fincandaki sıcak lezzete kadar kahvenin 5 evresi.",
        video_subject: "Bir fincan kahvenin yolculuğunu 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: kahve meyvelerinin toplanması, çekirdeklerin kavrulması, öğütülmesi, kahvenin demlenmesi ve fincanda sunulması. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
        custom_script_requirements: "Sade ve akıcı Türkçe kullan. İşlemleri sırayla anlat, her sahnede tek aşamaya odaklan. Toplam 30–40 saniye hedefle.",
        stages: [
          "1. Aşama: Kahve meyvelerinin toplanması",
          "2. Aşama: Çekirdeklerin kavrulması",
          "3. Aşama: Çekirdeklerin öğütülmesi",
          "4. Aşama: Kahvenin demlenmesi",
          "5. Aşama: Fincanda sunulması"
        ],
        screen_headers: [
          "Meyve Hasadı",
          "Çekirdek Kavurma",
          "Taze Öğütme",
          "Kahve Demleme",
          "Sıcak Sunum"
        ],
        paragraph_number: 5,
        duration: "30–40 saniye"
      },
      {
        id: 3,
        title: "👜 El Yapımı Hakiki Deri Cüzdan Üretimi",
        hook: "Ham deri parçasından dikişleriyle göz kamaştıran bir cüzdanın 5 aşamalı serüveni.",
        video_subject: "El yapımı hakiki bir deri cüzdanın üretimini 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: ham derinin kesilmesi, kenarların traşlanması, dikiş deliklerinin delinmesi, mumlu iple elle dikilmesi ve cila uygulanıp kartların yerleştirilmesi. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
        custom_script_requirements: "Sade ve akıcı Türkçe kullan. İşlemleri sırayla anlat, her sahnede tek aşamaya odaklan. Toplam 30–40 saniye hedefle.",
        stages: [
          "1. Aşama: Ham derinin kalıpla kesilmesi",
          "2. Aşama: Kenarların pahlanıp traşlanması",
          "3. Aşama: Dikiş deliklerinin zımbalanması",
          "4. Aşama: Mumlu iple çift iğne el dikişi",
          "5. Aşama: Tokonole cila ve nihai sunum"
        ],
        screen_headers: [
          "Deri Kesimi",
          "Kenar Traşlama",
          "Delik Delme",
          "Usta El Dikişi",
          "Cilalı Son Hali"
        ],
        paragraph_number: 5,
        duration: "30–40 saniye"
      },
      {
        id: 4,
        title: "⏱️ Paslanmış Antika Mekanik Saatin Restorasyonu",
        hook: "Yıllardır durmuş antika bir saatin usta ellerde yeniden tik tak etmesi.",
        video_subject: "Paslanmış antika bir mekanik saatin restorasyonunu 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: durmuş saatin sökülmesi, parçaların pas sökücü solüsyonda temizlenmesi, çark dişlilerinin yağlanması, zembereğin kurulup saatin toplanması ve kadrandaki kolların dönmesi. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
        custom_script_requirements: "Sade ve akıcı Türkçe kullan. İşlemleri sırayla anlat, her sahnede tek aşamaya odaklan. Toplam 30–40 saniye hedefle.",
        stages: [
          "1. Aşama: Durmuş saatin sökülmesi",
          "2. Aşama: Parçaların solüsyonda temizlenmesi",
          "3. Aşama: Hassas çark dişlilerinin yağlanması",
          "4. Aşama: Zemberek ve kasanın toplanması",
          "5. Aşama: Akrep ve yelkovanın çalışması"
        ],
        screen_headers: [
          "Mekanizma Sökümü",
          "Ultrasonik Temizlik",
          "Hassas Yağlama",
          "Kasa Montajı",
          "Yeniden Canlanış"
        ],
        paragraph_number: 5,
        duration: "30–40 saniye"
      },
      {
        id: 5,
        title: "🗡️ Paslı Demirden Geleneksel Kılıç Yapımı",
        hook: "Eski bir demir çubuğun kor ateşte dövülerek jilet keskinliğinde kılıca dönüşmesi.",
        video_subject: "Paslı bir demirden geleneksel kılıç yapımını 30–40 saniyelik Türkçe bir videoda anlat. Beş aşama kullan: demirin ocakta akkor hale getirilmesi, örs üzerinde çekiçle dövülmesi, su verme işlemiyle sertleştirilmesi, bileme taşında keskinleştirilmesi ve sap takılıp kağıt kesme testi yapılması. Her aşamada ilgili işlemi gösteren görüntüler ve 2–4 kelimelik ekran başlıkları olsun. En sonda abone olunmasını iste.",
        custom_script_requirements: "Sade ve akıcı Türkçe kullan. İşlemleri sırayla anlat, her sahnede tek aşamaya odaklan. Toplam 30–40 saniye hedefle.",
        stages: [
          "1. Aşama: Demirin ocakta akkor hale getirilmesi",
          "2. Aşama: Örs üzerinde çekiçle form verilmesi",
          "3. Aşama: Su verme ile çeliğin sertleştirilmesi",
          "4. Aşama: Su taşlarında usta bilemesi",
          "5. Aşama: Jilet keskinliğinde test kesimi"
        ],
        screen_headers: [
          "Akkor Ocak",
          "Örs ve Çekiç",
          "Su Verme",
          "Usta Bileme",
          "Jilet Keskinlik"
        ],
        paragraph_number: 5,
        duration: "30–40 saniye"
      }
    ];

    const OM_NICHES_DATA = {
      zanaat: {
        title: "Zanaat, Restorasyon & Nasıl Yapılır Kategorisini Seçin",
        subtitle: "Adım adım aşamalı dönüşüm, el işçiliği, tamir ve zanaat süreçleri.",
        btnText: "5 Aşamalı Zanaat Konusu Üret",
        placeholder: "Özel bir zanaat/restorasyon konusu yazın (Örn: Eski ahşap masa yenileme, Paslı antika saat tamiri, Deri cüzdan yapımı)...",
        badge: '<span class="w-2 h-2 rounded-full bg-cyan-400"></span><span>🛠️ Zanaat & Restorasyon Modu</span>',
        badgeClass: 'text-xs px-3 py-1 rounded-full bg-cyan-950/60 border border-cyan-800/60 text-cyan-300 font-semibold flex items-center gap-1.5',
        categories: [
          { name: 'Ahşap Masa & Mobilya Restorasyonu', icon: '🪵', short: 'Ahşap Restorasyon', desc: 'Zımpara, vernik ve yenileme' },
          { name: 'Kahve & Gastronomi Yolculuğu', icon: '☕', short: 'Kahvenin Yolculuğu', desc: 'Tarladan fincana 5 aşama' },
          { name: 'Paslı Alet & Saat Yenileme', icon: '⏱️', short: 'Antika Saat & Alet', desc: 'Pas sökümü ve montaj' },
          { name: 'Deri & Özel El Zanaatları', icon: '👜', short: 'Deri Cüzdan & Zanaat', desc: 'Kesim, dikiş ve perdah' },
          { name: 'Sanat, Çömlek & Heykel', icon: '🏺', short: 'Seramik & Heykel', desc: 'Kilden estetiğe dönüşüm' },
          { name: 'Geleneksel Kılıç & Bıçak Yapımı', icon: '🗡️', short: 'Demir & Kılıç Yapımı', desc: 'Ateş, örs ve keskin bileme' }
        ]
      },
      tarih: {
        title: "Tarihsel Süreçler & Büyük Olaylar Kategorisini Seçin",
        subtitle: "Tarihin dönüm noktalarının 5 sıralı aşamada sürükleyici anlatımı.",
        btnText: "5 Aşamalı Tarih Konusu Üret",
        placeholder: "Özel bir tarihi süreç yazın (Örn: Roma Kolezyumu inşası, Bir kalenin 5 aşamada düşüşü)...",
        badge: '<span class="w-2 h-2 rounded-full bg-amber-400"></span><span>🏛️ Tarih & Keşif Modu</span>',
        badgeClass: 'text-xs px-3 py-1 rounded-full bg-amber-950/60 border border-amber-800/60 text-amber-300 font-semibold flex items-center gap-1.5',
        categories: [
          { name: 'Antik Yapıların İnşası', icon: '📐', short: 'Piramit & Anıt İnşası', desc: '5 aşamada devasa yapılar' },
          { name: 'Arkeolojik Kazı & Mezar Açılışı', icon: '🔍', short: 'Arkeolojik Keşif', desc: 'Yeraltından günyüzüne' },
          { name: 'Tarihi Kuşatma & Kale Fethi', icon: '🛡️', short: 'Kuşatma & Fetih', desc: 'Taktik hamlelerin evreleri' },
          { name: 'Büyük İcatların Doğuşu', icon: '⚙️', short: 'Buharlı Tren & İcatlar', desc: 'Fikirden endüstriye' },
          { name: 'Bir Hükümdarın Yükselişi', icon: '👑', short: 'Tahta Çıkış & Zafer', desc: 'Sürgünden imparatorluğa' },
          { name: 'Kayıp Medeniyetlerin Sonu', icon: '🌊', short: 'Kayıp Şehirler & Felaket', desc: 'Atlantis ve Pompei' }
        ]
      },
      korku: {
        title: "Korku & Paranormal Vakalar Kategorisini Seçin",
        subtitle: "Gerilimin 5 aşamada tırmandığı tüyler ürpertici tekinsiz hikayeler.",
        btnText: "5 Aşamalı Korku Konusu Üret",
        placeholder: "Özel bir paranormal olay yazın (Örn: Terk edilmiş hastanede 5 aşama, Dyatlov Geçidi gecesi)...",
        badge: '<span class="w-2 h-2 rounded-full bg-purple-400"></span><span>💀 Korku & Gizem Modu</span>',
        badgeClass: 'text-xs px-3 py-1 rounded-full bg-purple-950/60 border border-purple-800/60 text-purple-300 font-semibold flex items-center gap-1.5',
        categories: [
          { name: 'Paranormal Bir Vakanın 5 Evresi', icon: '👻', short: 'Paranormal Vaka', desc: 'Fısıltıdan musallata' },
          { name: 'Lanetli Mekana Giriş ve Kaçış', icon: '🚪', short: 'Lanetli Mekan', desc: 'Giriş, keşif ve dehşet' },
          { name: 'Kayıp VHS Kaseti İncelemesi', icon: '📹', short: 'Gizemli Kaset & Web', desc: 'Bozuk görüntünün sırrı' },
          { name: 'Karanlık Ritüel & Şehir Efsanesi', icon: '🕯️', short: 'Karanlık Ritüel', desc: 'Ayna karşısında 5 adım' },
          { name: 'Ormandaki Kriptit & Canavar Avı', icon: '🐾', short: 'Kriptit & Canavar', desc: 'İz sürme ve karşılaşma' },
          { name: 'Hayalet Gemi & Bermuda Sırrı', icon: '⚓', short: 'Hayalet Seferler', desc: 'Sonsuz denizde kayboluş' }
        ]
      },
      arac: {
        title: "CarTok & Otomobil Modifiye Kategorisini Seçin",
        subtitle: "Bir otomobilin 5 aşamada baştan yaratılması ve performans testleri.",
        btnText: "5 Aşamalı Araç Konusu Üret",
        placeholder: "Özel bir araç projesi yazın (Örn: Hurda Porsche restorasyonu, Özel kristal kaplama aşamaları)...",
        badge: '<span class="w-2 h-2 rounded-full bg-rose-400"></span><span>🏎️ CarTok & Modifiye Modu</span>',
        badgeClass: 'text-xs px-3 py-1 rounded-full bg-rose-950/60 border border-rose-800/60 text-rose-300 font-semibold flex items-center gap-1.5',
        categories: [
          { name: 'Hurda Araç Restorasyonu', icon: '🚗', short: 'Hurda Restorasyonu', desc: 'Enkazdan sıfır kilometreye' },
          { name: 'Egzotik Kristal Kaplama Uygulaması', icon: '✨', short: 'Özel Kaplama Aşamaları', desc: 'Ametist ve altın kaplama' },
          { name: 'Big Turbo Motor Montajı', icon: '🔧', short: 'Motor Toplama & Turbo', desc: 'Bloktan ilk marşa' },
          { name: 'Kusursuz Ayna Efekti Detailing', icon: '🧼', short: 'Detailing & Pasta Cila', desc: 'Derin temizlik ve seramik' },
          { name: 'Pist & Dyno Performans Testi', icon: '⏱️', short: 'Dyno & 0-100 Testi', desc: 'Limitleri zorlama' },
          { name: 'Titanyum Egzoz & Alev Kiti', icon: '🔥', short: 'Egzoz & Launch Control', desc: 'Saf ses ve ateş' }
        ]
      }
    };

    function selectOpenMontageNiche(niche) {
      currentOmNiche = niche;
      const btns = {
        zanaat: document.getElementById('om-niche-btn-zanaat'),
        tarih: document.getElementById('om-niche-btn-tarih'),
        korku: document.getElementById('om-niche-btn-korku'),
        arac: document.getElementById('om-niche-btn-arac')
      };

      Object.keys(btns).forEach(key => {
        const b = btns[key];
        if (!b) return;
        if (key === niche) {
          b.className = "px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-cyan-600 to-blue-600 text-white shadow";
        } else {
          b.className = "px-3.5 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white";
        }
      });

      const data = OM_NICHES_DATA[niche];
      const badge = document.getElementById('om-niche-badge');
      const heading = document.getElementById('om-niche-heading');
      const subheading = document.getElementById('om-niche-subheading');
      const btnText = document.getElementById('btn-generate-om-topics-text');
      const customTopic = document.getElementById('om-custom-topic');

      if (badge) {
        badge.className = data.badgeClass;
        badge.innerHTML = data.badge;
      }
      if (heading) heading.innerHTML = `<i class="fa-solid fa-compass text-cyan-400"></i><span>${data.title}</span>`;
      if (subheading) subheading.innerText = data.subtitle;
      if (btnText) btnText.innerText = data.btnText;
      if (customTopic) customTopic.placeholder = data.placeholder;

      currentOmCategory = data.categories[0].name;
      renderOpenMontageCategories();
    }

    function renderOpenMontageCategories() {
      const container = document.getElementById('om-categories-container');
      if (!container) return;
      const cats = OM_NICHES_DATA[currentOmNiche].categories;
      container.innerHTML = '';

      cats.forEach((cat, idx) => {
        const isActive = (cat.name === currentOmCategory) || (!currentOmCategory && idx === 0);
        const btn = document.createElement('button');
        btn.onclick = () => setOpenMontageCategory(cat.name, btn);
        btn.className = `om-cat-btn p-3 rounded-xl border text-left transition shadow ${
          isActive 
            ? 'active border-cyan-500 bg-cyan-950/40 text-white' 
            : 'border-zinc-800 bg-zinc-900/60 text-zinc-300 hover:border-zinc-700'
        }`;
        btn.innerHTML = `
          <div class="text-base mb-1">${cat.icon}</div>
          <div class="font-bold">${escapeHtml(cat.short)}</div>
          <div class="text-[10px] text-zinc-400">${escapeHtml(cat.desc)}</div>
        `;
        container.appendChild(btn);
      });
    }

    function setOpenMontageCategory(cat, el) {
      currentOmCategory = cat;
      document.querySelectorAll('.om-cat-btn').forEach(btn => {
        btn.classList.remove('active', 'border-cyan-500', 'bg-cyan-950/40', 'text-white');
        btn.classList.add('border-zinc-800', 'bg-zinc-900/60', 'text-zinc-300');
      });
      el.classList.remove('border-zinc-800', 'bg-zinc-900/60', 'text-zinc-300');
      el.classList.add('active', 'border-cyan-500', 'bg-cyan-950/40', 'text-white');
    }

    async function generateOpenMontageTopics() {
      const btn = document.getElementById('btn-generate-om-topics');
      const topicInput = document.getElementById('om-custom-topic');
      const customTopic = (topicInput ? topicInput.value : "").trim();
      const container = document.getElementById('om-topics-container');

      if (btn) {
        btn.disabled = true;
        btn.innerHTML = `<i class="fa-solid fa-spinner fa-spin text-cyan-300"></i><span>5 Aşamalı Konular Hazırlanıyor...</span>`;
      }
      showToast("5 aşamalı video konuları hazırlanıyor...", "info");

      container.innerHTML = `
        <div class="glass-panel rounded-2xl p-16 text-center text-zinc-400">
          <i class="fa-solid fa-circle-notch fa-spin text-3xl text-cyan-400 mb-3"></i>
          <h4 class="text-sm font-bold text-white">5 Aşamalı Video Konuları Hazırlanıyor...</h4>
          <p class="text-xs text-zinc-500 mt-1">30–40 saniyelik süre, 5 aşama, 2-4 kelimelik ekran başlıkları ve abone olma çağrısı yapılandırılıyor.</p>
        </div>
      `;

      try {
        const res = await fetch('/api/generate-openmontage-topics', {
          method: 'POST',
          headers: { 'Content-Type': 'application/json' },
          body: JSON.stringify({
            niche: currentOmNiche,
            category: currentOmCategory,
            custom_topic: customTopic
          })
        });

        if (!res.ok) {
          let errDetail = `Hata (${res.status})`;
          try { const d = await res.json(); if (d.detail) errDetail = d.detail; } catch (_) {}
          throw new Error(errDetail);
        }

        const data = await res.json();
        const topics = data.topics || [];
        if (topics.length === 0) throw new Error("Geçerli konu listesi alınamadı.");

        currentOmLoadedTopics = topics;
        renderOpenMontageTopics(topics);
        const badge = document.getElementById('om-topic-count-badge');
        if (badge) badge.innerText = `${topics.length} Konu Hazır`;
        showToast(`✅ 5 aşamalı ${topics.length} konu başarıyla üretildi!`);
      } catch (err) {
        console.error("OpenMontage generate error:", err);
        container.innerHTML = `
          <div class="p-6 text-center text-xs text-cyan-300 bg-cyan-950/30 rounded-2xl border border-cyan-800/60 shadow-lg space-y-3">
            <i class="fa-solid fa-triangle-exclamation text-3xl text-amber-400"></i>
            <h4 class="text-sm font-bold text-white">Konular Alınırken Hata Oluştu</h4>
            <p class="text-xs text-zinc-300">${escapeHtml(err.message)}</p>
            <button onclick="generateOpenMontageTopics()" class="px-4 py-2 bg-cyan-600 hover:bg-cyan-500 text-white rounded-xl font-bold transition">
              <i class="fa-solid fa-rotate-right"></i> Tekrar Dene
            </button>
          </div>
        `;
      } finally {
        if (btn) {
          btn.disabled = false;
          btn.innerHTML = `<i class="fa-solid fa-wand-magic-sparkles text-cyan-200"></i><span id="btn-generate-om-topics-text">${OM_NICHES_DATA[currentOmNiche].btnText}</span>`;
        }
      }
    }

    function renderOpenMontageTopics(topics) {
      const container = document.getElementById('om-topics-container');
      if (!container) return;
      container.innerHTML = '';

      topics.forEach((t, idx) => {
        const stagesList = Array.isArray(t.stages) ? t.stages : [];
        const headersList = Array.isArray(t.screen_headers) ? t.screen_headers : [];

        let stagesHtml = '';
        for (let i = 0; i < 5; i++) {
          const stText = stagesList[i] || `${i + 1}. Aşama`;
          const hdrText = headersList[i] || `Başlık ${i + 1}`;
          stagesHtml += `
            <div class="p-2.5 rounded-lg bg-zinc-900 border border-zinc-800 space-y-1">
              <div class="font-bold text-cyan-400 text-[11px] truncate">${escapeHtml(stText)}</div>
              <div class="text-[10px] px-2 py-0.5 rounded bg-zinc-800 text-amber-300 font-mono inline-block truncate">
                📌 ${escapeHtml(hdrText)}
              </div>
            </div>
          `;
        }

        const card = document.createElement('div');
        card.className = "glass-panel rounded-2xl p-6 shadow-xl border border-zinc-800 space-y-4 hover:border-cyan-500/50 transition";
        card.innerHTML = `
          <!-- Card Header -->
          <div class="flex flex-col sm:flex-row sm:items-center justify-between gap-2 border-b border-zinc-800/80 pb-3">
            <div>
              <span class="text-[10px] font-extrabold uppercase tracking-wider text-cyan-400">Alternatif Konu #${idx + 1}:</span>
              <h3 class="text-base font-extrabold text-white mt-0.5">${escapeHtml(t.title)}</h3>
            </div>
            <div class="flex flex-wrap items-center gap-2">
              <span class="text-xs px-2.5 py-1 rounded-lg bg-cyan-950/80 border border-cyan-800 text-cyan-300 font-bold">
                ⏱️ 30–40 sn
              </span>
              <span class="text-xs px-2.5 py-1 rounded-lg bg-zinc-900 border border-zinc-700 text-zinc-300 font-bold">
                🔢 5 Paragraf / Sahne
              </span>
            </div>
          </div>

          <!-- Hook -->
          <div class="p-3 bg-cyan-950/20 border-l-4 border-cyan-500 rounded-r-xl">
            <p class="text-xs font-bold text-cyan-200">💡 "${escapeHtml(t.hook)}"</p>
          </div>

          <!-- Two Column Boxes: Video Konusu & Özel Senaryo Gereksinimleri -->
          <div class="grid grid-cols-1 lg:grid-cols-2 gap-4">
            <!-- Box 1: Video Konusu -->
            <div class="p-4 rounded-xl bg-zinc-900/90 border border-zinc-800 space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-xs font-black text-cyan-300 flex items-center gap-1.5">
                  <i class="fa-solid fa-file-lines text-cyan-400"></i> 1. Video Konusu (MPT Konu Alanına)
                </span>
                <button onclick="copyTopicSubject(${idx})" 
                        class="px-2.5 py-1 bg-cyan-600 hover:bg-cyan-500 text-white text-xs font-bold rounded-lg transition flex items-center gap-1 shadow">
                  <i class="fa-regular fa-copy"></i> Konuyu Kopyala
                </button>
              </div>
              <p id="om-subject-${idx}" class="text-xs text-zinc-200 leading-relaxed bg-zinc-950 p-3 rounded-lg border border-zinc-800 select-all font-normal">${escapeHtml(t.video_subject)}</p>
            </div>

            <!-- Box 2: Özel Senaryo Gereksinimleri -->
            <div class="p-4 rounded-xl bg-zinc-900/90 border border-zinc-800 space-y-2">
              <div class="flex items-center justify-between">
                <span class="text-xs font-black text-teal-300 flex items-center gap-1.5">
                  <i class="fa-solid fa-sliders text-teal-400"></i> 2. Özel Senaryo Gereksinimleri (MPT Kutusu)
                </span>
                <button onclick="copyTopicRequirements(${idx})" 
                        class="px-2.5 py-1 bg-teal-600 hover:bg-teal-500 text-white text-xs font-bold rounded-lg transition flex items-center gap-1 shadow">
                  <i class="fa-regular fa-copy"></i> Gereksinimi Kopyala
                </button>
              </div>
              <p id="om-req-${idx}" class="text-xs text-zinc-200 leading-relaxed bg-zinc-950 p-3 rounded-lg border border-zinc-800 select-all font-normal">${escapeHtml(t.custom_script_requirements)}</p>
            </div>
          </div>

          <!-- 5 Stages & Screen Headers Breakdown -->
          <div class="p-3.5 bg-zinc-950/80 border border-zinc-800/80 rounded-xl space-y-2">
            <span class="text-[11px] font-extrabold text-zinc-400 uppercase tracking-wider flex items-center gap-1.5">
              <i class="fa-solid fa-film text-cyan-400"></i> 5 Aşamalı Sahne Planı & 2–4 Kelimelik Ekran Başlıkları:
            </span>
            <div class="grid grid-cols-1 sm:grid-cols-5 gap-2 text-xs">
              ${stagesHtml}
            </div>
          </div>

          <!-- Action Bar -->
          <div class="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-zinc-800/80">
            <div class="text-[11px] text-zinc-400 flex items-center gap-2">
              <i class="fa-solid fa-circle-check text-emerald-400"></i>
              <span>Paragraf Sayısı: <strong>5</strong> • Abone Olma Çağrısı: <strong>Dahil</strong></span>
            </div>

            <div class="flex items-center gap-2">
              <button onclick="copyFullTopicPack(${idx})" 
                      class="px-4 py-2 bg-gradient-to-r from-cyan-600 to-teal-600 hover:from-cyan-500 hover:to-teal-500 text-white text-xs font-extrabold rounded-xl shadow transition flex items-center gap-1.5 transform hover:scale-[1.02]">
                <i class="fa-solid fa-copy"></i>
                <span>Tüm MPT Paketini Kopyala</span>
              </button>
              <a href="http://localhost:8501" target="_blank" 
                 class="px-4 py-2 bg-zinc-800 hover:bg-zinc-700 text-white text-xs font-bold rounded-xl transition flex items-center gap-1.5">
                <i class="fa-solid fa-arrow-up-right-from-square text-cyan-400"></i>
                <span>MPT WebUI (8501)</span>
              </a>
            </div>
          </div>
        `;
        container.appendChild(card);
      });
    }

    function copyTopicSubject(idx) {
      const el = document.getElementById(`om-subject-${idx}`);
      if (!el) return;
      navigator.clipboard.writeText(el.innerText);
      showToast("📋 Video Konusu kopyalandı! MPT'deki 'Video Konusu' kutusuna yapıştırın.");
    }

    function copyTopicRequirements(idx) {
      const el = document.getElementById(`om-req-${idx}`);
      if (!el) return;
      navigator.clipboard.writeText(el.innerText);
      showToast("📋 Özel Senaryo Gereksinimleri kopyalandı! MPT'deki alana yapıştırın.");
    }

    function copyFullTopicPack(idx) {
      const subEl = document.getElementById(`om-subject-${idx}`);
      const reqEl = document.getElementById(`om-req-${idx}`);
      if (!subEl || !reqEl) return;
      const text = `VIDEO KONUSU:\n${subEl.innerText}\n\nÖZEL SENARYO GEREKSİNİMLERİ:\n${reqEl.innerText}\n\nPARAGRAF SAYISI: 5\nHEDEF SÜRE: 30–40 saniye`;
      navigator.clipboard.writeText(text);
      showToast("🚀 Tüm MPT Paketi kopyalandı! (Video Konusu + Gereksinimler)");
    }

    // Initial render of categories, car studio and openmontage
    renderCategories();
    initCarStudio();
    renderOpenMontageCategories();
    renderOpenMontageTopics(DEFAULT_OM_TOPICS);
    switchEngine('openmontage');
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

    uvicorn.run(app, host="0.0.0.0", port=PORT, log_level="warning", access_log=False)
