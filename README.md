# LocalAI-Agent

LocalAI-Agent, **Intel Core Ultra** işlemciler üzerinde en yüksek performansla çalışmak üzere tasarlanmış, **tamamen yerel (local) ve çevrimdışı (offline)** çalışan, sesli ve siber güvenlik odaklı bir kişisel yapay zeka asistanıdır.

İnternet bağlantısına ihtiyaç duymadan çalışabilen bu ajan; yerel ses tanıma (STT), seslendirme (TTS), optimize bir dil modeli (LLM) motoru ve bilgisayar üzerinde kontrollü işlemler gerçekleştirebilen korumalı sistem araçları (dosya okuma/yazma/silme, CPU/RAM takibi) sunar.

---

## 🚀 Öne Çıkan Özellikler

- **Donanım Hızlandırma (Intel OpenVINO & Optimum-Intel):** Dil modeli olarak `Qwen2.5-1.5B-Instruct` kullanır. İlk çalıştırmada modeli **INT4 ağırlık sıkıştırmasıyla (Weight Quantization)** OpenVINO IR formatına derleyerek CPU/GPU üzerinde minimum RAM kullanımı ve maksimum hızla çalıştırır.
- **Kesintisiz ve Kilitlenmeyen (Non-blocking) Yapı:** Ses alma, düşünme ve konuşma süreçleri çok kanallı (Multi-threaded) ve olay kuyruğu (Queue-based Event Loop) mimarisiyle yönetilir. Asistan konuşurken veya dinlerken ana döngü asla donmaz.
- **Yankı ve Döngü Önleme:** Asistan TTS ile ses çıkışı verirken, mikrofon dinleme (STT) otomatik olarak askıya alınır. Böylece asistanın kendi sesini duyup tekrar işlemesi engellenir.
- **Siber Güvenlik Katmanı:** Ajanın bilgisayarda gerçekleştireceği kritik yazma (`write_file`) ve silme (`delete_file`) işlemleri doğrudan yürütülmez. Konsol üzerinden kullanıcıdan dinamik onay `(Y/N)` istenir. Kullanıcı onaylamadığı sürece hiçbir işlem yapılmaz.
- **Yerel Çevrimdışı STT & TTS:** Çevrimdışı ses tanıma için `faster-whisper`, hızlı ve sisteme yük getirmeyen yerel seslendirme için Windows SAPI5 tabanlı `pyttsx3` kullanır.

---

## 🛠️ Kurulum Adımları

LocalAI-Agent'ı yerel cihazınızda çalıştırmak için aşağıdaki adımları sırasıyla uygulayın:

### 1. Depoyu Klonlayın
Projeyi yerel bilgisayarınıza indirin ve dizine geçiş yapın:
```bash
cd LocalAI-Agent
```

### 2. Sanal Ortam (Virtual Environment) Oluşturun
Python sanal ortamı oluşturup aktif hale getirin:

**Windows (PowerShell):**
```powershell
python -m venv venv
.\venv\Scripts\Activate.ps1
```

**Linux / macOS:**
```bash
python3 -m venv venv
source venv/bin/activate
```

### 3. Bağımlılıkları Yükleyin
`requirements.txt` dosyasında yer alan gerekli tüm yerel kütüphaneleri kurun:
```bash
pip install -r requirements.txt
```

---

## 🎮 Çalıştırma ve Kullanım

Sistem bileşenlerini ve asistanı başlatmak için:
```bash
python main.py
```

> [!NOTE]
> **İlk Çalıştırma Uyarısı:** Ajan ilk kez çalıştırıldığında dil modeli ve Whisper modeli Hugging Face üzerinden otomatik olarak indirilecek ve OpenVINO ile INT4 sıkıştırması uygulanarak derlenecektir. Bu işlem internet hızınıza bağlı olarak birkaç dakika sürebilir. Sonraki açılışlar tamamen yerel ve internet gerektirmeden saniyeler içinde gerçekleşecektir.

### 🗣️ Örnek Test Senaryoları (Mikrofon ile)

Asistan aktifleştiğinde mikrofona konuşarak aşağıdaki işlevleri gerçekleştirebilirsiniz:

1. **Sohbet:** *"Yapay zeka nedir, kısaca açıklar mısın?"*
2. **Sistem Durumu İzleme:** *"Bilgisayarımın sistem durumu nedir?"* (CPU ve RAM yüzdelerini sesli ve yazılı olarak raporlar).
3. **Korumalı Dosya Yazma:** *"notlar.txt dosyasına 'Bugün harika bir gün' yaz."* (Konsolda Y/N onayı istenir, `Y` yazıldığında dosya oluşturulur).
4. **Dosya Okuma:** *"notlar.txt dosyasını oku."* (Dosyadaki içeriği seslendirir).
5. **Korumalı Dosya Silme:** *"notlar.txt dosyasını sil."* (Konsolda Y/N onayı istenir, onaylandığında dosya silinir).

---

## 📂 Proje Yapısı

```text
├── main.py            # Ana olay döngüsü ve orkestratör
├── llm_engine.py      # OpenVINO LLM (INT4) motoru
├── voice_module.py    # Multi-threaded STT & TTS modülü
├── tools.py           # Güvenlik korumalı dosya ve sistem araçları
├── requirements.txt   # Python bağımlılıkları listesi
├── .gitignore         # Gereksiz dosyaları hariç tutma kuralları
├── test_engine.py     # Bağımsız LLM motoru testi
├── test_voice.py      # Bağımsız ses modülü testi
└── test_tools.py      # Bağımsız sistem araçları ve güvenlik testi
```

---

## 🛡️ Siber Güvenlik Bildirimi

Ajan, kullanıcı güvenliğini en üst düzeyde tutmak amacıyla **hiçbir harici bulut API'si veya uzaktan yönetim sunucusu kullanmaz.** Tüm veri işleme, ses tanıma ve model çıkarımı yerel cihazınızda yürütülür. Ayrıca `.gitignore` yapılandırması sayesinde hassas yerel dosyalarınız (`.env`, büyük model dosyaları ve sanal ortamlar) asla uzak depoya sızdırılmaz.
