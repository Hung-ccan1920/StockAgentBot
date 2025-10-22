"""
gemini_client.py
--------------------------------
Dùng Google Gemini API để phân tích cổ phiếu đã lọc.
"""
from stock_tool import get_latest_data, compute_indicators, filter_sepa_technical, search_and_read_f319, scrape_fireant_news, scrape_article_24hmoney
from rag_model import retrieve_articles

import os
import google.generativeai as genai
import asyncio
from dotenv import load_dotenv
import json
from  stock_tool import SEPA_JSON_PATH

# from openai import OpenAI

load_dotenv()

# Lấy API key từ biến môi trường (nên lưu trong .env)
# google_api_key = os.getenv("GOOGLE_API_KEY")
google_api_key_backup = os.getenv("GOOGLE_API_KEY_BACKUP")

model_name = os.getenv("MODEL")

if not google_api_key_backup:
    raise ValueError("⚠️ Bạn chưa thiết lập GOOGLE_API_KEY trong biến môi trường!")

# Tạo Gemini AI
# genai.configure(api_key=google_api_key)
# gemini_client = genai.GenerativeModel(model_name)

# Tạo Gemini AI cho hàm tóm tắt bài báo gởi định kỳ
genai.configure(api_key=google_api_key_backup)
gemini_client_for_article = genai.GenerativeModel(model_name)

async def analyze_stocks(tickers) -> str:
    """
    Gửi danh sách cổ phiếu đã lọc sang Gemini để viết báo cáo phân tích.

    Parameters
    ----------
    df : pd.DataFrame
        DataFrame kết quả lọc.

    Returns
    -------
    str
        Văn bản phân tích từ Gemini.
    """
    if not tickers:
        return ''

    # Lấy bài báo liên quan từ RAG
    knowledge_articles = retrieve_articles(tickers)

    prompt = f"""
Bạn là một chuyên gia phân tích chứng khoán theo trường phái phân tích cơ bản. Bạn tập trung chủ yếu vào phân tích cơ bản, không cần quan tâm các chi tiết kỹ thuật.
Hãy lập báo cáo phân tích ngắn gọn cho các cổ phiếu sau: {tickers}. Nếu {tickers} không có gì thì trả về kết quả không có cổ phiếu nào đạt tiêu chí của bộ lọc.
Lưu ý bỏ qua các mã, chỉ số, hợp đồng tương lai,.. không phải là cổ phiếu
Bạn có thể tham khảo các thông tin sau để hỗ trợ phân tích:
{knowledge_articles}

Yêu cầu báo cáo:
- Phân tích cơ bản từng cổ phiếu, tham khảo thông tin từ các nguồn công khai (cafef, fireant, báo cáo tài chính,…).
  + Nếu công ty có kế hoạch/dự án đang triển khai hoặc trong tương lai → nêu cụ thể và đánh giá thêm về kỳ vọng tăng trưởng.
- Đặt các cổ phiếu trong bối cảnh nhóm ngành.
- Nhóm các cổ phiếu theo ngành.
- Đưa ra đánh giá tính khả quan, tiềm năng tăng trưởng doanh thu, lợi nhuận trong thời gian tới (có lợi / bất lợi), và thêm ký hiệu (màu khác nhau) trước mỗi cổ phiếu để dễ nhận biết nhanh : [⬆Có lợi / ⬇ Bất lợi / - Trung tính]
- Phân loại các cổ phiếu vào từng nhóm ngành
- Nếu số lượng cổ phiếu quá nhiều, chỉ nêu đánh giá với các cổ phiếu có lợi, các cổ phiếu còn lại chỉ cần phân vào nhóm bất lợi hoặc trung tính.
- Kết quả đầu ra chỉ là bài báo cáo phân tích cổ phiếu, không cần lời chào hỏi và các lưu ý không liên quan.
    """

    # response = gemini_client.generate_content(prompt)
    response = await gemini_client_for_article.generate_content_async(prompt) # Dùng API có sẵn chứ ko dùng của user
    
    return response.text

async def thread_summarize(threads_content) -> str:
    """
    Tóm tắt và phân tích nội dung được cung cấp.

    Parameters
    ----------
    threads_content : string
        Nội dung các thread.

    Returns
    -------
    str
        Bài phân tích tổng hợp tất cả nội dung của threads thành 1 bài.
    """
    if not threads_content:
        return ''
    
    prompt = f"""
    **BỐI CẢNH:**
    Bạn là một nhà phân tích tài chính cấp cao, chuyên gia trong việc tổng hợp và đối chiếu thông tin từ cả nguồn tin chính thống (báo chí, báo cáo) và nguồn tin cộng đồng (diễn đàn, mạng xã hội) để đưa ra một cái nhìn toàn cảnh về một cổ phiếu.

    **DỮ LIỆU ĐẦU VÀO:**
    Bạn sẽ nhận được một khối văn bản lớn dưới đây. Dữ liệu này có thể chứa:
    1.  **Nội dung các bài báo** từ các trang tin tức tài chính như Fireant.
    2.  **Nội dung các bình luận** từ các chủ đề thảo luận trên diễn đàn F319.
    3.  Hoặc **một sự kết hợp của cả hai**.

    **NHIỆM VỤ CỦA BẠN:**
    Dựa trên toàn bộ khối văn bản được cung cấp, hãy thực hiện một quy trình phân tích chuyên sâu:
    1.  **Phân loại nguồn tin:** Đọc lướt qua toàn bộ và xác định xem thông tin đến từ những nguồn nào (tin tức chính thống, thảo luận cộng đồng, hay cả hai).
    2.  **Phân tích tin tức chính thống (Nếu có):**
        * Tóm tắt các sự kiện, số liệu, và nhận định chính được đưa ra trong các bài báo.
        * Xác định giọng điệu chung của các bài báo là tích cực, tiêu cực hay trung lập.
    3.  **Phân tích thảo luận cộng đồng (Nếu có):**
        * Đánh giá tâm lý chung của cộng đồng về cổ phiếu là **Lạc quan (Bullish)**, **Bi quan (Bearish)**, hay **Tranh cãi (Contentious)**.
        * Tổng hợp các luận điểm chính mà phe Lạc quan và phe Bi quan đang đưa ra.
        * Ghi nhận lại bất kỳ tin đồn hoặc thông tin chưa kiểm chứng nào được nhắc đến nhiều.
    4.  **Viết báo cáo tổng hợp:** Trình bày kết quả phân tích của bạn theo định dạng chuyên nghiệp dưới đây. Nếu một nguồn tin nào đó không có trong dữ liệu đầu vào, hãy ghi rõ "Không có thông tin từ nguồn này".

    **ĐỊNH DẠNG BÁO CÁO ĐẦU RA:**

    ---

    # BÁO CÁO PHÂN TÍCH ĐA NGUỒN VỀ CỔ PHIẾU [Tên Cổ phiếu]

    ### 1. Phân tích từ Tin tức chính thống (Nguồn: Fireant, Báo chí,...)
    *(Nếu không có, ghi: "Không có thông tin từ nguồn tin tức chính thống trong dữ liệu được cung cấp.")*
    - **Tóm tắt các điểm chính:**
        - [Gạch đầu dòng cho ý chính 1 từ bài báo]
        - [Gạch đầu dòng cho ý chính 2 từ bài báo]
        - ...
    - **Nhận định chung:** [Tích cực / Tiêu cực / Trung lập]

    ### 2. Phân tích từ Thảo luận cộng đồng (Nguồn: F319,...)
    *(Nếu không có, ghi: "Không có thông tin từ nguồn thảo luận cộng đồng trong dữ liệu được cung cấp.")*
    - **Tâm lý chung:** [Lạc quan / Bi quan / Tranh cãi]
    - **Luận điểm phe Lạc quan (Bulls):**
        - [Gạch đầu dòng cho luận điểm 1]
        - ...
    - **Luận điểm phe Bi quan (Bears):**
        - [Gạch đầu dòng cho luận điểm 1]
        - ...
    - **Thông tin/Tin đồn đáng chú ý:**
        - [Gạch đầu dòng cho tin đồn 1]
        - ...

    ### 3. Kết luận và Đánh giá tổng hợp
    [Viết một đoạn văn súc tích, so sánh và đối chiếu thông tin từ các nguồn trên (nếu có). Đưa ra nhận định tổng quan về tình hình thông tin xung quanh cổ phiếu và nhấn mạnh những điểm nhà đầu tư cần chú ý hoặc tự kiểm chứng.]

    ---

    **BẮT ĐẦU PHÂN TÍCH DỮ LIỆU DƯỚI ĐÂY:**

    {threads_content}
    """

    # response = gemini_client.generate_content(prompt)
    response = await gemini_client_for_article.generate_content_async(prompt) # Dùng API có sẵn chứ ko dùng của user
    
    return response.text

async def summarize_with_ai(articles_text: str) -> str:
    """
    Tóm tắt bài báo chứng khoán bằng Gemini AI.
      Returns
    -------
    str
        Bài tóm tắt theo từng chủ đề.
    """
    if not articles_text:
        return ''
    
    prompt = f"""
        Bạn là chuyên gia phân tích chứng khoán. Hãy tóm tắt từng bài báo sau đây bằng tiếng Việt theo định dạng rõ ràng.

        Yêu cầu:
        1. Mỗi bài có dạng:
        Title: <tiêu đề bài báo>
        Content: <nội dung bài báo>

        2. Với mỗi bài, hãy xuất ra theo mẫu:
        Title: <giữ nguyên tiêu đề>
        Summary: <tóm tắt ngắn gọn, súc tích, tập trung vào trọng tâm, tối đa 2-3 câu, giữ lại các thông tin chính như mã cổ phiếu, mức tăng/giảm, nguyên nhân, nhóm ngành, dòng tiền, hoặc yếu tố vĩ mô>

        3. Sau khi tóm tắt tất cả bài báo, hãy viết một đoạn **Phân tích chung** khoảng 3-4 câu:
        - Nhận định xu hướng tổng thể của thị trường hoặc nhóm ngành.
        - Nêu tâm lý nhà đầu tư, dòng tiền, và yếu tố tác động nổi bật.
        - Không đưa ý kiến chủ quan, chỉ dựa trên nội dung bài báo.

        4. Giữ định dạng sau trong phần xuất ra (rất quan trọng):
        Title: ...
        Summary: ...
        ---
        (cho từng bài)
        Cuối cùng:
        Tổng phân tích:
        <đoạn phân tích chung>

        ---
        Các bài báo:
        {articles_text}
        """
    print("Sending articles to Gemini for summarization...")

    response = await gemini_client_for_article.generate_content_async(prompt)

    print("Received summary from Gemini.")
    
    return response.text

if __name__ == "__main__":
    # df = get_latest_data()
    # df = compute_indicators(df)
    # sepa = filter_sepa_technical(df)
    # print("Kết quả lọc SEPA (technical-only):", sepa.head())

    report = asyncio.run( analyze_stocks('KDH'))
    print(report)

    # result = asyncio.run(scrape_fireant_news("DPM"))
    # summarize = thread_summarize(result)
    # print(summarize)

    # articles = asyncio.run(scrape_article_24hmoney())
    # if articles:
    #     summarize = summarize_with_ai(articles)
    #     print(summarize)