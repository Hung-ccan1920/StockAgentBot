"""
Ngrok Manager
-------------
Tự động khởi động và giám sát ngrok tunnel cho ứng dụng cục bộ.

- Nếu ngrok bị lỗi "Bad Gateway" (502) hoặc mất kết nối → tự động khởi động lại.
- Tương thích Windows và Linux.
- Dùng tốt cho FastAPI, Flask hoặc Telegram bot chạy cục bộ.

Hàm chính:
    start_ngrok_auto_restart(port: int = 8000)
"""

import subprocess
import requests
import time
import os
import threading

# ⚙️ Cờ toàn cục kiểm soát thread
_stop_monitor = False

def _kill_ngrok():
    """Dừng mọi tiến trình ngrok đang chạy."""
    if os.name == "nt":  # Windows
        os.system("taskkill /f /im ngrok.exe >nul 2>&1")
    else:  # Linux / Mac
        os.system("pkill ngrok > /dev/null 2>&1")


def _start_ngrok(port: int):
    """Khởi chạy ngrok và lấy public URL (có cơ chế retry)."""
    _kill_ngrok()

    process = subprocess.Popen(
        ["ngrok", "http", str(port)],
        stdout=subprocess.DEVNULL,
        stderr=subprocess.DEVNULL
    )

    # Thử truy cập API 5 lần (chờ ngrok khởi động)
    for i in range(5):
        time.sleep(2)
        try:
            resp = requests.get("http://127.0.0.1:4040/api/tunnels")
            tunnels = resp.json().get("tunnels", [])
            if tunnels:
                public_url = tunnels[0]["public_url"]
                print(f"[OK] Ngrok started at: {public_url}")
                return process, public_url
        except requests.exceptions.ConnectionError:
            print(f"[INFO] Đang chờ ngrok khởi động... ({i+1}/5)")
        except Exception as e:
            print(f"[ERR] Lỗi đọc API ngrok: {e}")

    print("[ERR] Không lấy được URL ngrok sau 5 lần thử.")
    process.terminate()
    return None, None

def _check_ngrok_health(url: str, restart_callback):
    """Kiểm tra trạng thái ngrok định kỳ và tự khởi động lại nếu cần."""
    global _stop_monitor
    while not _stop_monitor:
        try:
            res = requests.get(url, timeout=10)
            if res.status_code == 502:
                print("[WARN] Ngrok 502 Bad Gateway → Restarting...")
                restart_callback()
            elif res.status_code >= 500:
                print(f"[WARN] Ngrok lỗi {res.status_code} → Restarting...")
                restart_callback()
        except requests.exceptions.RequestException:
            print("[WARN] Không truy cập được ngrok → Restarting...")
            restart_callback()

        # kiểm tra mỗi 30 giây
        for _ in range(30):
            if _stop_monitor:
                break
            time.sleep(1)


def start_ngrok_auto_restart(port: int = 8000):
    """
    Khởi chạy ngrok và tự động giám sát, khởi động lại nếu lỗi.
    Trả về URL public.

    Example:
        url = start_ngrok_auto_restart(port=8000)
    """
    global _stop_monitor
    _stop_monitor = False

    ngrok_proc, ngrok_url = _start_ngrok(port)

    def restart_ngrok():
        nonlocal ngrok_proc, ngrok_url
        if ngrok_proc:
            ngrok_proc.terminate()
        ngrok_proc, ngrok_url = _start_ngrok(port)

    if ngrok_url:
        # Chạy kiểm tra song song trong thread
        monitor_thread = threading.Thread(
            target=_check_ngrok_health,
            args=(ngrok_url, restart_ngrok),
            daemon=True
        )
        monitor_thread.start()
        return ngrok_url
    else:
        raise RuntimeError("Không thể khởi động ngrok.")

def stop_ngrok_monitor():
    """Dừng thread giám sát ngrok."""
    global _stop_monitor
    _stop_monitor = True
    _kill_ngrok()
    print("⏹ Ngrok monitor stopped.")