<div align="center">

# MoneyPrinterTurboMax (v2.0.0) 🚀💸

### ChatGPT Plus (Codex), Remotion & Açık Arşiv Destekli Otomatik AI Video Fabrikası

Sadece bir video **konusu** veya **anahtar kelimesi** girin; gerisini yapay zeka halletsin:  
**Senaryo yazımı, görsel/video seçimi, yapay zeka seslendirmesi, ritmik altyazı ve arka plan müziği sentezi tek tıkla hazır!**

[![Version](https://img.shields.io/badge/Version-v2.0.0-success.svg)](https://github.com/chwilix/MoneyPrinterTurbo-Rework)
[![Platform](https://img.shields.io/badge/Platform-Windows%20%7C%20Linux-blue.svg)](https://github.com/chwilix/MoneyPrinterTurbo-Rework)
[![Python](https://img.shields.io/badge/Python-3.10%2B-3776AB?logo=python&logoColor=white)](https://www.python.org/)
[![Docker](https://img.shields.io/badge/Docker-Ready-2496ED?logo=docker&logoColor=white)](https://www.docker.com/)
[![ChatGPT Plus](https://img.shields.io/badge/ChatGPT_Plus-Codex_OAuth-10A37F?logo=openai&logoColor=white)](https://chatgpt.com/)
[![Remotion](https://img.shields.io/badge/OpenMontage-Remotion_React-0B84F3?logo=react&logoColor=white)](https://www.remotion.dev/)
[![Fooocus](https://img.shields.io/badge/Fooocus-NVIDIA_RTX-76B900?logo=nvidia&logoColor=white)](https://github.com/lllyasviel/Fooocus)

**Türkçe** | [English](README-en.md) | [简体中文](README-zh.md)

<br/>

<p align="center">
  <img src="docs/webui.jpg" width="92%" alt="MoneyPrinterTurbo WebUI" style="border-radius: 8px; box-shadow: 0 4px 20px rgba(0,0,0,0.15);" />
</p>

</div>

---

## 🌟 Neler Yeni? (Rework Sürümü)

Bu sürüm, **MoneyPrinterTurbo** projesini API maliyetlerinden tamamen arındırarak hem metin hem görsel hem de kurgu aşamasında **sıfır maliyetli ve stüdyo kalitesinde** profesyonel bir içerik fabrikasına dönüştürmüştür:

1. **🧠 ChatGPT Plus (Codex CLI):** API kredisi ödemeden, kendi Plus/Pro aboneliğiniz üzerinden en gelişmiş modellerle senaryo üretimi.
2. **🎨 Yerel Fooocus (SDXL & RTX GPU):** Dış bulut servislerine bağımlı olmadan kendi ekran kartınızla 8K fotogerçekçi 9:16 görseller.
3. **🎬 İki Farklı Kurgu Motoru:** İhtiyaca göre ister **ultra hızlı MoviePy**, ister **profesyonel Remotion (OpenMontage)**.
4. **🏛️ Backlot Studio:** Üretilen videoları, kapakları ve viral sosyal medya etiketlerini kalıcı arşivleyen bağımsız stüdyo.
5. **🇹🇷 %100 Türkçe & Latin-Ext:** Arayüz, hata mesajları, seslendiriciler ve Montserrat fontlu altyazılarda eksiksiz Türkçe desteği.

---

## 🎬 Video Kurgu Motorları: MoviePy vs OpenMontage

MoneyPrinterTurbo iki farklı kurgu motorunu destekler. Arayüzden tek tıkla dilediğinizi seçebilirsiniz:

| Özellik | ⚡ MoviePy (Klasik Motor) | 💎 OpenMontage (Remotion Motoru) |
| :--- | :--- | :--- |
| **Mimari** | Python tabanlı MoviePy & FFmpeg | React + Remotion tabanlı WebGL Render |
| **Kamera Hareketi** | Statik düz kesmeler (Cut) | Sinematik **Ken Burns** (Zoom-In, Pan-Left/Right) |
| **Altyazı Tipi** | Klasik satır bazlı altyazı | **Ritmik Kelime Vurgulu (Karaoke)** + Dengeli Satırlar |
| **Tipografi** | Sistem fontları | **Montserrat (Latin-Ext)** Türkçe glif korumalı font |
| **Hareketli Grafikler** | Desteklenmez | **Sayaç Kartları (Stat)** & **1/4–4/4 İlerleme Çubukları** |
| **Render Süresi** | ~30 – 45 saniye (Çok Hızlı) | ~1.5 – 3 dakika (Yüksek Kalite) |
| **İdeal Kullanım** | Hızlı denemeler, düşük donanımlı sistemler | YouTube Shorts, TikTok ve Reels için viral prodüksiyon |

---

### 💎 1. OpenMontage (Remotion) — Yeni Nesil Profesyonel Kurgu

Sosyal medya algoritmalarının istediği yüksek tutma oranlı (high retention) video formatı için geliştirilmiştir:

<p align="center">
  <img src="docs/images/openmontage_stat_card.jpg" width="46%" alt="OpenMontage Sayaç Kartı" style="border-radius: 8px;" />
  &nbsp;&nbsp;
  <img src="docs/images/openmontage_progress_card.jpg" width="46%" alt="OpenMontage İlerleme ve Altyazı" style="border-radius: 8px;" />
</p>

* **Hareketli Grafik Öğeleri (Motion Graphics):**
  * **Sayaç Kartı (Stat Card):** Videonun kancasında *"9 BAR BASINÇ"*, *"800°C ISI"* gibi dikkat çekici dinamik metrik kartları.
  * **İlerleme Çubuğu (Progress Bar):** Sahne geçişlerinde anlatılan adımı gösteren dolan ilerleme göstergeleri (*1/4 · Öğütme, 2/4 · Tamping* vb.).
* **Dinamik Ken Burns Hareketi:** Hem fotoğraflar hem de indirilen stok videolara yumuşak kamera yakınlaşması ve kaydırması uygulanır.
* **Akıllı Altyazı Dengeleme:** Yetim kelimeleri önleyen iki satırlı, sarı aktif kelime vurgulu ve kontrast kutulu modern Shorts tipografisi.
* **Nasıl Kullanılır:** WebUI'da Video Ayarları bölümünden **Kurgu Motoru: "💎 OpenMontage (Remotion)"** seçeneğini işaretleyin.

---

### ⚡ 2. MoviePy — Klasik & Ultra Hızlı Kurgu

Temel montaj ihtiyaçları ve hızlı render için optimize edilmiş hafif motor:

* **Sıfır Ek Yük:** Node.js veya React bağımlılığı gerektirmez, doğrudan Python ve FFmpeg ile saniyeler içinde çıktıyı verir.
* **Düşük Donanım Tüketimi:** Laptop veya düşük RAM'li ortamlarda kasmadan hızlıca video üretir.
* **Nasıl Kullanılır:** WebUI'da Video Ayarları bölümünden **Kurgu Motoru: "⚡ MoviePy (Klasik)"** seçeneğini işaretleyin.

---

## 🧠 Yapay Zeka Entegrasyonları (Sıfır Maliyet)

### 1. ChatGPT Plus (OpenAI Codex CLI Köprüsü)
* API kredisi satın almaya gerek yoktur. Bilgisayarınızda açık olan ChatGPT Plus/Pro oturumunu kullanır.
* Senaryo, sahne promptları ve viral kancaları doğrudan `gpt-4o` kalitesinde üretir.
* **Başlatma:** Tek tıkla `codex_bridge.bat` çalıştırılır (`http://127.0.0.1:8765`).

### 2. Yerel Fooocus AI (NVIDIA RTX Ekran Kartı)
* Bulut servislerine bağımlılığı kaldırır; kendi **NVIDIA GeForce RTX** ekran kartınızla **Juggernaut XL v8 (SDXL)** modelini çalıştırır.
* 9:16 dikey formatta, sıfır bozulmalı, 8K fotogerçekçi görsel üretimi sağlar.
* **Başlatma:** Tek tıkla `fooocus_ai.bat` çalıştırılır (`http://127.0.0.1:7865`).

---

## 📦 Kurulum Rehberi

Sistemi ihtiyacınıza göre **Docker ile** veya **Manuel (Yerel Python)** olarak kurabilirsiniz:

### Yöntem 1: Docker ile Kurulum (Önerilen)
1. **Docker Desktop** uygulamasını başlatın.
2. Projeyi klonlayın ve klasöre girin:
   ```bash
   git clone https://github.com/chwilix/MoneyPrinterTurbo-Rework.git
   cd MoneyPrinterTurbo-Rework
   ```
3. Konteynerleri başlatın:
   ```bash
   docker-compose up -d
   ```
4. Tarayıcınızdan açın:
   * **Web Arayüzü:** `http://localhost:8501`
   * **Backlot Studio:** `http://localhost:8080/backlot/`

---

### Yöntem 2: Manuel Yerel Kurulum (Python)
1. Python 3.10 veya 3.11 sanal ortamı oluşturun:
   ```bash
   python -m venv .venv
   .\.venv\Scripts\activate   # Windows
   pip install -r requirements.txt
   ```
2. OpenMontage (Remotion) paketlerini tek seferlik yükleyin:
   ```bash
   cd engines/remotion-composer
   npm install
   cd ../..
   ```
3. Servisleri başlatın:
   ```bash
   # Terminal 1 (API Motoru)
   python main.py

   # Terminal 2 (Web Arayüzü)
   streamlit run ./webui/Main.py --server.port=8501
   ```

---

## 📋 Başlatıcılar ve Servis Portları

| Dosya / Servis | Port | Açıklama |
| :--- | :--- | :--- |
| **`Main.py (WebUI)`** | `8501` | Ana video üretim stüdyosu arayüzü |
| **`Backlot Studio`** | `8080/backlot/` | Arşivlenen videolar, thumbnail stüdyosu ve viral SEO kiti |
| **`codex_bridge.bat`** | `8765` | ChatGPT Plus OAuth metin köprüsü |
| **`fooocus_ai.bat`** | `7865` | Yerel NVIDIA RTX görsel üretim motoru |
| **`studio_ai.bat`** | `8505` | Karanlık Tarih, Korku & CarTok Viral Niş Stüdyosu |

---

## 👏 Teşekkür & Atıf

Bu proje, açık kaynak topluluğuna harika bir temel sunan orijinal [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) projesinin geliştirilmiş ve zenginleştirilmiş sürümüdür.
