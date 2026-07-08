import os
import re
import sys
import time
import queue
import json
import logging
from typing import List, Dict, Tuple, Optional

# LocalAI-Agent Modülleri
from llm_engine import OpenVINOLLEngine
from voice_module import VoiceModule
import tools

# Loglama seviyesini WARNING yapıyoruz ki terminalde temiz bir görünüm olsun
logging.getLogger("OpenVINOLLEngine").setLevel(logging.WARNING)
logging.getLogger("VoiceModule").setLevel(logging.WARNING)
logging.getLogger("SystemTools").setLevel(logging.WARNING)

# ASCII Banner
BANNER = """
==================================================================
  _____  _    _  _   _  _____  _______  ______  _____   
 |  __ \| |  | || \ | |/ ____||__   __||  ____||  __ \  
 | |__) || |  | ||  \| || (___    | |   | |__   | |__) | 
 |  ___/ | |  | || . ` | \___ \   | |   |  __|  |  _  /  
 | |     | |__| || |\  | ____) |  | |   | |____ | | \ \  
 |_|      \____/ |_| \_||_____/   |_|   |______||_|  \_\ 
                                                         
  >>> Intel Core Ultra & OpenVINO Yerel Kişisel Asistan <<<
==================================================================
"""

# Gelişmiş Sistem Promptu (Araç kullanımı ve format talimatı içerir)
SYSTEM_PROMPT = """Sen LocalAI-Agent adında, tamamen yerel çalışan Türkçe bir kişisel asistansın.
Kullanıcıların sorularına yanıt vermeli ve gerektiğinde bilgisayarda dosya/sistem işlemlerini yürütmek için aşağıdaki araçları çağırmalısın.

Kullanabileceğin Araçlar:
1. read_file(path): Belirtilen metin dosyasının içeriğini okur.
   Çağırma Formatı: [CALL: {"tool": "read_file", "parameters": {"path": "dosya_yolu"}}]
   
2. write_file(path, content): Metin dosyasına içerik yazar. (Kritik: Güvenlik onaylıdır).
   Çağırma Formatı: [CALL: {"tool": "write_file", "parameters": {"path": "dosya_yolu", "content": "dosya_icerigi"}}]
   
3. delete_file(path): Dosyayı siler. (Kritik: Güvenlik onaylıdır).
   Çağırma Formatı: [CALL: {"tool": "delete_file", "parameters": {"path": "dosya_yolu"}}]
   
4. get_system_status(): Sistem durumunu (CPU ve RAM kullanımını) getirir.
   Çağırma Formatı: [CALL: {"tool": "get_system_status", "parameters": {}}]

Kurallar:
- Bir araç çağırmak istediğinde, cevabına SADECE [CALL: ...] formatında başlamalısın ve başka hiçbir şey (açıklama, sohbet vb.) yazmamalısın.
- Araç sonucu sana bildirildiğinde, sonucu değerlendirip kullanıcıya Türkçe, anlaşılır ve seslendirilebilir nihai bir yanıt üret.
- Araç çağırmaya gerek yoksa, doğrudan Türkçe cevap ver.
"""

def parse_tool_call(response: str) -> Optional[Tuple[str, Dict]]:
    """
    LLM yanıtını analiz ederek bir araç çağrısı olup olmadığını tespit eder.
    Hem JSON tabanlı formatı hem de regex fallback'ini destekler.
    """
    response = response.strip()
    
    # 1. JSON Formatı Denemesi: [CALL: {"tool": "...", "parameters": {...}}]
    json_match = re.search(r'\[CALL:\s*(\{.*\})\s*\]', response, re.DOTALL)
    if json_match:
        try:
            data = json.loads(json_match.group(1))
            tool_name = data.get("tool")
            args = data.get("parameters", {})
            return tool_name, args
        except Exception:
            pass # Hata durumunda regex fallback'ine geç
            
    # 2. Regex Fallback Denemesi: [CALL: tool_name(param=val)]
    str_match = re.search(r'\[CALL:\s*(\w+)\((.*)\)\]', response, re.DOTALL)
    if str_match:
        tool_name = str_match.group(1)
        args_str = str_match.group(2).strip()
        args = {}
        # key="val" veya key='val' veya key=val eşleştirmesi
        pattern = r'(\w+)\s*=\s*(?:"([^"]*)"|\'([^\']*)\'|([^\s,]+))'
        for arg_match in re.finditer(pattern, args_str):
            key = arg_match.group(1)
            val = arg_match.group(2) or arg_match.group(3) or arg_match.group(4)
            args[key] = val
        return tool_name, args
        
    return None

def execute_tool(name: str, args: Dict) -> str:
    """Belirtilen aracı argümanlarıyla birlikte çalıştırır."""
    print(f"\n[SİSTEM] Araç çalıştırılıyor: {name}({args})")
    
    if name == "get_system_status":
        return tools.get_system_status()
        
    elif name == "read_file":
        path = args.get("path")
        if not path:
            return "Error: Eksik parametre 'path'."
        return tools.read_file(path)
        
    elif name == "write_file":
        path = args.get("path")
        content = args.get("content")
        if not path or content is None:
            return "Error: Eksik parametre 'path' veya 'content'."
        return tools.write_file(path, content)
        
    elif name == "delete_file":
        path = args.get("path")
        if not path:
            return "Error: Eksik parametre 'path'."
        return tools.delete_file(path)
        
    else:
        return f"Error: '{name}' adında bir araç bulunamadı."


def main():
    print(BANNER)
    print("[SİSTEM] Modüller yükleniyor, lütfen bekleyin...")
    
    # 1. LLM Motorunu Başlat
    # Varsayılan Qwen/Qwen2.5-1.5B-Instruct modelini kullanıyoruz.
    # Cihazınızda GPU aktif ise device="GPU" veya device="AUTO" geçebilirsiniz.
    llm = OpenVINOLLEngine(
        model_id="Qwen/Qwen2.5-1.5B-Instruct",
        cache_dir="model_cache",
        device="CPU",
        use_quantization=True,
        quantization_bits=4
    )
    
    # 2. Olay Kuyruğu ve Ses Modülü Kurulumu
    event_queue = queue.Queue()
    
    def on_speech_detected(text: str):
        """STT bir cümle algıladığında tetiklenir ve olayı kuyruğa atar."""
        event_queue.put(("speech", text))
        
    # Ses modülünü başlat (Hızlı yükleme için whisper modelini 'tiny' seçtik)
    voice = VoiceModule(
        whisper_model_size="tiny",
        whisper_device="cpu",
        energy_threshold=0.02,
        silence_duration=1.5
    )
    voice.initialize_tts()
    voice.initialize_stt(callback=on_speech_detected)
    
    # Sohbet Geçmişi (Chat Memory)
    conversation_history = [{"role": "system", "content": SYSTEM_PROMPT}]
    
    # Karşılama mesajı yap
    welcome_text = "Merhaba, ben LocalAI-Agent. Ses sistemim ve araçlarım aktif edildi. Size nasıl yardımcı olabilirim?"
    print(f"\n[LocalAI-Agent]: {welcome_text}")
    voice.speak(welcome_text)
    
    print("\n>>> LocalAI-Agent hazır. Dinleniyor... (Konuşabilirsiniz)")
    print(">>> Çıkış yapmak için CTRL+C tuşlayın.\n")
    
    # Ana Olay Döngüsü (Event Loop)
    while True:
        try:
            # Bloklamayan kuyruk okuması (1 saniye zaman aşımı)
            try:
                event_type, data = event_queue.get(timeout=1.0)
            except queue.Empty:
                continue
            
            if event_type == "speech":
                user_speech = data
                print(f"\n[Kullanıcı]: {user_speech}")
                
                # Asistan düşünürken/işlem yaparken dinlemeyi duraklat
                if voice.stt_worker:
                    voice.stt_worker.pause()
                
                # Kullanıcı metnini geçmişe ekle
                conversation_history.append({"role": "user", "content": user_speech})
                
                # Bellek sınırlandırma (Sistem promptu hariç son 10 mesajı tut)
                if len(conversation_history) > 11:
                    conversation_history = [conversation_history[0]] + conversation_history[-10:]
                
                # Çoklu araç çağrısı döngüsü (Maksimum 3 tur)
                max_tool_runs = 3
                tool_run_count = 0
                final_response = ""
                
                while tool_run_count < max_tool_runs:
                    print("[LOCALAI-AGENT DÜŞÜNÜYOR...]")
                    # LLM'den cevap üret
                    response = llm.generate_response(conversation_history)
                    
                    # Araç çağrısı var mı kontrol et
                    tool_call = parse_tool_call(response)
                    
                    if not tool_call:
                        # Araç çağrısı yoksa bu nihai cevaptır
                        final_response = response
                        break
                    
                    # Araç çağrısı varsa yürüt
                    tool_name, tool_args = tool_call
                    tool_result = execute_tool(tool_name, tool_args)
                    print(f"[ARAÇ ÇIKTI]: {tool_result}")
                    
                    # Araç adımı geçmişe ekle
                    conversation_history.append({"role": "assistant", "content": response})
                    conversation_history.append({
                        "role": "user", 
                        "content": f"Sistem Geri Bildirimi (Araç Sonucu): {tool_result}"
                    })
                    
                    tool_run_count += 1
                
                if not final_response:
                    final_response = "Üzgünüm, işleminizi gerçekleştiremedim veya araç çağrısı sınırı aşıldı."
                
                # Nihai cevabı geçmişe ekle ve konuş
                conversation_history.append({"role": "assistant", "content": final_response})
                print(f"[LocalAI-Agent]: {final_response}")
                
                # Konuşmayı başlat (Konuşma bitiminde STT otomatik olarak resume edilecektir)
                voice.speak(final_response)
                
        except KeyboardInterrupt:
            print("\n[SİSTEM] Kapatılıyor...")
            break
        except Exception as e:
            print(f"\n[SİSTEM HATA]: {e}")
            # Hata durumunda STT'yi kurtar ve dinlemeye devam et
            if voice.stt_worker:
                voice.stt_worker.resume()
                
    # Temiz kapanış
    voice.shutdown()
    print("[SİSTEM] LocalAI-Agent başarıyla kapatıldı. İyi günler!")

if __name__ == "__main__":
    main()
