import time
import sys
from voice_module import VoiceModule

def main():
    print("--- LocalAI-Agent Ses Modülü Testi Başlatılıyor ---")
    
    # Test için daha hızlı inen "tiny" modelini kullanıyoruz
    # Gerçek kullanımda daha iyi Türkçe performansı için "base" veya "small" seçilebilir.
    whisper_model = "tiny"
    
    print(f"STT Model Boyutu: {whisper_model}")
    print("Modüller yükleniyor... (İlk çalıştırmada whisper modeli indirilecektir)")
    
    # VoiceModule örneğini oluştur (cihaz CPU olarak ayarlandı)
    voice = VoiceModule(
        whisper_model_size=whisper_model,
        whisper_device="cpu",
        energy_threshold=0.02,  # Ortam gürültüsüne göre bu değeri artırıp azaltabilirsiniz
        silence_duration=1.5    # Konuşma bittikten sonra beklenecek sessizlik süresi (saniye)
    )
    
    # STT için geri çağırma (callback) fonksiyonu
    def on_speech_detected(text):
        print(f"\n[Algılanan Ses]: {text}")
        # Kullanıcının söylediğini TTS ile geri oku (yankı yapma engeli test ediliyor)
        response_text = f"Söylediğiniz sözü duydum: {text}"
        voice.speak(response_text)
        print("[Asistan Konuşuyor...]")

    # TTS ve STT'yi başlat
    print("\nTTS başlatılıyor...")
    voice.initialize_tts()
    
    print("STT başlatılıyor ve dinlemeye geçiliyor...")
    voice.initialize_stt(callback=on_speech_detected)
    
    # Karşılama konuşması yap
    voice.speak("Merhaba, ben LocalAI-Agent. Ses sistemim aktif edildi. Lütfen konuşmaya başlayın, sizi dinliyorum.")
    
    print("\n>>> Sistem Aktif! Mikrofonunuza konuşabilirsiniz.")
    print(">>> Programı sonlandırmak için CTRL+C tuşlarına basın.\n")
    
    try:
        # Programın arka planda çalışmaya devam etmesini sağla
        while True:
            time.sleep(1)
    except KeyboardInterrupt:
        print("\nTest sonlandırılıyor...")
    finally:
        # Arka plan thread'lerini temiz bir şekilde kapat
        voice.shutdown()
        print("Test tamamlandı. Görüşmek üzere!")

if __name__ == "__main__":
    main()
