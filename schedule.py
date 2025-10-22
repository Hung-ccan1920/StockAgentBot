from datetime import datetime
import asyncio
import json
import os

from stock_tool import SEPA_JSON_PATH, scrape_article_24hmoney, get_latest_data, compute_indicators, filter_sepa_technical
from AI_client import summarize_with_ai, analyze_stocks
from user_manager import UserManager

user_manager = UserManager()  

REPORT_ACTIVE = True  # Trạng thái scheduler (bật/tắt) gởi report định kỳ
DAILY_ACTIVE = True  # Trạng thái scheduler (bật/tắt) chuẩn bị dữ liệu SEPA sẵn

#=============== Gởi định kỳ tóm tắt các bài báo trên trang 24hmoney =============
# callback function (sẽ được gán từ telegram.py)
send_telegram_callback = None  
get_subscribers_callback = None

async def send_periodic_report(chatids: list, is_add_articles: bool = True):
    """Thực hiện báo cáo tin tức định kỳ."""
    try:
    # Chờ callback được gán từ telegram.py
        while not send_telegram_callback:
            print("⏳ Waiting for Telegram callbacks...")
            await asyncio.sleep(5)
        
        print(f"📰 [Scheduler] Bắt đầu cào tin tức và tóm tắt...")

        articles_content = await scrape_article_24hmoney(is_add_articles)
        now = datetime.now().strftime("%H:%M - %d/%m/%Y")
        if not articles_content:
            # send_telegram_message(TELEGRAM_REPORT_CHAT_ID, "✅ Không có tin mới để phân tích hôm nay.")
            msg = f"✅ Không có tin mới để phân tích ({now})."

        summary = await summarize_with_ai(articles_content)

        if summary:
            msg = f"📰 *BÁO CÁO TIN TỨC CHỨNG KHOÁN ({now})*\n\n{summary}"
        else:
            msg = f"📰 *BÁO CÁO TIN TỨC CHỨNG KHOÁN ({now})*\n\nKhông có tin tức mới!."
  
        # for chat_id in user_manager.get_report_subscribers():
        #     send_telegram_message(chat_id, msg)
        for chat_id in chatids:
            send_telegram_callback(chat_id, msg)
            print(f'Đã gởi báo cáo cho {user_manager.get_user_info(chat_id)['name']}')

    except Exception as e:
        print(f"!!! [send_periodic_report ERROR] {e}")
        # chỉ gởi cho admin
        send_telegram_callback(1139277225, f"⚠️ Lỗi trong quá trình gửi báo cáo: {e}")

async def report_scheduler_loop():
    """Vòng lặp định kỳ gửi báo cáo — dùng asyncio thuần, không cần thư viện schedule."""
    try: 
        print("⚙️ Async report scheduler loop started.")

        weekday_hours = [7, 9, 11, 13, 15, 17, 19]   # Thứ 2 - Thứ 6
        weekend_hours = [7, 17]                  # Thứ 7 - Chủ nhật

        while True:
            if not REPORT_ACTIVE:
                await asyncio.sleep(30)
                continue

            now = datetime.now()
            hour, minute = now.hour, now.minute
            weekday = now.weekday()  # 0 = Thứ 2 ... 6 = Chủ nhật

            # ✅ Nếu là ngày trong tuần (0–4)
            if weekday < 5 and hour in weekday_hours and minute == 0:
            # if minute == 38: # for test
                print(f"🕒 Gửi báo cáo ngày thường {hour:02d}:00")
                await send_periodic_report(get_subscribers_callback(), True)
                await asyncio.sleep(60)  # Tránh chạy lại trong cùng phút

            # ✅ Nếu là cuối tuần (5–6)
            elif weekday >= 5 and hour in weekend_hours and minute == 0:
                print(f"🕒 Gửi báo cáo cuối tuần {hour:02d}:00")
                await send_periodic_report(get_subscribers_callback(), True)
                await asyncio.sleep(60)

            await asyncio.sleep(30)  # Kiểm tra lại mỗi 30 giây
    except Exception as e:
        print(f"⚠️ Lỗi hàm report_scheduler_loop: {e}")    
# ================================================================================

#======== Gởi định kỳ tó16h hằng ngày sẽ chuẩn bị dữ liệu SEPA sẵn, lưu vào json, sẽ được lấy ra khi người dùng yêu cầu nhằm tiết kiệm tài nguyên =============
async def run_daily_tasks():
    print(f"📰 [Scheduler] Bắt đầu thực hiện task hằng ngày...")
    try:
        df = get_latest_data()
        df = compute_indicators(df)

        df = filter_sepa_technical(df)

        tickers_str = ", ".join(df["Ticker"].dropna().unique().tolist())

        result = await analyze_stocks(tickers_str)

        # Tạo dictionary dữ liệu cần lưu
        data_to_save = {
            "sepa_ticker": tickers_str,
            "sepa_analyze_result": result
        }

        # Ghi vào file JSON (ghi đè nếu tồn tại)
        with open(SEPA_JSON_PATH, "w", encoding="utf-8") as f:
            json.dump(data_to_save, f, ensure_ascii=False, indent=4)

        print(f"✅ Đã lưu dữ liệu SEPA vào {SEPA_JSON_PATH}")

    except Exception as e:
        print(f"!!! [run_daily_tasks ERROR] {e}")
        # chỉ gởi cho admin
        send_telegram_callback(1139277225, f"⚠️ Lỗi trong quá trình gửi báo cáo: {e}")

async def daily_scheduler_loop():
    """Vòng lặp định kỳ 16h hằng ngày."""
    print("⚙️ Async daily scheduler loop started.")

    daily_task_times = ['16:00', '23:29']
    daily_clear_data_times = ['08:55']

    try:    
        while True:
            if not DAILY_ACTIVE:
                await asyncio.sleep(30)
                continue

            now = datetime.now()
            current_time = now.strftime("%H:%M")
            weekday = now.weekday()  # 0 = Thứ 2 ... 6 = Chủ nhật

            # ✅ Nếu là ngày trong tuần (0–4). tạo dữ liệu sepa sẵn
            if weekday < 5 and current_time in daily_task_times:
                print(f"🕒 Thực hiện task hằng ngày {current_time}")
                await run_daily_tasks()
                await asyncio.sleep(60)  # Tránh chạy lại trong cùng phút

            if weekday < 5 and current_time in daily_clear_data_times:   # Nếu là ngày trong tuần (0–4) mới cần xóa dữ liệu
                if os.path.exists(SEPA_JSON_PATH):
                    # Đọc nội dung file hiện tại
                    with open(SEPA_JSON_PATH, "r", encoding="utf-8") as f:
                        data = json.load(f)

                    # Xóa 2 khóa nếu tồn tại
                    data.pop("sepa_ticker", None)
                    data.pop("sepa_analyze_result", None)

                    # Ghi đè lại file sau khi xóa
                    with open(SEPA_JSON_PATH, "w", encoding="utf-8") as f:
                        json.dump(data, f, ensure_ascii=False, indent=4)

            await asyncio.sleep(30)  # Kiểm tra lại mỗi 30 giây
    except Exception as e:
        print(f"!!! [daily_scheduler_loop ERROR] {e}")

# ================================================================================
if __name__ == "__main__":
    # asyncio.run(daily_scheduler_loop())
    asyncio.run(send_periodic_report([1139277225], False))