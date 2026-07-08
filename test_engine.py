import sys
import time
from llm_engine.py import OpenVINOLLEngine  # Hata olmaması için local import veya direkt import

# test_engine.py aynı klasörde olduğu için direkt import edilebilir:
from llm_engine import OpenVINOLLEngine

def main():
    print("--- LocalAI-Agent LLM Engine Test Başlatılıyor ---")
    
    # Test için hafif ve hızlı bir model kullanıyoruz (Qwen2.5-0.5B-Instruct)
    # Gerçek kullanımda 'Qwen/Qwen2.5-1.5B-Instruct' veya 'microsoft/Phi-3.5-mini-instruct' seçilebilir.
    model_id = "Qwen/Qwen2.5-0.5B-Instruct"
    cache_dir = "model_cache_test"
    
    print(f"Model ID: {model_id}")
    print(f"Önbellek Dizin: {cache_dir}")
    print("Motor yükleniyor... (İlk çalıştırmada model indirilip OpenVINO IR formatına dönüştürülecektir)")
    
    start_time = time.time()
    try:
        engine = OpenVINOLLEngine(
            model_id=model_id,
            cache_dir=cache_dir,
            device="CPU",
            use_quantization=True,
            quantization_bits=4
        )
    except Exception as e:
        print(f"Hata: Motor yüklenemedi: {e}")
        sys.exit(1)
        
    init_duration = time.time() - start_time
    print(f"Motor yükleme/derleme tamamlandı. Geçen süre: {init_duration:.2f} saniye.\n")
    
    # Test 1: generate_response (Tam cevap üretme)
    prompt1 = "Yapay zeka nedir? Çok kısa, tek cümlelik bir açıklama yap."
    print(f"Test 1 - Soru: {prompt1}")
    print("Cevap bekleniyor...")
    
    start_time = time.time()
    response = engine.generate_response(prompt1, system_prompt="Sen kısa ve net cevaplar veren bir asistansın.")
    duration = time.time() - start_time
    
    print(f"Cevap:\n{response}")
    print(f"Süre: {duration:.2f} saniye.\n")
    
    # Test 2: generate_stream (Akış şeklinde cevap üretme)
    prompt2 = "Neden gökyüzü mavidir? 2-3 cümleyle açıklar mısın?"
    print(f"Test 2 (Streaming) - Soru: {prompt2}")
    print("Cevap akışı:")
    
    start_time = time.time()
    stream = engine.generate_stream(prompt2, system_prompt="Sen yardımsever bir asistansın.")
    
    for token in stream:
        print(token, end="", flush=True)
    print()
    
    duration = time.time() - start_time
    print(f"Streaming Süresi: {duration:.2f} saniye.\n")
    
    print("--- Test Tamamlandı ---")

if __name__ == "__main__":
    main()
