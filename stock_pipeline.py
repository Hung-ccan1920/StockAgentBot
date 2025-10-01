"""
stock_pipeline.py
--------------------------------
Xử lý dữ liệu chứng khoán từ file data.txt (cophieu68.vn).
Dữ liệu gốc chỉ có: Ticker, Date, Open, High, Low, Close, Volume.
Tính thêm các chỉ báo kỹ thuật để lọc cơ bản.
"""

import pandas as pd

def load_data_txt(file_path: str = 'stock-data.txt') -> pd.DataFrame:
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


if __name__ == "__main__":
    df = load_data_txt()
    df = compute_indicators(df)
    print("Dữ liệu sau khi tính chỉ báo:", df.head())

    sepa = filter_sepa_technical(df)
    print("Kết quả lọc SEPA (technical-only):", sepa.head())

    # canslim = filter_canslim_technical(df)
    # print("Kết quả lọc CANSLIM (technical-only):", canslim.head())
