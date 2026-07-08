import os
import logging
from typing import List, Dict, Union, Generator
from transformers import AutoTokenizer, TextIteratorStreamer
from optimum.intel import OVModelForCausalLM, OVWeightQuantizationConfig
from threading import Thread

# Loglama ayarları
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("OpenVINOLLEngine")

class OpenVINOLLEngine:
    def __init__(
        self,
        model_id: str = "Qwen/Qwen2.5-1.5B-Instruct",
        cache_dir: str = "model_cache",
        device: str = "CPU",
        use_quantization: bool = True,
        quantization_bits: int = 4
    ):
        """
        Intel OpenVINO ve Optimum-Intel tabanlı LLM Motoru.
        
        Args:
            model_id (str): Hugging Face model tanımlayıcısı (örneğin: Qwen/Qwen2.5-1.5B-Instruct).
            cache_dir (str): OpenVINO IR dosyalarının kaydedileceği/yükleneceği yerel dizin.
            device (str): Çıkarım yapılacak donanım (örn: "CPU", "GPU", "NPU", "AUTO").
            use_quantization (bool): Model ihraç edilirken ağırlık sıkıştırma uygulanıp uygulanmayacağı.
            quantization_bits (int): Ağırlık sıkıştırma bit genişliği (4 veya 8).
        """
        self.model_id = model_id
        self.device = device.upper()
        
        # Önbellek dizinini belirle ve oluştur
        self.cache_dir = os.path.abspath(cache_dir)
        os.makedirs(self.cache_dir, exist_ok=True)
        
        self.model = None
        self.tokenizer = None
        
        # Model ve Tokenizer'ı hazırla
        self._initialize_model(use_quantization, quantization_bits)
        
    def _initialize_model(self, use_quantization: bool, quantization_bits: int):
        """Modeli önbellekten yükler veya indirip OpenVINO IR formatına dönüştürerek önbelleğe alır."""
        ov_model_file = os.path.join(self.cache_dir, "openvino_model.xml")
        
        logger.info(f"Seçilen çıkarım donanımı: {self.device}")
        
        if os.path.exists(ov_model_file):
            logger.info(f"OpenVINO modeli yerel önbellekten yükleniyor: {self.cache_dir}")
            self.model = OVModelForCausalLM.from_pretrained(
                self.cache_dir,
                device=self.device
            )
            self.tokenizer = AutoTokenizer.from_pretrained(self.cache_dir)
            logger.info("Model önbellekten başarıyla yüklendi.")
        else:
            logger.info(f"Model önbelleği bulunamadı. '{self.model_id}' modeli OpenVINO formatına ihraç ediliyor...")
            
            # Ağırlık sıkıştırma (Quantization) konfigürasyonu
            quantization_config = None
            if use_quantization:
                logger.info(f"{quantization_bits}-bit ağırlık sıkıştırma yapılandırılıyor...")
                quantization_config = OVWeightQuantizationConfig(bits=quantization_bits)
            
            # Modeli Hugging Face'den indir ve OpenVINO IR formatına çevir
            logger.info("Model indiriliyor ve derleniyor. İlk çalıştırma için bu işlem birkaç dakika sürebilir...")
            self.model = OVModelForCausalLM.from_pretrained(
                self.model_id,
                export=True,
                device=self.device,
                quantization_config=quantization_config
            )
            self.tokenizer = AutoTokenizer.from_pretrained(self.model_id)
            
            # Gelecekte tamamen offline (çevrimdışı) çalışabilmek için diske kaydet
            logger.info(f"Derlenen OpenVINO modeli ve tokenizer önbelleğe kaydediliyor: {self.cache_dir}")
            self.model.save_pretrained(self.cache_dir)
            self.tokenizer.save_pretrained(self.cache_dir)
            logger.info("Model başarıyla kaydedildi ve yükleme tamamlandı.")
            
        # Pad token ayarını doğrula
        if self.tokenizer.pad_token is None:
            self.tokenizer.pad_token = self.tokenizer.eos_token
            self.model.config.pad_token_id = self.model.config.eos_token_id

    def generate_response(
        self,
        prompt: Union[str, List[Dict[str, str]]],
        system_prompt: str = "Sen yardımsever bir kişisel asistansın.",
        max_new_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
    ) -> str:
        """
        Girilen prompt veya mesaj geçmişine göre tek seferde tam cevap döner.
        
        Args:
            prompt (Union[str, List[Dict[str, str]]]): Düz metin veya mesaj listesi (sohbet geçmişi).
            system_prompt (str): prompt parametresi düz metin olduğunda kullanılacak varsayılan sistem talimatı.
            max_new_tokens (int): Üretilecek maksimum yeni token sayısı.
            temperature (float): Çeşitlilik/Rassallık katsayısı.
            top_p (float): Nucleus örnekleme filtresi.
            
        Returns:
            str: Üretilen asistan cevabı.
        """
        # Mesajları hazırla
        messages = self._prepare_messages(prompt, system_prompt)
        
        # Tokenizer ile chat şablonuna göre formatla
        formatted_prompt = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )
        inputs = self.tokenizer(formatted_prompt, return_tensors="pt")
        
        # Çıkarım parametrelerini belirle
        do_sample = temperature > 0.0
        
        logger.info("Cevap üretiliyor...")
        generated_ids = self.model.generate(
            **inputs,
            max_new_tokens=max_new_tokens,
            temperature=temperature if do_sample else None,
            top_p=top_p if do_sample else None,
            do_sample=do_sample
        )
        
        # Sadece asistanın ürettiği yeni token'ları decode et
        input_length = inputs["input_ids"].shape[1]
        response_ids = generated_ids[0][input_length:]
        response_text = self.tokenizer.decode(response_ids, skip_special_tokens=True)
        return response_text.strip()

    def generate_stream(
        self,
        prompt: Union[str, List[Dict[str, str]]],
        system_prompt: str = "Sen yardımsever bir kişisel asistansın.",
        max_new_tokens: int = 512,
        temperature: float = 0.7,
        top_p: float = 0.9,
    ) -> Generator[str, None, None]:
        """
        Token'ları ürettikçe stream (akış) şeklinde yield eder.
        
        Args:
            prompt (Union[str, List[Dict[str, str]]]): Düz metin veya mesaj listesi (sohbet geçmişi).
            system_prompt (str): prompt parametresi düz metin olduğunda kullanılacak varsayılan sistem talimatı.
            max_new_tokens (int): Üretilecek maksimum yeni token sayısı.
            temperature (float): Çeşitlilik/Rassallık katsayısı.
            top_p (float): Nucleus örnekleme filtresi.
            
        Yields:
            str: Yeni üretilen metin parçası (token).
        """
        messages = self._prepare_messages(prompt, system_prompt)
        
        formatted_prompt = self.tokenizer.apply_chat_template(
            messages,
            tokenize=False,
            add_generation_prompt=True
        )
        inputs = self.tokenizer(formatted_prompt, return_tensors="pt")
        
        streamer = TextIteratorStreamer(self.tokenizer, skip_prompt=True, skip_special_tokens=True)
        
        do_sample = temperature > 0.0
        generation_kwargs = dict(
            **inputs,
            streamer=streamer,
            max_new_tokens=max_new_tokens,
            temperature=temperature if do_sample else None,
            top_p=top_p if do_sample else None,
            do_sample=do_sample
        )
        
        # Generation'ı arka planda bir thread'de başlat
        thread = Thread(target=self.model.generate, kwargs=generation_kwargs)
        thread.start()
        
        for new_text in streamer:
            yield new_text
            
        thread.join()

    def _prepare_messages(
        self,
        prompt: Union[str, List[Dict[str, str]]],
        system_prompt: str
    ) -> List[Dict[str, str]]:
        """Metin girdisini veya mesaj listesini standart chat şablonu formatına hazırlar."""
        if isinstance(prompt, list):
            return prompt
        
        messages = []
        if system_prompt:
            messages.append({"role": "system", "content": system_prompt})
        messages.append({"role": "user", "content": prompt})
        return messages
