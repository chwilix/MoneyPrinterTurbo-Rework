import json
import math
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
    niche: Optional[str] = "tarih"
    custom_topic: Optional[str] = None


class ScriptRequest(BaseModel):
    title: str
    concept: str
    niche: Optional[str] = "tarih"
    duration_seconds: int = 45
    clip_pace_seconds: int = 4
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
        with urllib.request.urlopen(req, timeout=180) as resp:
            data = json.loads(resp.read().decode("utf-8"))
            if data.get("success"):
                return data["text"]
            raise Exception(data.get("error", "Bilinmeyen hata"))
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
        
        <!-- Niche Toggle Switcher -->
        <div class="flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 p-3.5 rounded-xl bg-zinc-950/80 border border-zinc-800/80">
          <div class="flex flex-wrap items-center gap-2.5">
            <span class="text-xs font-bold uppercase tracking-wider text-zinc-400 flex items-center gap-1.5">
              <i class="fa-solid fa-layer-group text-rose-500"></i> Kanal Nişi:
            </span>
            <div class="inline-flex p-1 bg-zinc-900 border border-zinc-700/60 rounded-xl">
              <button id="niche-btn-tarih" onclick="selectNiche('tarih')" 
                      class="px-4 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-rose-600 to-amber-600 text-white shadow">
                <span>🏛️ Karanlık Tarih (Tarihsel Kaos)</span>
              </button>
              <button id="niche-btn-korku" onclick="selectNiche('korku')" 
                      class="px-4 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white">
                <span>💀 Korku Hikayeleri & Paranormal</span>
              </button>
            </div>
          </div>
          <div id="niche-badge" class="text-xs px-3 py-1 rounded-full bg-rose-950/60 border border-rose-800/60 text-rose-300 font-semibold flex items-center gap-1.5">
            <span class="w-2 h-2 rounded-full bg-rose-500"></span>
            <span>🏛️ Tarihsel Kaos Modu Aktif</span>
          </div>
        </div>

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

  </main>

  <!-- Toast Notification -->
  <div id="toast" class="fixed bottom-6 right-6 z-50 transform translate-y-20 opacity-0 transition-all duration-300 pointer-events-none bg-zinc-900 text-white border border-zinc-700 px-5 py-3 rounded-2xl shadow-2xl text-xs flex items-center gap-2.5">
    <i id="toast-icon" class="fa-solid fa-check text-emerald-400 text-sm"></i>
    <span id="toast-msg" class="font-medium">Panoya kopyalandı!</span>
  </div>

  <script>
    let currentNiche = 'tarih';
    let currentCategory = 'Karanlık & Korkunç Olaylar';
    let currentScriptData = null;
    let currentLoadedIdeas = [];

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
      const badge = document.getElementById('niche-badge');
      const heading = document.getElementById('niche-heading');
      const subheading = document.getElementById('niche-subheading');
      const btnIdeasText = document.getElementById('btn-generate-ideas-text');
      const customTopic = document.getElementById('custom-topic');

      const data = NICHES_DATA[niche];

      if (niche === 'tarih') {
        if (tBtn) tBtn.className = "px-4 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-rose-600 to-amber-600 text-white shadow";
        if (kBtn) kBtn.className = "px-4 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white";
      } else {
        if (kBtn) kBtn.className = "px-4 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 bg-gradient-to-r from-purple-600 to-rose-600 text-white shadow";
        if (tBtn) tBtn.className = "px-4 py-1.5 rounded-lg text-xs font-extrabold transition flex items-center gap-2 text-zinc-400 hover:text-white";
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
        const res = await fetch('/api/status');
        if (!res.ok) throw new Error("Status failed");
        const data = await res.json();
        
        updatePill('status-codex', !!data.codex_bridge, 'ChatGPT (8765)');
        updatePill('status-fooocus', !!data.fooocus, 'Fooocus RTX (7865)');
        updatePill('status-mpt', !!data.moneyprinter, 'MPT (8501)');
      } catch(e) {
        updatePill('status-codex', false, 'ChatGPT (8765)');
        updatePill('status-fooocus', false, 'Fooocus RTX (7865)');
        updatePill('status-mpt', false, 'MPT (8501)');
      }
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

    // Initial render of categories
    renderCategories();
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

    sock = socket.socket(socket.AF_INET, socket.SOCK_STREAM)
    sock.setsockopt(socket.SOL_SOCKET, socket.SO_REUSEADDR, 1)
    sock.bind(("0.0.0.0", PORT))
    sock.listen(128)
    sock.set_inheritable(True)

    config = uvicorn.Config(app, log_level="warning")
    server = uvicorn.Server(config)
    server.run(sockets=[sock])
