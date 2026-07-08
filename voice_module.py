import os
import queue
import logging
import threading
import time
from typing import Callable, Optional
import numpy as np
import sounddevice as sd
import pyttsx3
from faster_whisper import WhisperModel

# Loglama ayarları
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("VoiceModule")

class TTSWorker(threading.Thread):
    """
    Arka planda çalışan Text-to-Speech (TTS) işçisi.
    Ana programın kilitlenmesini (blocking) önlemek için kuyruk tabanlı bir yapıyla çalışır.
    """
    def __init__(self, rate: int = 175, volume: float = 1.0):
        super().__init__(daemon=True)
        self.queue = queue.Queue()
        self.rate = rate
        self.volume = volume
        self.is_running = True
        self._speech_lock = threading.Lock()
        self.start()

    def speak(self, text: str, callback: Optional[Callable[[], None]] = None):
        """Konuşulacak metni kuyruğa ekler."""
        self.queue.put((text, callback))

    def stop(self):
        """TTS motorunu sonlandırır."""
        self.is_running = False
        self.queue.put((None, None))

    def run(self):
        # pyttsx3 motorunu bu thread içinde başlatmak, Windows COM apartmanı hata riskini önler.
        try:
            engine = pyttsx3.init()
            # Windows'ta yüklü olan Türkçe sesi seçmeye çalış
            voices = engine.getProperty('voices')
            tr_voice_found = False
            for voice in voices:
                if "turkish" in voice.name.lower() or "tr" in voice.id.lower():
                    engine.setProperty('voice', voice.id)
                    tr_voice_found = True
                    logger.info(f"TTS: Türkçe ses bulundu ve seçildi: {voice.name}")
                    break
            if not tr_voice_found and voices:
                logger.warning("TTS: Türkçe ses bulunamadı, varsayılan ses kullanılacak.")
            
            engine.setProperty('rate', self.rate)
            engine.setProperty('volume', self.volume)
        except Exception as e:
            logger.error(f"TTS Motoru başlatılamadı: {e}")
            return

        while self.is_running:
            try:
                text, callback = self.queue.get(timeout=0.5)
            except queue.Empty:
                continue

            if text is None:
                break

            with self._speech_lock:
                try:
                    logger.info(f"TTS Konuşuyor: {text}")
                    engine.say(text)
                    engine.runAndWait()
                except Exception as e:
                    logger.error(f"TTS Konuşma Hatası: {e}")
                finally:
                    self.queue.task_done()
                    if callback:
                        try:
                            callback()
                        except Exception as cb_err:
                            logger.error(f"TTS Callback Hatası: {cb_err}")


class STTWorker(threading.Thread):
    """
    Arka planda mikrofonu dinleyen ve ses algılandığında faster-whisper ile metne çeviren Speech-to-Text (STT) işçisi.
    Enerji eşiği bazlı (RMS) basit bir VAD (Ses Aktivite Algılama) mekanizması barındırır.
    """
    def __init__(
        self,
        model_size: str = "base",
        device: str = "cpu",
        compute_type: str = "int8",
        energy_threshold: float = 0.02,
        silence_duration: float = 1.5,
        min_speech_duration: float = 0.5,
        callback: Optional[Callable[[str], None]] = None
    ):
        super().__init__(daemon=True)
        self.model_size = model_size
        self.device = device
        self.compute_type = compute_type
        self.energy_threshold = energy_threshold
        self.silence_duration = silence_duration
        self.min_speech_duration = min_speech_duration
        self.callback = callback
        
        self.is_listening = False
        self.is_paused = False
        self._stop_event = threading.Event()
        self.audio_queue = queue.Queue()

    def pause(self):
        """Dinlemeyi geçici olarak durdurur ve tamponu temizler."""
        self.is_paused = True
        logger.info("STT: Dinleme askıya alındı (TTS konuşuyor olabilir).")

    def resume(self):
        """Dinlemeyi devam ettirir."""
        self.is_paused = False
        logger.info("STT: Dinleme aktif.")

    def stop(self):
        """STT çalışmasını tamamen durdurur."""
        self._stop_event.set()
        self.is_listening = False

    def run(self):
        # Modeli bu thread içinde yüklemek açılışta ana thread'in donmasını engeller.
        logger.info(f"STT: faster-whisper modeli yükleniyor ({self.model_size})...")
        try:
            model = WhisperModel(
                self.model_size,
                device=self.device,
                compute_type=self.compute_type
            )
            logger.info("STT: faster-whisper modeli başarıyla yüklendi.")
        except Exception as e:
            logger.error(f"STT: faster-whisper modeli yüklenemedi: {e}")
            return

        self.is_listening = True
        
        sample_rate = 16000
        chunk_duration = 0.1  # 100ms chunks
        chunk_size = int(sample_rate * chunk_duration)
        
        audio_buffer = []
        is_speaking = False
        silence_counter = 0
        
        def audio_input_callback(indata, frames, time_info, status):
            if status:
                logger.warning(f"Audio Giriş Hatası: {status}")
            self.audio_queue.put(indata.copy())

        # Mikrofon giriş akışını başlat
        try:
            stream = sd.InputStream(
                samplerate=sample_rate,
                channels=1,
                dtype='float32',
                callback=audio_input_callback,
                blocksize=chunk_size
            )
        except Exception as e:
            logger.error(f"Mikrofon girişi başlatılamadı: {e}")
            return

        with stream:
            logger.info("STT: Dinleme döngüsü başladı. Konuşabilirsiniz...")
            while not self._stop_event.is_set():
                try:
                    # 100ms'lik ses verisini kuyruktan al
                    data = self.audio_queue.get(timeout=0.2)
                except queue.Empty:
                    continue

                # Eğer duraklatılmışsak veriyi işlemeden at ve kuyruğu boşalt
                if self.is_paused:
                    while not self.audio_queue.empty():
                        self.audio_queue.get()
                    audio_buffer = []
                    is_speaking = False
                    silence_counter = 0
                    time.sleep(0.05)
                    continue

                # RMS Enerjisini hesapla
                rms = np.sqrt(np.mean(data**2))
                
                if rms > self.energy_threshold:
                    if not is_speaking:
                        logger.info("STT: Konuşma algılandı, ses kaydediliyor...")
                        is_speaking = True
                    audio_buffer.append(data)
                    silence_counter = 0
                else:
                    if is_speaking:
                        audio_buffer.append(data)
                        silence_counter += 1
                        
                        # Sessizlik süresini kontrol et
                        seconds_of_silence = (silence_counter * chunk_size) / sample_rate
                        if seconds_of_silence >= self.silence_duration:
                            # Konuşma tamamlandı
                            logger.info("STT: Sessizlik algılandı, ses işleniyor...")
                            
                            # Tamponu birleştir ve tek boyutlu diziye çevir
                            audio_data = np.concatenate(audio_buffer, axis=0).flatten()
                            
                            # Durumları sıfırla
                            audio_buffer = []
                            is_speaking = False
                            silence_counter = 0
                            
                            # Konuşma süresinin minimum sınırı geçip geçmediğini kontrol et
                            duration_seconds = len(audio_data) / sample_rate
                            if duration_seconds >= self.min_speech_duration:
                                logger.info(f"STT: {duration_seconds:.2f} saniyelik ses deşifre ediliyor...")
                                try:
                                    # faster-whisper ile Türkçe çıkarım yap
                                    # vad_filter=True ile ikincil bir ses filtresi uygular
                                    segments, info = model.transcribe(
                                        audio_data,
                                        beam_size=5,
                                        language="tr",
                                        vad_filter=True
                                    )
                                    transcription = "".join([segment.text for segment in segments]).strip()
                                    
                                    if transcription:
                                        logger.info(f"STT Başarılı: '{transcription}'")
                                        if self.callback:
                                            try:
                                                self.callback(transcription)
                                            except Exception as cb_err:
                                                logger.error(f"STT Callback Hatası: {cb_err}")
                                    else:
                                        logger.info("STT: Ses analiz edildi ancak metin bulunamadı.")
                                except Exception as dec_err:
                                    logger.error(f"STT Deşifre Hatası: {dec_err}")
                            else:
                                logger.info("STT: Kaydedilen ses çok kısa olduğu için yoksayıldı.")


class VoiceModule:
    """
    LocalAI-Agent asistanının ses motorlarını (STT ve TTS) bir araya getiren yüksek seviyeli arayüz.
    Asenkron ve geri çağırmalı (callback) bir mimari sunar.
    """
    def __init__(
        self,
        tts_rate: int = 175,
        tts_volume: float = 1.0,
        whisper_model_size: str = "base",
        whisper_device: str = "cpu",
        energy_threshold: float = 0.02,
        silence_duration: float = 1.5
    ):
        self.tts_rate = tts_rate
        self.tts_volume = tts_volume
        self.whisper_model_size = whisper_model_size
        self.whisper_device = whisper_device
        self.energy_threshold = energy_threshold
        self.silence_duration = silence_duration
        
        self.tts_worker: Optional[TTSWorker] = None
        self.stt_worker: Optional[STTWorker] = None
        
        # TTS konuşurken STT'nin kendi sesini dinlemesini önlemek için kilitleme durumu
        self._is_speaking = False

    def initialize_tts(self):
        """TTS motorunu başlatır."""
        if not self.tts_worker:
            self.tts_worker = TTSWorker(rate=self.tts_rate, volume=self.tts_volume)
            logger.info("VoiceModule: TTS Worker başlatıldı.")

    def initialize_stt(self, callback: Callable[[str], None]):
        """STT motorunu başlatır ve dinlemeyi devreye alır."""
        if not self.stt_worker:
            self.stt_worker = STTWorker(
                model_size=self.whisper_model_size,
                device=self.whisper_device,
                energy_threshold=self.energy_threshold,
                silence_duration=self.silence_duration,
                callback=callback
            )
            self.stt_worker.start()
            logger.info("VoiceModule: STT Worker başlatıldı.")

    def speak(self, text: str, callback: Optional[Callable[[], None]] = None):
        """
        Metni arka planda sesli konuşur. Konuşma süresince STT'yi duraklatır.
        
        Args:
            text (str): Konuşulacak metin.
            callback (Callable): Konuşma bittiğinde çalıştırılacak fonksiyon.
        """
        self.initialize_tts()
        
        # Eğer STT aktifse ses döngüsünü engellemek için duraklat
        if self.stt_worker:
            self.stt_worker.pause()
            
        def on_speech_finished():
            # TTS bittikten sonra STT'yi yeniden aktif et
            if self.stt_worker:
                self.stt_worker.resume()
            if callback:
                callback()

        self.tts_worker.speak(text, on_speech_finished)

    def shutdown(self):
        """Tüm arka plan işçilerini durdurur."""
        logger.info("VoiceModule kapatılıyor...")
        if self.tts_worker:
            self.tts_worker.stop()
            self.tts_worker.join()
        if self.stt_worker:
            self.stt_worker.stop()
            self.stt_worker.join()
        logger.info("VoiceModule başarıyla kapatıldı.")
