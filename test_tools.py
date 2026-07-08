import os
from tools import get_system_status, write_file, read_file, delete_file

def main():
    print("--- LocalAI-Agent Sistem Araçları ve Güvenlik Katmanı Testi Başlatılıyor ---")
    
    # Test 1: Sistem durumunu sorgulama
    print("\n[Test 1] Sistem Durumu Sorgulanıyor...")
    status = get_system_status()
    print(status)
    
    # Test dosyası yolu
    test_file_path = "localai_agent_test_document.txt"
    test_content = "Merhaba Dünya! Bu dosya LocalAI-Agent Faz 3 güvenlik katmanı test dökümanıdır."
    
    # Test 2: Güvenlik korumalı dosya yazma (RED DETAYI TESTİ)
    print("\n[Test 2] Korunmuş Dosya Yazma - Onay İptal Testi (Lütfen istemde 'N' tuşuna basın)")
    result_rejected = write_file(test_file_path, test_content)
    print(f"Sonuç: {result_rejected}")
    print(f"Dosya oluşturuldu mu? (Beklenen: False): {os.path.exists(test_file_path)}")
    
    # Test 3: Güvenlik korumalı dosya yazma (ONAY DETAYI TESTİ)
    print("\n[Test 3] Korunmuş Dosya Yazma - Onay Testi (Lütfen istemde 'Y' tuşuna basın)")
    result_approved = write_file(test_file_path, test_content)
    print(f"Sonuç: {result_approved}")
    print(f"Dosya oluşturuldu mu? (Beklenen: True): {os.path.exists(test_file_path)}")
    
    # Test 4: Dosya Okuma
    if os.path.exists(test_file_path):
        print("\n[Test 4] Dosya Okuma Testi")
        read_content = read_file(test_file_path)
        print(f"Okunan Dosya İçeriği:\n{read_content}")
    
    # Test 5: Güvenlik korumalı dosya silme (RED DETAYI TESTİ)
    if os.path.exists(test_file_path):
        print("\n[Test 5] Korunmuş Dosya Silme - Onay İptal Testi (Lütfen istemde 'N' tuşuna basın)")
        result_del_rejected = delete_file(test_file_path)
        print(f"Sonuç: {result_del_rejected}")
        print(f"Dosya silindi mi? (Beklenen: False): {not os.path.exists(test_file_path)}")
        
    # Test 6: Güvenlik korumalı dosya silme (ONAY DETAYI TESTİ)
    if os.path.exists(test_file_path):
        print("\n[Test 6] Korunmuş Dosya Silme - Onay Testi (Lütfen istemde 'Y' tuşuna basın)")
        result_del_approved = delete_file(test_file_path)
        print(f"Sonuç: {result_del_approved}")
        print(f"Dosya silindi mi? (Beklenen: True): {not os.path.exists(test_file_path)}")
        
    print("\n--- Test Tamamlandı ---")

if __name__ == "__main__":
    main()
