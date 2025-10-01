# -*- coding: utf-8 -*-
import os
import requests
import zipfile
import sys
import os
import shutil
import zipfile
from datetime import datetime, time, timedelta

# --- Cấu hình ---
# !!! QUAN TRỌNG: Hãy thay đổi đường dẫn này thành đường dẫn đến file Broker.exe của bạn
URL_ALL = "https://www.cophieu68.vn/download/_amibroker.php?type=all"

def download_cophieu68()->str:
    """
    Hàm chính để tải, giải nén
    """
    # print("Connecting to cophieu68.vn, please wait...")
    filename = 'stock-data.txt'

    try:
        if should_download_data(filename):
            # Tải file zip chứa dữ liệu
            response = requests.get(URL_ALL, timeout=60)
            # Kiểm tra nếu tải thành công (status code 200)
            response.raise_for_status()

            zip_name = "ami.zip"

            # Ghi nội dung tải về vào file ami.zip
            with open(zip_name, 'wb') as f:
                f.write(response.content)

            unzipped_file_name = ''

            # Kiểm tra xem file có tồn tại và dung lượng có hợp lệ không (>1KB)
            if os.path.exists(zip_name) and os.path.getsize(zip_name) > 1024:
                
                # Giải nén file zip
                with zipfile.ZipFile(zip_name, 'r') as zip_ref:
                    file_list = zip_ref.namelist()
                    if not file_list:
                        print("ERROR: Downloaded ZIP file is empty!")
                        return '' 

                    # Giải nén tất cả file ra thư mục hiện tại
                    zip_ref.extractall()

                    # Lấy tên file đầu tiên trong zip
                    unzipped_file_name = file_list[0]

                    
                # Xóa file zip trước khi thoát
                os.remove(zip_name)
                # Xóa file stock-data cũ
                os.remove(filename)
                # Đổi tên file
                os.rename(unzipped_file_name, filename)

        return filename
    
    except:
        return ''

def should_download_data(file_path) -> bool:
    """
    Kiểm tra xem có cần tải dữ liệu chứng khoán mới hay không dựa trên
    thời gian hiện tại và ngày cập nhật lần cuối của file dữ liệu.

    Args:
        file_path (str): Đường dẫn đến file dữ liệu.

    Returns:
        bool: True nếu cần tải dữ liệu, False nếu không cần.
    """
    # Lấy thông tin thời gian hiện tại
    now = datetime.now()
    current_day = now.weekday()  # Thứ 2 = 0, Thứ 6 = 4, Thứ 7 = 5, Chủ nhật = 6
    trading_start_time = time(9, 0)
    trading_end_time = time(15, 0)
    is_weekday = current_day < 5  # True nếu là từ Thứ 2 -> Thứ 6

    # --- Trường hợp 1: Đang trong giờ giao dịch ---
    # Luôn tải dữ liệu mới để cập nhật biến động trong phiên.
    if is_weekday and trading_start_time <= now.time() < trading_end_time:
        print("INFO: Đang trong giờ giao dịch, cần tải dữ liệu mới.")
        return True

    # --- Trường hợp 2: Ngoài giờ giao dịch (trước 9h, sau 15h, hoặc cuối tuần) ---
    print("INFO: Ngoài giờ giao dịch, kiểm tra dữ liệu hiện có.")

    # Nếu file không tồn tại, chắc chắn phải tải
    if not os.path.exists(file_path):
        print("INFO: File dữ liệu không tồn tại, cần tải lần đầu.")
        return True
    
    # Lấy thời gian cập nhật lần cuối của file
    file_mod_timestamp = os.path.getmtime(file_path)
    file_mod_datetime = datetime.fromtimestamp(file_mod_timestamp)
    (f"INFO: Dữ liệu được cập nhật lần cuối lúc: {file_mod_datetime.strftime('%Y-%m-%d %H:%M:%S')}")

    # Xác định thời điểm đóng cửa của phiên giao dịch gần nhất
    last_market_close = None
    if current_day == 5: # Nếu là Thứ 7
        # Phiên gần nhất là 15h Thứ 6 tuần này
        last_friday = now - timedelta(days=1)
        last_market_close = last_friday.replace(hour=15, minute=0, second=0, microsecond=0)
    elif current_day == 6: # Nếu là Chủ nhật
        # Phiên gần nhất là 15h Thứ 6 tuần này
        last_friday = now - timedelta(days=2)
        last_market_close = last_friday.replace(hour=15, minute=0, second=0, microsecond=0)
    elif now.time() < trading_start_time: # Nếu là ngày thường, trước 9h sáng
        # Phiên gần nhất là 15h ngày hôm trước
        # Nếu hôm nay là T2, phiên trước là 15h T6
        days_to_subtract = 3 if current_day == 0 else 1
        previous_day = now - timedelta(days=days_to_subtract)
        last_market_close = previous_day.replace(hour=15, minute=0, second=0, microsecond=0)
    else: # Nếu là ngày thường, sau 15h
        # Phiên gần nhất là 15h hôm nay
        last_market_close = now.replace(hour=15, minute=0, second=0, microsecond=0)
    
    print(f"INFO: Thời điểm đóng cửa gần nhất là:   {last_market_close.strftime('%Y-%m-%d %H:%M:%S')}")

    # So sánh thời gian của file với thời điểm đóng cửa gần nhất
    if file_mod_datetime < last_market_close:
        print("INFO: Dữ liệu đã cũ so với phiên giao dịch gần nhất. Cần tải lại.")
        return True
    else:
        print("INFO: Dữ liệu đã được cập nhật sau phiên gần nhất. Không cần tải lại.")
        return False
# --- Điểm bắt đầu của script ---
if __name__ == "__main__":
    path = download_cophieu68()  
    print(path)