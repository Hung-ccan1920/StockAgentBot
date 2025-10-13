"""
stock_pipeline.py
--------------------------------
Xử lý dữ liệu chứng khoán từ file data.txt (cophieu68.vn).
Dữ liệu gốc chỉ có: Ticker, Date, Open, High, Low, Close, Volume.
Tính thêm các chỉ báo kỹ thuật để lọc cơ bản.
"""

import asyncio
import pandas as pd
from playwright.async_api import async_playwright
import requests
import os
import requests
import zipfile
from datetime import datetime, time, timedelta
import tempfile

_cached_df = None
_cache_timestamp = 0.0

URL_ALL = "https://www.cophieu68.vn/download/_amibroker.php?type=all"

def download_cophieu68() -> str:
    """
    Hàm tải và giải nén dữ liệu từ cophieu68.vn
    Trả về đường dẫn file TXT đã giải nén, hoặc '' nếu lỗi
    """
    try:
        # Dùng file tạm trong /tmp/ để an toàn trên server Render
        tmp_dir = tempfile.gettempdir()
        zip_path = os.path.join(tmp_dir, "stock_data.zip")
        txt_path = os.path.join(tmp_dir, "stock-data.txt")

        # 🔹 Nếu không cần tải lại → dùng file cũ
        if not should_download_data(txt_path):
            return txt_path
        
        # Nếu có file cũ thì xóa
        if os.path.exists(txt_path):
            os.remove(txt_path)

        # Tải file zip
        resp = requests.get(URL_ALL, timeout=60)
        resp.raise_for_status()

        # Lưu file zip
        with open(zip_path, "wb") as f:
            f.write(resp.content)

        # Giải nén
        with zipfile.ZipFile(zip_path, "r") as z:
            file_list = z.namelist()
            if not file_list:
                print("❌ ERROR: ZIP rỗng")
                return ""

            # Lấy file đầu tiên trong zip
            unzipped_file = file_list[0]
            z.extract(unzipped_file, path=tmp_dir)

            # Đổi tên file thành stock-data.txt
            extracted_path = os.path.join(tmp_dir, unzipped_file)
            os.rename(extracted_path, txt_path)

        # Xoá file zip
        os.remove(zip_path)

        return txt_path

    except Exception as e:
        print("❌ Lỗi tải dữ liệu:", e)
        return ""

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
    
def load_data_txt(file_path: str ) -> pd.DataFrame:
    """
    Đọc file data.txt từ cophieu68.vn (bỏ dòng header sai, tự đặt tên cột).
    """
    df = pd.read_csv(
        file_path,
        skiprows=1,   # bỏ dòng đầu tiên bị lỗi
        usecols=range(7),
        names=["Ticker", "Date", "Open", "High", "Low", "Close", "Volume"]
    )
    # Giữ lại Date hợp lệ 8 số khác "00000000"
    df = df[df["Date"].astype(str).str.match(r"^\d{8}$")]
    df = df[df["Date"] != "00000000"]

    # Ép về datetime
    df["Date"] = pd.to_datetime(df["Date"], format="%Y%m%d")

    # Sắp xếp theo Ticker, Date
    df = df.sort_values(by=["Ticker", "Date"])

    return df

def get_latest_data() -> pd.DataFrame:
    """
    Hàm quản lý trung tâm: Tải dữ liệu nếu cần, và đọc file từ đĩa
    chỉ khi file đã được cập nhật hoặc chưa có trong cache.
    """
    global _cached_df, _cache_timestamp

    _file_path= download_cophieu68()
    
    # 2. Kiểm tra cache
    current_file_timestamp = os.path.getmtime(_file_path)
    
    # Cache miss: Nếu chưa cache bao giờ HOẶC file trên đĩa mới hơn cache
    if _cached_df is None or current_file_timestamp > _cache_timestamp:
        print("CACHE MISS: Dữ liệu đã được cập nhật hoặc chưa có trong bộ nhớ. Đang nạp lại từ file...")
        _cached_df = load_data_txt(_file_path)
        _cache_timestamp = current_file_timestamp
    else:
        print("CACHE HIT: Dữ liệu còn mới. Sử dụng dữ liệu từ bộ nhớ.")

    # 3. Trả về DataFrame từ cache
    return _cached_df

def compute_indicators(df: pd.DataFrame) -> pd.DataFrame:
    """
    Tính toán và thêm tất cả các chỉ báo kỹ thuật cần thiết vào DataFrame.
    """
    print("Bắt đầu tính toán các chỉ báo kỹ thuật...")
    
    # Tạo một bản sao để tránh thay đổi DataFrame gốc
    df_out = df.copy()

    # --- Các chỉ báo cơ bản (MA, 52w High/Low, AvgVolume) ---
    df_out['MA50'] = df_out.groupby('Ticker')['Close'].transform(lambda x: x.rolling(50).mean())
    df_out['MA150'] = df_out.groupby('Ticker')['Close'].transform(lambda x: x.rolling(150).mean())
    df_out['High52w'] = df_out.groupby('Ticker')['Close'].transform(lambda x: x.rolling(252).max())
    df_out['Low52w'] = df_out.groupby('Ticker')['Close'].transform(lambda x: x.rolling(252).min())
    df_out['AvgVolume50'] = df_out.groupby('Ticker')['Volume'].transform(lambda x: x.rolling(50).mean())

    # --- Các chỉ báo mới từ bộ lọc AFL ---
    # EMA cho giá Đóng cửa (Close)
    df_out['ema50'] = df_out.groupby('Ticker')['Close'].transform(lambda x: x.ewm(span=50, adjust=False).mean())
    df_out['ema150'] = df_out.groupby('Ticker')['Close'].transform(lambda x: x.ewm(span=150, adjust=False).mean())
    df_out['ema200'] = df_out.groupby('Ticker')['Close'].transform(lambda x: x.ewm(span=200, adjust=False).mean())

    # Dữ liệu quá khứ (Ref) của EMA200
    df_out['ema200_ref1'] = df_out.groupby('Ticker')['ema200'].transform(lambda x: x.shift(1))
    df_out['ema200_ref2'] = df_out.groupby('Ticker')['ema200'].transform(lambda x: x.shift(2))
    df_out['ema200_ref3'] = df_out.groupby('Ticker')['ema200'].transform(lambda x: x.shift(3))
    df_out['ema200_ref4'] = df_out.groupby('Ticker')['ema200'].transform(lambda x: x.shift(4))
    df_out['ema200_ref29'] = df_out.groupby('Ticker')['ema200'].transform(lambda x: x.shift(29))
    df_out['ema200_ref30'] = df_out.groupby('Ticker')['ema200'].transform(lambda x: x.shift(30))

    # Giá Cao nhất (HHV) và Thấp nhất (LLV)
    df_out['llv260'] = df_out.groupby('Ticker')['Low'].transform(lambda x: x.rolling(window=260).min())
    df_out['hhv260'] = df_out.groupby('Ticker')['High'].transform(lambda x: x.rolling(window=260).max())
    df_out['hhv100'] = df_out.groupby('Ticker')['High'].transform(lambda x: x.rolling(window=100).max())
    df_out['hhv5'] = df_out.groupby('Ticker')['High'].transform(lambda x: x.rolling(window=5).max())
    df_out['llv5'] = df_out.groupby('Ticker')['Low'].transform(lambda x: x.rolling(window=5).min())
    
    # EMA cho Khối lượng (Volume)
    df_out['ema_v50'] = df_out.groupby('Ticker')['Volume'].transform(lambda x: x.ewm(span=50, adjust=False).mean())
    
    print("Hoàn tất tính toán tất cả các chỉ báo.")
    
    return df_out

def filter_sepa_technical(df: pd.DataFrame) -> pd.DataFrame:
    """
    Lọc theo tiêu chí SEPA (phiên bản chỉ dùng dữ liệu kỹ thuật).
    """
    # Lấy dòng dữ liệu của ngày cuối cùng cho mỗi mã
    latest = df.sort_values("Date").groupby("Ticker").tail(1)

    # --- ĐỊNH NGHĨA TẤT CẢ CÁC ĐIỀU KIỆN TRONG MỘT DICTIONARY ---
    # Bạn có thể dễ dàng thêm, bớt, hoặc comment out (dùng #) bất kỳ dòng nào ở đây
    conditions_dict = {
        "1. Trend Confirmation (EMA)": (latest['ema150'] > latest['ema200']) & \
                                       (latest['Close'] > latest['ema150']),
                                       
        "2. EMA200 Upward Trend (4 days)": (latest['ema200'] > latest['ema200_ref1']) & \
                                           (latest['ema200_ref1'] > latest['ema200_ref2']) & \
                                           (latest['ema200_ref2'] > latest['ema200_ref3']) & \
                                           (latest['ema200_ref3'] > latest['ema200_ref4']),
                                           
        "3. EMA200 Upward Trend (1 month)": latest['ema200_ref29'] > latest['ema200_ref30'],
        
        "4. EMA50 Confirmation": (latest['ema50'] > latest['ema150']) & \
                                 (latest['ema50'] > latest['ema200']),
                                 
        "5. Price above EMA50": latest['Close'] > latest['ema50'],
        
        "6. Price > 1.3x 1-Year Low": (latest['Close'] / latest['llv260']) > 1.3,
        
        "7. Price > 0.75x 1-Year High": (latest['Close'] / latest['hhv260']) > 0.75,
        
        "8. Price < 1.3x 100-Day High": (latest['Close'] / latest['hhv100']) < 1.3,
        
        "9. Low Volume Signature": (latest['Volume'] / latest['ema_v50']) < 1.5,
        
        "10. Low Volatility (5 days)": (latest['hhv5'] / latest['llv5']) < 1.1,
        
        "11. Price < 300 (Exclude Indexes)": latest['Close'] < 300,
        
        "12. Min Avg Volume (50 days) > 150k": latest['ema_v50'] > 150000,
        
        "13. Min Price > 10": latest['Close'] > 10,
    }

    # --- TỰ ĐỘNG KẾT HỢP CÁC ĐIỀU KIỆN ---
    # Bắt đầu với một bộ lọc cho qua tất cả
    final_filter = pd.Series(True, index=latest.index)

    # Duyệt qua dictionary và kết hợp từng điều kiện
    for _, condition in conditions_dict.items():
        final_filter &= condition
                   
    return latest[final_filter]

def filter_canslim_technical(df: pd.DataFrame) -> pd.DataFrame:
    """
    Lọc theo tiêu chí CANSLIM (phiên bản chỉ dùng dữ liệu kỹ thuật).
    """
    latest = df.sort_values("Date").groupby("Ticker").tail(1)
    cond = (
        (latest["Close"] >= 0.95 * latest["High52w"]) &
        (latest["Volume"] > 1.5 * latest["AvgVolume50"])
    )
    return latest[cond]

def dynamic_filter(python_code_string: str) -> str:
    """
    Thực thi một chuỗi code Python để thực hiện việc lọc dữ liệu linh hoạt.
    """

    df = get_latest_data()

    clean_code = python_code_string.strip()
    
     # Kiểm tra và loại bỏ ```python ở đầu (nếu có)
    if clean_code.startswith("```python"):
        clean_code = clean_code[9:] # Bỏ đi 9 ký tự của '```python'
        clean_code = clean_code.lstrip() # Bỏ các khoảng trắng hoặc xuống dòng ngay sau đó

    # Kiểm tra và loại bỏ ``` ở cuối (nếu có)
    if clean_code.endswith("```"):
        clean_code = clean_code[:-3] # Bỏ đi 3 ký tự của '```'
        clean_code = clean_code.rstrip() # Bỏ các khoảng trắng hoặc xuống dòng ngay trước đó
    
    try:
        # Tạo một môi trường an toàn để thực thi code
        local_scope = {'df': df, 'pd': pd}
        
        # Thực thi code đã được làm sạch
        exec(clean_code, {}, local_scope)
        
        # Lấy kết quả
        result_df = local_scope.get('result_df')

        if result_df is None:
            return "Lỗi: Code đã chạy nhưng không tìm thấy biến 'result_df'."
        
        if not isinstance(result_df, pd.DataFrame) or result_df.empty:
            return "Không tìm thấy cổ phiếu nào thỏa mãn điều kiện."
            
        # Dùng to_string() để chuyển toàn bộ DataFrame thành một chuỗi đẹp mắt
        # và trả về cho Agent.
        print("--- [Dynamic Tool] Filter successful. Returning result DataFrame as string. ---")
        return result_df.to_string()

    except Exception as e:
        # Cải tiến cách báo lỗi để in ra code bị lỗi, giúp debug dễ hơn
        error_message = f"Lỗi khi thực thi code: {e}.\n\n"
        return error_message
    
async def search_and_read_f319(ticker: str, max_article: int = 20) -> str:
    """
    Tự động tìm kiếm và đọc các chủ đề (topic) mới nhất liên quan đến một mã cổ phiếu (ticker)
    trên forum F319.com. Rất hữu ích khi người dùng muốn tổng hợp thông tin từ F319.
    Đầu vào chỉ cần là một mã cổ phiếu, ví dụ: 'HPG'.
    """

    print(f"--- [Playwright] Starting F319 search & scrape task for ticker: {ticker} ---")

    all_content = []
    
    try:
        async with async_playwright() as p:
            # 1. Khởi động trình duyệt và mở trang
            browser = await p.chromium.launch(headless=True)
            # --- TỐI ƯU: TẠO CONTEXT MỚI ĐỂ CHẶN TÀI NGUYÊN ---
            context = await browser.new_context()
            page = await context.new_page()
            # Chặn load ảnh, css, font để tăng tốc và giảm RAM
            await page.route("**/*", lambda route: route.abort() 
                if route.request.resource_type in ["image", "stylesheet", "font", "media"] 
                else route.continue_())

            await page.goto("https://f319.com/search/?type=post", timeout=60000)

            # 2. Thực hiện các thao tác tìm kiếm
            await page.locator("#ctrl_keywords").fill(ticker)
            await page.locator("#ctrl_title_only").check()
            await page.locator("#ctrl_group_discussion").check()
            
            # 3. Nhấn Enter và chờ trang kết quả tải xong
            await page.locator("#ctrl_keywords").press("Enter")
            await page.wait_for_load_state("networkidle", timeout=60000)
            
            print(f"--- [Playwright] Search submitted. Finding result links... ---")

            # await page.pause()

            # 4. Lấy 20 đường link đầu tiên
            link_elements = await page.locator("li.searchResult h3.title a").all()
            urls = []
            for link_element in link_elements[:max_article]: # Giới hạn 20 link
                href = await link_element.get_attribute("href")
                if href:
                    urls.append(f"https://f319.com/{href}")
            
            if not urls:
                return f"Không tìm thấy chủ đề nào cho mã {ticker} trên F319."
                
            print(f"--- [Playwright] Found {len(urls)} links. Start scraping content... ---")

            # Bước 4: Dùng chính Playwright để đọc nội dung từng link
            for i, url in enumerate(urls):
                try:
                    print(f"Navigating to thread {i+1}/{len(urls)}: {url}")
                    await page.goto(url, timeout=60000)
                    await page.wait_for_selector('ol.messageList', timeout=10000)

                    # 1. Lấy một "con trỏ" đến TẤT CẢ các bình luận
                    posts_locator = page.locator("li.message")
                    
                    # 2. Đếm số lượng bình luận và duyệt qua từng cái
                    thread_text = []
                    for j in range(await posts_locator.count()):
                        # Lấy ra bình luận thứ j
                        post_element = posts_locator.nth(j)
                        
                        # Tìm phần nội dung BÊN TRONG chỉ riêng bình luận đó
                        content_locator = post_element.locator("blockquote.messageText")
                        
                        # Kiểm tra xem phần nội dung có tồn tại không
                        if await content_locator.count() > 0:
                            # Lấy nội dung text từ phần tử đầu tiên tìm thấy
                            post_text = await content_locator.first.text_content()
                                                # Lấy ngày tháng của bình luận
                        date_locator = post_element.locator("a.datePermalink")
                        date_text = "Không rõ ngày"
                        if await date_locator.count() > 0:
                            date_text = (await date_locator.first.text_content() or "").strip()
                            
                        if post_text:
                            thread_text.append(f"{date_text}: {post_text.strip()}")
            
                    if thread_text:
                         all_content.append(f"--- NỘI DUNG TỪ CHỦ ĐỀ SỐ {i+1} ---\nURL: {url}\n" + "\n---\n".join(thread_text))

                    if i == 5:
                        break    
                except Exception as e:
                    print(f"Could not scrape {url} with Playwright: {e}")
            
            # Bước 5: Đóng trình duyệt sau khi hoàn thành
            await browser.close()
            
        return "\n\n".join(all_content)

    except Exception as e:
        return f"Đã có lỗi xảy ra trong quá trình tự động hóa trình duyệt: {e}"

async def scrape_fireant_news(ticker: str, max_articles: int = 20) -> str:
    """
    Tự động truy cập Fireant.vn, tìm kiếm một mã chứng khoán (ticker), 
    sau đó cuộn xuống để đọc và tổng hợp nội dung của một số lượng bài viết ('max_articles') mới nhất.
    Rất hữu ích khi cần lấy tin tức chính thống về một cổ phiếu.
    """
    all_articles_content = []

    print(f"--- [Playwright] Starting Fireant scrape task for {ticker}, target: {max_articles} articles ---")
    
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=True)

        # --- TỐI ƯU: TẠO CONTEXT MỚI ĐỂ CHẶN TÀI NGUYÊN ---
        context = await browser.new_context()
        page = await context.new_page()
        await page.route("**/*", lambda route: route.abort() 
            if route.request.resource_type in ["image", "stylesheet", "font", "media"] 
            else route.continue_()
        )
        
        try:
            # 1. Vào trang chủ
            await page.goto("https://fireant.vn/", timeout=60000)

            # Bấm vào nút tắt popup, ở chế độ headless thì ko hiện pop up nên ko cần kiểm tra
            try:
                btn = page.get_by_text("Để sau")
                if await btn.is_visible():
                    await btn.click()
            except:
                pass

            # 2. Nhập mã chứng khoán vào ô tìm kiếm
            await page.get_by_role("combobox").fill(ticker)

            # 3. Chờ div kết quả hiện ra và click vào
            await page.get_by_role("option", name=ticker).first.click()
            
            # Chờ trang của mã cổ phiếu tải xong
            await page.wait_for_load_state("networkidle", timeout=60000)
            print(f"--- [Playwright] Navigated to {ticker} page. ---")

            # Cuộn xuống để thấy các bài viết
            for _ in range(3):
                await page.keyboard.press("PageDown")

            # print(f"--- [Playwright] Scrolling to collect {num_articles} article links... ---")
            article_links = set()
            
            for scroll_attempt in range(max_articles):
                # Lấy tất cả các link bài viết đang hiển thị trên màn hình
                visible_links_locator = page.locator("div[data-index] a[href*='/bai-viet/']:not([href*='/binh-luan']):not([href*='/tags']):not([href*='/thich'])")
                visible_links = await visible_links_locator.all()

                for link in visible_links:
                    href = await link.get_attribute("href")
                    if href:
                        article_links.add(f"https://fireant.vn{href}")

                print(f"Scroll attempt {scroll_attempt + 1}, found {len(article_links)} unique links so far...")
                
                # Nếu đã đủ số lượng, thoát khỏi vòng lặp
                if len(article_links) >= max_articles:
                    break
                
                # Mô phỏng nhấn phím Page Down để cuộn trang
                await page.keyboard.press("PageDown")

                await page.wait_for_timeout(1500) # Chờ nội dung mới tải

            urls_to_scrape = list(article_links)[:max_articles]
            print(f"--- [Playwright] Collected {len(urls_to_scrape)} unique links. Start scraping content... ---")
            # print('\n'.join(urls_to_scrape))

            # 5. Vào từng link và lấy nội dung bài viết
            for i, url in enumerate(urls_to_scrape):
                try:
                    await page.goto(url, timeout=60000)
                    # Chờ cho thẻ div chứa nội dung bài viết xuất hiện
                    await page.wait_for_selector("div#post_content", timeout=10000)
                    
                    # Lấy tất cả các thẻ <p> bên trong div#post_content
                    paragraphs = await page.locator("div#post_content p").all_text_contents()
                    article_body = "\n".join(paragraphs)
                    
                    # Lấy tiêu đề
                    title = await page.locator("div.font-semibold.leading-10").first.text_content()
                    
                    all_articles_content.append(f"--- BÀI VIẾT SỐ {i+1} ---\nTIÊU ĐỀ: {title.strip()}\nURL: {url}\n\n{article_body.strip()}")
                except Exception as e:
                    print(f"Could not scrape content from {url}: {e}")
            
        except Exception as e:
            return f"Đã có lỗi xảy ra trong quá trình tự động hóa: {e}"
        finally:
            # Luôn đóng trình duyệt sau khi hoàn thành
            await browser.close()
            
    return "\n\n".join(all_articles_content)

# def filter_stock_data(tickers: list[str]):
#     """
#     Lọc file ASCII định dạng Amibroker, chỉ giữ lại các dòng có ticker trong danh sách tickers.
#     """
#     _file_path= download_cophieu68()
#     output_file = os.path.join(tempfile.gettempdir(),"filtered_stocks.txt")
    
#      # Kiểm tra file dữ liệu gốc
#     if not _file_path or not os.path.exists(_file_path):
#         print("❌ ERROR: File dữ liệu gốc không tồn tại. Vui lòng tải dữ liệu trước.")
#         return None
    
#     tickers = [t.strip().upper() for t in tickers]
#     output_lines = []

#     with open(_file_path, "r", encoding="utf-8") as f:
#         lines = f.readlines()

#     # Nếu header bị dính dòng đầu → tách ra
#     first_line = lines[0]
#     if ">" in first_line and "," in first_line.split(">")[-1]:
#         # Ví dụ: "<Ticker>,...,<Volume>000001.SS,19901219,..."
#         parts = first_line.split(">")
#         header = ">".join(parts[:-1]) + ">\n"
#         first_data = parts[-1].strip()
#         lines = [header, first_data + "\n"] + lines[1:]
#     else:
#         header = first_line

#     output_lines.append(header)

#     # Lọc các dòng còn lại
#     for line in lines[1:]:
#         if not line.strip():
#             continue
#         ticker = line.split(",")[0].strip().upper()
#         if ticker in tickers:
#             output_lines.append(line)

#     # Ghi ra file mới
#     with open( output_file, "w", encoding="utf-8") as f:
#         f.writelines(output_lines)

#     print(f"✅ Đã tạo file lọc: {output_file} ({len(output_lines)-1} dòng dữ liệu)")
#     return output_file


if __name__ == "__main__":
    # df = load_data_txt()
    # df = compute_indicators(df)
    # print("Dữ liệu sau khi tính chỉ báo:", df.head())

    # sepa = filter_sepa_technical(df)
    # print("Kết quả lọc SEPA (technical-only):", sepa.head())

    result = asyncio.run(scrape_fireant_news("HPG"))
    print(result)

    # tickers = ["HPG", "VCB", "VNM", "MSN", "FPT"]
    # filter_stock_data(tickers)

    # canslim = filter_canslim_technical(df)
    # print("Kết quả lọc CANSLIM (technical-only):", canslim.head())
