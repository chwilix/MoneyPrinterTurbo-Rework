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
* **Sınırsız & Ücretsiz Görseller:** Bulut kotalarına takılmadan, kendi **NVIDIA GeForce RTX (4050 / 3060 vb.)** ekran kartınızla **Juggernaut XL v8 (SDXL)** motorunu kullanarak fotogerçekçi, sinematik ve sıfır bozulmalı 768x1344 (9:16 Reels/Shorts/TikTok) dikey görseller üretir.
* **`fooocus_ai.bat`:** Masaüstünüzden veya proje dizininden bağımsız olarak tek tıkla Fooocus motorunu başlatan pratik başlatıcı.
* **Akıllı Yedekleme (Smart Fallback):** Fooocus kapalı olduğunda video üretiminiz asla aksamaz; sistem otomatik olarak ücretsiz bulut Flux servisine geçiş yapar. Fooocus açıldığında ise anında yerel ekran kartınıza döner.

### 3. 🇹🇷 %100 Türkçe Arayüz & Gelişmiş Yapılandırma
* Streamlit Web arayüzü ve API için eksiksiz Türkçe dil desteği.
* LLM Seçeneklerinde doğrudan **"OpenAI Codex (ChatGPT Plus/Pro OAuth)"** modu.
* Ayrılmış, bağımsız kontrol pencereleri ile tam sistem hakimiyeti.

### 4. 🎬 Backlot Studio & Viral Sosyal Medya Kiti
* Otomatik sahne değiştirici, AI kanca (hook) analizi, viral kapak stüdyosu ve tek tıkla kopyalanabilen başlık/açıklama/etiket setleri.

---

## 🏗️ Sistem Mimarisi

```mermaid
graph TD
    UI["🖥️ Web Arayüzü (Port 8501)<br/>Streamlit"] -->|Video İsteği| API["⚙️ MoneyPrinterTurbo API (Port 8080)<br/>Docker / Python"]
    API -->|LLM & Görsel Talepleri| Bridge["🌉 Codex Bridge (Port 8765)<br/>FastAPI / Python"]
    
    Bridge -->|Senaryo & Metin| Codex["💬 ChatGPT Plus / Pro<br/>(Codex CLI OAuth)"]
    Bridge -->|Yerel Görsel Üretimi| Fooocus["🎨 Fooocus Engine (Port 7865)<br/>NVIDIA RTX 4050 + Juggernaut XL"]
    Bridge -.->|Yedek Bulut| Flux["☁️ Flux Cloud (Pollinations)"]
```

---

## ⚡ Hızlı Başlangıç (3 Adımda Çalıştırma)

### 1. Adım: MoneyPrinterTurbo'yu Başlatın
Docker Desktop açıkken proje dizininde terminali açıp şu komutu çalıştırın:
```bash
docker-compose up -d
```
*(WebUI: `http://localhost:8501` - API: `http://localhost:8080`)*

### 2. Adım: Codex Köprüsünü Açın (Metin/Senaryo İçin)
Masaüstündeki kısayoldan veya proje ana dizinindeki **`codex_bridge.bat`** dosyasına çift tıklayın.
* Bu pencere açık kaldığı sürece ChatGPT Plus hesabınız üzerinden senaryolar ücretsiz üretilir.

### 3. Adım: (Opsiyonel / Önerilen) Fooocus'u Açın (Görseller İçin)
Masaüstündeki kısayoldan veya proje ana dizinindeki **`fooocus_ai.bat`** dosyasına çift tıklayın.
* Kendi NVIDIA ekran kartınızla stüdyo kalitesinde resimler üretmek istediğinizde bu pencereyi açık tutun.
* Ekran kartınızı kullanmak istemediğiniz zamanlarda pencereyi kapatabilirsiniz; sistem otomatik olarak bulut motorunu devreye sokar.

---

## 🖥️ Web Arayüzünden Video Üretimi

1. Tarayıcınızdan **`http://localhost:8501`** adresine gidin.
2. **Ayarlar (Settings) > LLM Ayarları** sekmesinde:
   - **LLM Sağlayıcı:** `OpenAI`
   - **Kimlik Doğrulama:** `OpenAI Codex (ChatGPT Plus/Pro OAuth)` seçili olduğundan ve yeşil onay aldığından emin olun.
3. **Temel Ayarlar** sekmesinde video konunuzu yazın, seslendirmenizi seçin ve **"Video Oluştur"** butonuna basın!

---

## 📋 Dosya Yapısı & Başlatıcılar

| Dosya / Dizin | Görevi |
| :--- | :--- |
| **`codex_bridge.bat`** | ChatGPT Plus (Codex) metin köprüsünü Windows üzerinde Port 8765'te çalıştırır. |
| **`fooocus_ai.bat`** | Yerel Fooocus AI motorunu NVIDIA RTX ekran kartıyla Port 7865'te başlatır. |
| **`codex_bridge.py`** | Docker ile yerel yapay zeka modelleri arasındaki API çevirici sunucu. |
| **`app/services/llm.py`** | Codex CLI OAuth bağlantı mantığı ve zaman aşımı optimizasyonları. |
| **`webui/Main.py`** | Genişletilmiş ve Türkçeleştirilmiş Streamlit kullanıcı arayüzü. |
| **`webui/i18n/tr.json`** | Eksiksiz Türkçe dil çeviri dosyası. |

---

## ❓ Sıkça Sorulan Sorular (SSS)

**S: Fooocus çalıştırmak laptop veya masaüstü ekran kartıma zarar verir mi?**  
**C:** Kesinlikle hayır. Fooocus bir görsel üretirken kartı sadece 30-40 saniye çalıştırır ve işi bitince kart hemen boştaki düşük güç durumuna döner. Saatlerce oynanan 3D oyunlara kıyasla ekran kartını çok daha az yorar.

**S: Fooocus AI penceresini açmazsam video oluşturabilir miyim?**  
**C:** Evet! Köprü sistemimiz akıllı yedekleme (*fallback*) özelliğine sahiptir. Fooocus kapalıysa görseller otomatik olarak ücretsiz bulut servisi (Flux) üzerinden çizilir.

**S: Başka görsel modelleri (Checkpoint / LoRA) ekleyebilir miyim?**  
**C:** Evet, `Fooocus/models/checkpoints` klasörüne dilediğiniz SDXL modelini ekleyebilir ve yapılandırma dosyasından modelinizi değiştirebilirsiniz.

---

## 👏 Teşekkür & Atıf

Bu proje, harika bir temel sunan orijinal [harry0703/MoneyPrinterTurbo](https://github.com/harry0703/MoneyPrinterTurbo) projesinin geliştirilmiş ve özelleştirilmiş bir sürümüdür. Orijinal yazarlara ve tüm açık kaynak katkıcılarına teşekkür ederiz.
