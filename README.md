<div align="center">

# MoneyPrinterTurbo (Rework) 💸

### ChatGPT Plus (Codex) & Yerel GPU (Fooocus / RTX 4050) Destekli Otomatik AI Kısa Video Üretim İstasyonu

Sadece bir video **konusu** veya **anahtar kelimesi** girin; gerisini yapay zeka halletsin: Senaryo yazımı, görsel/video üretimi, seslendirme, altyazı ve arka plan müziği sentezi tek tıkla hazır!

[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-blue.svg)](https://github.com/chwilix/MoneyPrinterTurbo-Rework)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![ChatGPT Plus](https://img.shields.io/badge/ChatGPT_Plus-Codex_OAuth-10A37F?logo=openai&logoColor=white)](https://chatgpt.com/)
[![Fooocus](https://img.shields.io/badge/Fooocus-NVIDIA_RTX-76B900?logo=nvidia&logoColor=white)](https://github.com/lllyasviel/Fooocus)

**Türkçe** | [English](README-en.md) | [简体中文](README-zh.md)

</div>

---

## 🚀 Bu Fork ile Eklenen Özel Yetenekler

Bu sürüm, **MoneyPrinterTurbo** projesini API maliyetlerinden tamamen arındırarak hem metin hem de görsel üretiminde **sıfır maliyetli ve stüdyo kalitesinde** bir iş istasyonuna dönüştürmek için özel olarak yeniden yapılandırılmıştır:

### 1. 🧠 ChatGPT Plus / Pro Entegrasyonu (OpenAI Codex Köprüsü)
* **Sıfır API Maliyeti:** OpenAI API kredisi satın almaya gerek kalmadan, mevcut **ChatGPT Plus veya Pro** aboneliğiniz üzerinden doğrudan en güncel modellerle (`gpt-4o`, `gpt-5` vb.) video senaryoları ve metinleri üretir.
* **`codex_bridge.bat`:** Tek tıkla arka planda çalışan ve Docker ile Windows arasındaki iletişimi sağlayan hafif köprü sunucusu (`http://127.0.0.1:8765`).

### 2. 🎨 Yerel Donanım Destekli Görsel Üretimi (Fooocus & RTX 4050)
* **Sınırsız & Ücretsiz Görseller:** Bulut kotalarına ve yavaş dış API'lere takılmadan, kendi **NVIDIA GeForce RTX (4050 / 3060 vb.)** ekran kartınızla **Juggernaut XL v8 (SDXL)** motorunu kullanarak fotogerçekçi, sinematik ve sıfır bozulmalı 768x1344 (9:16 Reels/Shorts/TikTok) dikey görseller üretir.
* **`fooocus_ai.bat`:** Masaüstünüzden veya proje dizininden bağımsız olarak tek tıkla Fooocus motorunu başlatan pratik başlatıcı.
* **%100 Yerel Güvence:** Dış bulut servislerine bağımlılık tamamen kaldırılmıştır; tüm görseller doğrudan kendi bilgisayarınızın donanım gücüyle en yüksek 8K netlikte yerel olarak çizilir.

### 3. 🇹🇷 %100 Türkçe Arayüz & Gelişmiş Yapılandırma
* Streamlit Web arayüzü ve API için eksiksiz Türkçe dil desteği.
* LLM Seçeneklerinde doğrudan **"OpenAI Codex (ChatGPT Plus/Pro OAuth)"** modu.
* Ayrılmış, bağımsız kontrol pencereleri ile tam sistem hakimiyeti.

### 4. 🎬 Backlot Studio & Viral Sosyal Medya Kiti
* Otomatik sahne değiştirici, AI kanca (hook) analizi, viral kapak stüdyosu ve tek tıkla kopyalanabilen başlık/açıklama/etiket setleri.

### 5. 🏛️ Kanal Stüdyosu: Karanlık Tarih & Korku Nişi (Port 8505)
* **Viral Fikir & Kanca Fabrikası:** Hem "Tarihin Garip, Karanlık ve Bilinmeyen Olayları" hem de "Korku & Paranormal Hikayeleri" nişlerine özel, YouTube Shorts ve TikTok algoritmalarını tetikleyen 5 adet şok edici kancalı video fikrini tek tıkla üretir.
* **Tam Prodüksiyon Paketi:** 0-3 sn kaydırma durdurucu kanca (hook), TTS motoruna uygun pürüzsüz saf Türkçe metin, Fooocus RTX 4050 için sahne sahne sinematik görsel promptları (yakın plan insan portresi ve tekinsiz atmosfer yönergeleri) ve YouTube SEO etiketleri.
* **`studio_ai.bat`:** Masaüstündeki `Kanal Stüdyosu` kısayoluyla bağımsız olarak açılır.

### 6. 🏎️ CarTok & Egzotik Araç Stüdyosu (Chwili Spec & 1 of 1 Bespoke)
* **Kling AI, Runway Gen-3 & Sora için 8K Sinematik Promptlar:** 7 sahneli tam sinematik mimari (Egzoz alevi/sesi, malzeme mikro dokusu, yüksek açı, ön farlar, 360 orbital gimbal yan profil, iç mekan kokpit ve arkadan kapanış).
* **Marka & Plaka İmzası:** Aracın hem ön hem de arka tamponunda gövdeyle kusursuz uyumlu, kabartmalı ve net okunabilir **`CHWILI`** plaka entegrasyonu.
* **Dinamik Araç & Materyal Yönetimi:** 
  * Arayüz üzerinden tek tıkla dilediğiniz aracı veya kaplama malzemesini ekleme (`+`) ve silme (`×`).
  * `localStorage` entegrasyonu sayesinde eklenen tüm araçlar ve kaplamalar tarayıcıda kalıcı olarak saklanır.
  * **ChatGPT AI Drawer:** Aklınızdaki temaya göre tek tıkla yeni lüks araç modelleri veya egzotik kaplama koleksiyonları türetir (`/api/generate-car-items`).
* **Akıllı Mod Stüdyosu:** 
  * Mevcut video modlarını silme (`🗑️`) veya fabrika ayarlarına anında sıfırlama (`🔄 Sıfırla`).
  * **AI ile Mod Düzenle (`/api/modify-car-mode`):** Hazır hızlı yönlendirmeler (Işık & Yağmur, Drone FPV, Neon & Siberpunk vb.) veya özel komutlarla mevcut modu ChatGPT'ye saniyeler içinde revize ettirme.
  * **Elle Manuel Düzenleme (`✏️ Elle Düzenle`):** Şablon kodunu arayüzde doğrudan düzenleyip kaydetme imkânı.

### 7. 🔥 Otomatik Çift Dilli (TR & EN) Viral Başlık ve Etiket Fabrikası
* **Anında Otomatik Üretim (Local Dynamic):** Araç veya kaplama seçildiği anda sağ sütunda hem Türkçe hem de İngilizce viral açıklamalar ve ilgili etiketler anında oluşturulur.
* **🤖 ChatGPT ile AI Viral Başlıklar (`/api/generate-car-captions`):** `Chwili Spec` markasına özel, 1-10 puanlama kancalı (hook), algoritma dostu ve izleyicileri yoruma boğan başlıklar üretir.
* **Tek Tıkla Kopyalama Kolaylığı:**
  * **🇹🇷 TR Paketi:** Sadece başlık, sadece etiket veya tüm paket (`Başlık + Etiket`).
  * **🇬🇧 EN Pack:** Sadece caption, sadece tags veya all-in-one pack (`Caption + Tags`).

### 8. 🔇 Sessiz Uvicorn Loglama & Optimize Performans
* Arka planda terminali dolduran `GET /api/status` yoklama logları susturularak temiz ve kesintisiz geliştirme ortamı sağlanmıştır.

### 9. 💎 OpenMontage & Remotion Profesyonel Kurgu Motoru (Next-Gen Video Compositor)
* **Remotion Tabanlı React Kurgu Motoru (`engines/remotion-composer`):** Klasik MoviePy kesmelerinin ötesinde; modern Ken Burns sinematik kamera hareketleri (zoom-in, zoom-out, pan-left, pan-right), ritmik kelime vurgulu (karaoke) altyazılar ve yüksek kare hızı.
* **Akıllı Sahne Planı (Storyboard) Entegrasyonu:** 5 aşamalı kurgu şablonu, her sahneye özel sinematik kanca (punchline) ekran başlıkları ve konuşma hızına göre otomatik sahne süre hizalaması.
* **Türkçe Karakter Desteği (%100 Latin-Ext):** Google Fonts `Montserrat` (800/900 weight) entegrasyonu sayesinde `ş, ğ, ı, ö, ç, ü, â` gibi tüm Türkçe karakterlerde sıfır glif bozulması (font glitch) ve mükemmel Shorts tipografisi.
* **Gelişmiş Altyazı Düzeni & Tampon Alanı:** Kelimeler arasındaki tampon boşluklar ve optimize edilmiş satır yüksekliği sayesinde büyüyen kelimelerin komşu kelimelere yapışması (text collision) tamamen engellenmiştir.
* **Kanal Stüdyosu OpenMontage Modu (Port 8505):** Zanaat & Restorasyon, Tarih & Keşif, Korku & Gizem ve CarTok nişlerinde 5 aşamalı, 30–40 saniyelik yapılandırılmış Video Konusu ve Özel Senaryo Gereksinimleri üreten hazır üretim paneli.

---

## 🏗️ Sistem Mimarisi

```mermaid
graph TD
    Studio["🏛️ Kanal Stüdyosu (Port 8505)<br/>MoviePy & OpenMontage Storyboard Fabrikası<br/>TR/EN Viral Başlık & Etiket Motoru"] -->|Fikir, Senaryo, Mod & Başlık Talebi| Bridge["🌉 Codex Bridge (Port 8765)<br/>FastAPI / Python"]
    UI["🖥️ Web Arayüzü (Port 8501)<br/>MoneyPrinterTurbo"] -->|Video İsteği| API["⚙️ MPT API (Port 8080)<br/>Docker / Python"]
    API -->|LLM & Görsel Talepleri| Bridge
    API -->|OpenMontage Render Talebi| Remotion["💎 OpenMontage / Remotion<br/>(engines/remotion-composer)<br/>Ken Burns, Karaoke & Montserrat"]
    
    Bridge -->|Senaryo, Mod & Sosyal Medya Metinleri| Codex["💬 ChatGPT Plus / Pro<br/>(Codex CLI OAuth)"]
    Bridge -->|Yerel Görsel Üretimi| Fooocus["🎨 Fooocus Engine (Port 7865)<br/>NVIDIA RTX 4050 + Juggernaut XL"]
```

---

## 📦 Kurulum Rehberi (2 Farklı Yöntem)

Sistemi ihtiyacınıza göre **Docker ile (Önerilen & En Pratik)** veya **Manuel (Python ile Yerel)** olarak iki şekilde kurabilirsiniz:

---

### Yöntem 1: Docker ile Kurulum (En Kolay & Önerilen)

Docker yöntemi sisteminize hiçbir ekstra bağımlılık (FFmpeg, ImageMagick vb.) kurmadan tek komutla her şeyi hazır hale getirir.

> 📺 **Docker Kurulum Rehberi Videosu:**  
> Bilgisayarınızda henüz Docker Desktop kurulu değilse, sıfırdan adım adım kurulum için bu rehber videosunu izleyebilirsiniz:  
> 👉 **[YouTube: Adım Adım Docker Kurulumu ve Kullanımı](https://www.youtube.com/watch?v=u7GPEvqtocs)**

#### Kurulum Adımları:
1. **Docker Desktop** uygulamasını açın ve çalıştığından emin olun.
2. Projeyi klonlayın ve klasöre girin:
   ```bash
   git clone https://github.com/chwilix/MoneyPrinterTurbo-Rework.git
   cd MoneyPrinterTurbo-Rework
   ```
3. Konteynerleri arka planda başlatın:
   ```bash
   docker-compose up -d
   ```
4. İşlem tamam! 
   - **Web Arayüzü:** `http://localhost:8501`
   - **API Servisi:** `http://localhost:8080`

---

### Yöntem 2: Docker Olmadan (Manuel / Python Yerel Kurulum)

Eğer Docker kullanmak istemiyorsanız doğrudan Python ortamınızda da çalıştırabilirsiniz.

#### Önkoşullar:
1. **Python:** 3.10 veya 3.11 sürümü yüklü olmalıdır.
2. **Git:** Yüklü olmalıdır.
3. **FFmpeg:** Bilgisayarınıza [FFmpeg](https://ffmpeg.org/download.html) kurun ve `bin` klasörünü sistem PATH ortam değişkenlerine ekleyin.
4. **ImageMagick:** [ImageMagick](https://imagemagick.org/script/download.php) kurun. *(Windows kurulumunda "Install legacy utilities (e.g. convert)" seçeneğini mutlaka işaretleyin).*

#### Kurulum Adımları:
1. Projeyi klonlayın ve klasöre girin:
   ```bash
   git clone https://github.com/chwilix/MoneyPrinterTurbo-Rework.git
   cd MoneyPrinterTurbo-Rework
   ```
2. Python sanal ortamı (virtual environment) oluşturup aktif edin:
   ```bash
   # Windows için:
   python -m venv .venv
   .\.venv\Scripts\activate

   # Linux / macOS için:
   python3 -m venv .venv
   source .venv/bin/activate
   ```
3. Gerekli kütüphaneleri yükleyin:
   ```bash
   pip install -r requirements.txt
   ```
4. İki ayrı terminal açarak servisleri başlatın:
   - **1. Terminal (API Motoru):**
     ```bash
     python main.py
     ```
   - **2. Terminal (Web Arayüzü):**
     ```bash
     streamlit run ./webui/Main.py --server.port=8501
     ```

---

## 🤖 Yapay Zeka Motorlarının Kurulumu (ChatGPT & Fooocus)

Videolarınızın senaryolarını **ChatGPT Plus** ile, görsellerini **kendi ekran kartınızla (Fooocus)** üretmek için bu iki motoru ayarlayın:

### 1. ChatGPT Plus (Codex CLI) Kurulumu (Metin & Senaryo)
1. Terminalde Codex CLI'ı kurun ve oturum açın:
   ```bash
   npm install -g @openai/codex
   codex login --device-auth
   ```
   *(Ekrana gelen linki tarayıcıda açıp ChatGPT Plus hesabınızla giriş yapın).*
2. Proje dizinindeki **`codex_bridge.bat`** dosyasını çalıştırın. (Port 8765 aktif olacaktır).

### 2. Fooocus AI Kurulumu (Görsel & Video Çizimi)
1. [Fooocus Resmi Sürümünü (v2.5.0+)](https://github.com/lllyasviel/Fooocus/releases) indirin ve masaüstünüze veya proje klasörünüze çıkartın.
2. `Fooocus/models/checkpoints/` dizinine **`juggernautXL_v8Rundiffusion.safetensors`** modelini yerleştirin.
3. Proje dizinindeki **`fooocus_ai.bat`** dosyasını çalıştırın. (Port 7865 aktif olacaktır).

### 3. OpenMontage & Remotion Kurulumu (Profesyonel Kurgu & Altyazı Motoru)
Format attığınızda veya projeyi yeni bir bilgisayara kurduğunuzda, Remotion motorunun bağımlılıklarını tek seferlik yükleyin:
1. `engines/remotion-composer` dizininde npm paketlerini kurun:
   ```bash
   cd engines/remotion-composer
   npm install
   cd ../..
   ```
2. MPT WebUI'da (`http://localhost:8501`) video oluştururken **Video Kurgu Motoru** seçeneğini **"💎 Profesyonel Kurgu (OpenMontage / Remotion)"** olarak seçin.
3. Ken Burns kamera pan/zoom efektleri, Montserrat destekli Türkçe karakterli ritmik altyazılar ve storyboard sahne planı otomatik olarak render edilecektir.

---

## ⚡ Hızlı Başlangıç (Günlük Kullanım)

### A. Tarih & Korku Shorts Üretimi (MoneyPrinterTurbo Otomasyonu)
1. **Web Arayüzünü Açın:** `docker-compose up -d` (veya yerel `streamlit run ./webui/Main.py`).
2. **`codex_bridge.bat`**'ı açın (Senaryolar ChatGPT Plus ile yazılır).
3. **`fooocus_ai.bat`**'ı açın (Görseller kendi RTX ekran kartınızla stüdyo kalitesinde çizilir).
4. **`studio_ai.bat`** (veya masaüstündeki **Kanal Stüdyosu**)'nu açın:
   - Tarih veya Korku nişine özel 5 viral fikir bulun.
   - Beğendiğiniz fikri seçip tek tıkla senaryo, kanca ve Fooocus promptlarını hazırlayın.
   - **"MoneyPrinterTurbo Formatında Kopyala"** butonuna basın.
5. Tarayıcınızdan **`http://localhost:8501`** (MoneyPrinterTurbo) adresine gidin.
   - Senaryonuzu yapıştırın ve **"Video Oluştur"** butonuna basın!

### B. CarTok & Egzotik Araç Üretimi (Chwili Spec - Kling AI / Sora / Runway)
1. **`studio_ai.bat`**'ı açın ve üst menüden **`🏎️ CarTok (Lüks Otomobil)`** sekmesine geçin.
2. Dilediğiniz süper otomobili ve lüks kaplama materyalini seçin (isterseniz `+` ile yenisini ekleyin veya AI Drawer ile konsept türetin).
3. İstediğiniz sahne modunu seçin (veya `🤖 AI ile Mod Düzenle` ile mekanı yağmurlu, siberpunk vb. yapın).
4. **"Tüm Promptu Kopyala"** butonuna basarak 7 sahneli 8K promptu **Kling AI (v1.5 / High Quality), Runway Gen-3 Alpha** veya **Sora**'ya yapıştırın.
5. Videonuz üretilirken, hemen alttaki **Viral Başlık & Etiket Fabrikası**'ndan:
   - 🇹🇷 **Türkçe Paylaşım Paketi:** Tek tıkla kanca + açıklama ve Türkçe etiketleri kopyalayın.
   - 🇬🇧 **English Pack:** Tek tıkla global kitle için İngilizce caption ve trending etiketleri kopyalayın.

---

## 📋 Dosya Yapısı & Başlatıcılar

| Dosya / Dizin | Görevi |
| :--- | :--- |
| **`codex_bridge.bat`** | ChatGPT Plus (Codex) metin köprüsünü Windows üzerinde Port 8765'te çalıştırır. |
| **`fooocus_ai.bat`** | Yerel Fooocus AI motorunu NVIDIA RTX ekran kartıyla Port 7865'te başlatır. |
| **`studio_ai.bat`** | Kanal Stüdyosu (Tarih, Korku, CarTok & Başlık Fabrikası) portalını Port 8505'te başlatır. |
| **`studio_server.py`** | Modern FastAPI web portalı; Senaryo, CarTok 8K Prompt, AI Mod Düzenleyici ve TR/EN Viral Başlık/Etiket motoru. |
| **`codex_bridge.py`** | Web arayüzü ile yapay zekalar arasındaki akıllı API dağıtıcı köprü. |
| **`app/services/llm.py`** | Codex CLI OAuth bağlantı mantığı ve zaman aşımı optimizasyonları. |
| **`webui/Main.py`** | Genişletilmiş ve Türkçeleştirilmiş Streamlit kullanıcı arayüzü. |
| **`webui/i18n/tr.json`** | Eksiksiz Türkçe dil çeviri dosyası. |

---

## ❓ Sıkça Sorulan Sorular (SSS)

**S: Fooocus çalıştırmak laptop veya masaüstü ekran kartıma zarar verir mi?**  
**C:** Kesinlikle hayır. Fooocus bir görsel üretirken kartı sadece 30-40 saniye çalıştırır ve işi bitince kart hemen boştaki düşük güç durumuna döner. Saatlerce oynanan 3D oyunlara kıyasla ekran kartını çok daha az yorar.

**S: Neden harici bulut servisleri yerine doğrudan yerel Fooocus kullanılıyor?**  
**C:** Harici bulut servisleri yavaş, düşük çözünürlüklü ve kotaya tabidir. Fooocus ise kendi NVIDIA RTX 4050 ekran kartınız üzerinde doğrudan Juggernaut XL ile saniyeler içinde 8K sinematik, sıfır bozulmalı ve tamamen ücretsiz dikey görseller üretir. Dışa bağımlılık sıfırdır.

**S: Başka görsel modelleri (Checkpoint / LoRA) ekleyebilir miyim?**  
**C:** Evet, `Fooocus/models/checkpoints` klasörüne dilediğiniz SDXL modelini ekleyebilir ve yapılandırma dosyasından modelinizi değiştirebilirsiniz.

---

## 👏 Teşekkür & Atıf

Bu proje, harika bir temel sunan orijinal [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) projesinin geliştirilmiş ve özelleştirilmiş bir sürümüdür. Orijinal yazarlara ve tüm açık kaynak katkıcılarına teşekkür ederiz.
