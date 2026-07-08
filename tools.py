import os
import psutil
import logging

# Loglama ayarları
logging.basicConfig(level=logging.INFO, format="%(asctime)s - %(levelname)s - %(message)s")
logger = logging.getLogger("SystemTools")

def read_file(path: str) -> str:
    """
    Reads the content of a text file at the specified path.
    
    Args:
        path (str): The absolute or relative path to the text file.
        
    Returns:
        str: The content of the file if successful, or an error message starting with 'Error:'.
    """
    try:
        resolved_path = os.path.abspath(path)
        if not os.path.exists(resolved_path):
            return f"Error: File not found at '{path}'"
        
        with open(resolved_path, "r", encoding="utf-8") as f:
            content = f.read()
        logger.info(f"Successfully read file: {resolved_path}")
        return content
    except Exception as e:
        logger.error(f"Failed to read file {path}: {e}")
        return f"Error: Failed to read file. Details: {e}"

def write_file(path: str, content: str) -> str:
    """
    Writes content to a text file at the specified path.
    This is a protected operation and will prompt the user for manual confirmation before execution.
    
    Args:
        path (str): The absolute or relative path to the destination file.
        content (str): The text content to write to the file.
        
    Returns:
        str: A success message if written, or an error/rejection message.
    """
    try:
        resolved_path = os.path.abspath(path)
        
        # Konsolda güvenlik uyarısı ve içerik önizlemesini göster
        print("\n" + "=" * 50)
        print("🛡️  LOCALAI-AGENT GÜVENLİK UYARISI: DOSYA YAZMA TALEBİ")
        print(f"Hedef Dosya: {resolved_path}")
        print("-" * 50)
        print("Yazılacak İçerik Önizleme:")
        preview = content[:300] + ("..." if len(content) > 300 else "")
        print(preview)
        print("=" * 50)
        
        # Kullanıcıdan terminal üzerinden onay al
        user_input = input("Bu dosya yazma işlemini onaylıyor musunuz? (Y/N): ").strip().lower()
        if user_input in ("y", "yes"):
            # Klasör yapısı yoksa otomatik oluştur
            os.makedirs(os.path.dirname(resolved_path), exist_ok=True)
            with open(resolved_path, "w", encoding="utf-8") as f:
                f.write(content)
            logger.info(f"Successfully wrote file: {resolved_path}")
            return f"Success: File successfully written to '{path}'."
        else:
            logger.warning(f"File writing to '{resolved_path}' was rejected by the user.")
            return "Error: Write operation cancelled. User rejected the confirmation request."
    except Exception as e:
        logger.error(f"Failed to write file {path}: {e}")
        return f"Error: Failed to write file. Details: {e}"

def delete_file(path: str) -> str:
    """
    Deletes a file at the specified path.
    This is a protected operation and will prompt the user for manual confirmation before execution.
    
    Args:
        path (str): The absolute or relative path to the file to delete.
        
    Returns:
        str: A success message if deleted, or an error/rejection message.
    """
    try:
        resolved_path = os.path.abspath(path)
        if not os.path.exists(resolved_path):
            return f"Error: File not found at '{path}'"
            
        # Konsolda güvenlik uyarısı göster
        print("\n" + "=" * 50)
        print("🛡️  LOCALAI-AGENT GÜVENLİK UYARISI: DOSYA SİLME TALEBİ")
        print(f"Silinecek Dosya: {resolved_path}")
        print("=" * 50)
        
        # Kullanıcıdan terminal üzerinden onay al
        user_input = input("Bu dosya silme işlemini onaylıyor musunuz? (Y/N): ").strip().lower()
        if user_input in ("y", "yes"):
            os.remove(resolved_path)
            logger.info(f"Successfully deleted file: {resolved_path}")
            return f"Success: File successfully deleted from '{path}'."
        else:
            logger.warning(f"File deletion of '{resolved_path}' was rejected by the user.")
            return "Error: Delete operation cancelled. User rejected the confirmation request."
    except Exception as e:
        logger.error(f"Failed to delete file {path}: {e}")
        return f"Error: Failed to delete file. Details: {e}"

def get_system_status() -> str:
    """
    Retrieves the current CPU and RAM usage of the system.
    
    Returns:
        str: A summary string of current CPU usage, RAM usage, and available memory.
    """
    try:
        # 0.5 saniyelik aralıkla CPU kullanımını ölç
        cpu_usage = psutil.cpu_percent(interval=0.5)
        memory_info = psutil.virtual_memory()
        
        ram_usage = memory_info.percent
        available_gb = memory_info.available / (1024 ** 3)
        total_gb = memory_info.total / (1024 ** 3)
        
        status = (
            f"Sistem Durumu:\n"
            f"- CPU Kullanımı: %{cpu_usage:.1f}\n"
            f"- RAM Kullanımı: %{ram_usage:.1f} (Kullanılan: {total_gb - available_gb:.1f} GB, Toplam: {total_gb:.1f} GB, Boş: {available_gb:.1f} GB)"
        )
        logger.info("System status checked successfully.")
        return status
    except Exception as e:
        logger.error(f"Failed to retrieve system status: {e}")
        return f"Error: Failed to retrieve system status. Details: {e}"
