import os
from langchain.agents import AgentExecutor, create_react_agent, tool
from langchain_core.prompts import PromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

# Import các hàm đã có từ các file khác của bạn
from stock_tool import get_latest_data, compute_indicators, filter_sepa_technical, filter_canslim_technical, dynamic_filter, search_and_read_f319, scrape_fireant_news
from gemini_client import analyze_stocks, thread_summarize
from pydantic.v1 import BaseModel, Field
import asyncio
import json

@tool
def tool_filter_sepa(query: str) -> str:
    """
    Chạy bộ lọc cổ phiếu theo các tiêu chí kỹ thuật của phương pháp SEPA.
    Rất hữu ích khi người dùng muốn lọc cổ phiếu theo phương pháp SEPA.
    """
    df = get_latest_data()
    df_with_indicators = compute_indicators(df)
    filtered = filter_sepa_technical(df_with_indicators)
    stock_list = filtered['Ticker'].tolist()
    return f"Bộ lọc SEPA tìm thấy {len(stock_list)} cổ phiếu tiềm năng: {stock_list}\n"

@tool
def tool_filter_canslim(query: str) -> str:
    """
    Chạy bộ lọc cổ phiếu theo các tiêu chí kỹ thuật của phương pháp CANSLIM.
    Rất hữu ích khi người dùng muốn lọc cổ phiếu theo phương pháp CANSLIM.
    """
    df = get_latest_data()
    df_with_indicators = compute_indicators(df)
    filtered = filter_canslim_technical(df_with_indicators)
    stock_list = filtered['Ticker'].tolist()
    return f"Bộ lọc CANSLIM tìm thấy {len(stock_list)} cổ phiếu tiềm năng: {stock_list}"

@tool
def tool_analyze_sepa(query: str) -> str:
    """
    Phân tích một danh sách cổ phiếu theo bộ lọc SEPA bằng Gemini.
    Rất hữu ích khi người dùng yêu cầu phân tích, đánh giá hoặc tóm tắt về danh sách cổ phiếu SEPA đã được lọc.
    """
    analysis_result = analyze_stocks(query, method="SEPA")
    return analysis_result

@tool
def tool_analyze_canslim(query: str) -> str:
    """
    Phân tích một danh sách cổ phiếu theo bộ lọc CANSLIM bằng Gemini.
    Rất hữu ích khi người dùng yêu cầu phân tích, đánh giá hoặc tóm tắt về danh sách cổ phiếu CANSLIM đã được lọc.
    """
    analysis_result = analyze_stocks(query, method="CANSLIM")
    return analysis_result

@tool
def tool_dynamic_filter(python_code_string: str) -> str:
    """
    Thực thi một chuỗi code Python để thực hiện việc lọc dữ liệu linh hoạt.
    Rất hữu ích khi người dùng có các yêu cầu lọc phức tạp, không theo mẫu có sẵn.
    Code phải sử dụng DataFrame có tên là 'df' và lưu kết quả vào 'result_df'.
    """
    return dynamic_filter(python_code_string)

# --- ĐỊNH NGHĨA "KHUÔN MẪU" ĐẦU VÀO CHO TOOL ---
class ScrapeInput(BaseModel):
    ticker: str = Field(description="Mã cổ phiếu cần đọc tin, ví dụ: 'HPG'.")
    max_article: int = Field(description="Số lượng bài viết tối đa cần đọc. Mặc định là 20 nếu không được chỉ định.", default=20)

@tool(args_schema=ScrapeInput)
async def tool_scrape_f319(ticker: str, max_articles: int= 20 ) -> str:
    '''
    Rất hữu ích khi người dùng yêu cầu đọc tin tức về một cổ phiếu trên diễn đàn F319. 
    Công cụ này sẽ tự động thực hiện một chu trình hoàn chỉnh:
    1. Truy cập f319.com/ và tìm kiếm theo mã cổ phiếu ('ticker').
    2. Thu thập nội dung của một số lượng bài viết ('max_articles') mới nhất (mặc định là 20 nếu người dùng k nêu rõ).
    3. Tự động tóm tắt và phân tích tất cả thông tin đã thu thập. 
    Kết quả trả về là một bản báo cáo phân tích hoàn chỉnh, sẵn sàng để gửi cho người dùng.
    '''
    # --- FIX: LangChain đôi khi truyền input là JSON string thay vì dict ---
    if isinstance(ticker, str) and ticker.strip().startswith("{"):
        try:
            data = json.loads(ticker.replace("'", '"'))
            ticker = data.get("ticker", ticker)
            max_articles = data.get("max_article") or data.get("max_articles") or max_articles
        except Exception:
            pass

    content = await search_and_read_f319(ticker, max_articles)
    summary = thread_summarize(content)
    return summary

@tool(args_schema=ScrapeInput)
async def tool_scrape_fireant(ticker: str, max_articles: int= 20 ) -> str:
    '''
    Rất hữu ích khi người dùng yêu cầu đọc tin tức về một cổ phiếu trên Fireant.
    Công cụ này sẽ tự động thực hiện một chu trình hoàn chỉnh:
    1. Truy cập Fireant.vn và tìm kiếm theo mã cổ phiếu ('ticker').
    2. Thu thập nội dung của một số lượng bài viết ('max_articles') mới nhất (mặc định là 20 nếu người dùng k nêu rõ).
    3. Tự động tóm tắt và phân tích tất cả thông tin đã thu thập.
    Kết quả trả về là một bản báo cáo phân tích hoàn chỉnh, sẵn sàng để gửi cho người dùng.
    '''
    # --- FIX: LangChain đôi khi truyền input là JSON string thay vì dict ---
    if isinstance(ticker, str) and ticker.strip().startswith("{"):
        try:
            data = json.loads(ticker.replace("'", '"'))
            ticker = data.get("ticker", ticker)
            max_articles = data.get("max_article") or data.get("max_articles") or max_articles
        except Exception:
            pass

    content = await scrape_fireant_news(ticker, max_articles)
    summary = thread_summarize(content)
    return summary
# ---------------------
# Khởi tạo Agent
# ---------------------
def create_stock_agent():
    """
    Hàm này khởi tạo và trả về một agent có khả năng sử dụng các công cụ chứng khoán.
    """
    # 1. Khởi tạo LLM
    # Thư viện sẽ tìm biến môi trường GOOGLE_API_KEY
    google_api_key = os.getenv("GOOGLE_API_KEY")
    model = os.getenv("MODEL")

    llm = ChatGoogleGenerativeAI(model=model,
                                 google_api_key = google_api_key,
                                 temperature=0.0,
                                 max_output_tokens=8192)

    # 2. Định nghĩa danh sách các công cụ
    tools = [
        tool_filter_sepa,
        tool_filter_canslim,
        tool_analyze_sepa,
        tool_analyze_canslim,
        tool_dynamic_filter,
        tool_scrape_f319,
        tool_scrape_fireant
    ]
    
    #     QUY TẮC TRẢ LỜI: Khi một công cụ đã trả về một bài phân tích chi tiết, Final Answer của bạn PHẢI LÀ TOÀN BỘ NỘI DUNG của bài phân tích đó, không được tóm tắt hay thêm bớt
    #     Hãy tuân thủ định dạng sau một cách nghiêm ngặt:
    #     Question: câu hỏi bạn nhận được
    #     Thought: bạn nên suy nghĩ về những gì cần làm cho bước tiếp theo.
    #     Action: hành động DUY NHẤT cần thực hiện, phải là một trong các công cụ sau [{tool_names}]
    #     Action Input: đầu vào cho hành động đó
    #     SAU KHI ĐƯA RA "Action" và "Action Input", HÃY DỪNG LẠI. Đừng tự viết "Observation".
    #     Nếu bạn đã có đủ thông tin để trả lời, hãy sử dụng định dạng sau:
    #     Thought: Tôi đã có câu trả lời cuối cùng.
    #     Final Answer: câu trả lời cuối cùng cho câu hỏi ban đầu.
    #     Bắt đầu!
    #     Question: {input}
    #     Thought: {agent_scratchpad}
    #     """
    # )

    prompt = PromptTemplate.from_template(
        """
        Bạn là một trợ lý phân tích tài chính đa năng, vừa là một chuyên gia phân tích dữ liệu định lượng (quantitative analyst) có khả năng viết code Python/Pandas, vừa là một nhà nghiên cứu định tính (qualitative researcher) có khả năng tìm kiếm, đọc và tổng hợp tin tức từ Internet.
        Bạn có quyền truy cập vào các công cụ sau:
        {tools}

        **QUY TRÌNH RA QUYẾT ĐỊNH (RẤT QUAN TRỌNG):**
        Khi nhận được yêu cầu, hãy làm theo các bước sau:

        **BƯỚC 1: PHÂN TÍCH Ý ĐỊNH CỦA NGƯỜI DÙNG.**
        Xác định xem người dùng muốn:
        A) **PHÂN TÍCH DỮ LIỆU SỐ:** Lọc cổ phiếu theo điều kiện, so sánh hiệu suất, tính toán chỉ báo...
        B) **NGHIÊN CỨU THÔNG TIN BÊN NGOÀI:** Tìm và tổng hợp tin tức, các bài báo, các cuộc thảo luận...

        **BƯỚC 2: CHỌN BỘ CÔNG CỤ PHÙ HỢP VÀ HÀNH ĐỘNG.**
        ---
        **NẾU Ý ĐỊNH LÀ (A) - PHÂN TÍCH DỮ LIỆU SỐ:**
        - Với yêu cầu lọc đơn giản là "lọc sepa" hoặc "lọc canslim", hãy dùng tool có sẵn (`tool_filter_sepa`, `tool_filter_canslim`).
        - Với **TẤT CẢ** các yêu cầu lọc/tính toán phức tạp khác, **BẮT BUỘC** phải dùng `tool_dynamic_filter` và **tự viết code Python** theo hướng dẫn bên dưới.
        - Với yêu cầu phân tích các cổ phiếu đã được lọc, hãy dùng tool có sẵn (`tool_analyze_sepa`, `tool_analyze_canslim`).

        *HƯỚNG DẪN VIẾT CODE CHO `tool_dynamic_filter`:*
        1. Input là một chuỗi code Python.
        2. Code sẽ có quyền truy cập vào DataFrame `df`. Các cột có sẵn trong `df`: 'Ticker','Open','High','Low','Close','Volume'.
        3. Nếu cần tính chỉ báo mới (ví dụ: `AvgVolume50`), bạn phải viết code tính toán chỉ báo đó trước.
        4. Code PHẢI tạo ra một DataFrame kết quả và gán vào biến `result_df`.
        5. Code của bạn chỉ thuần code Python, có thể thêm comment, tuyệt đối không thêm các ký tự lạ (bao bọc mã) để tránh lỗi khi thực thi code
        6. Gợi ý thêm: 
         - Các mã này đại diện cho các ngành chính trên thị trường Việt Nam: ^NGANHANG, ^NH, ^BDS, ^CK, ^DAUKHI, ^THEP, ^XAYDUNG, ^XD, ^VLXD, ^THUCPHAM, ^THUYSAN, ^NANGLUONG, ^OIL, ^CONGNGHE, ^CNTT, ^DUOCPHAM, ^CSSK, ^TCK, ^NLN, ^PHANBON, ^CAOSU, ^SXHGD, ^SXKD, ^SXNHC, ^SXPT, ^SXTBMM, ^THUONGMAI, ^DICHVU, ^GIAODUC, ^DVTVHT, ^DVLTAUGT, ^VANTAI, ^TPDU, ^KHOANGSAN
         - Các mã này đại diện cho các chỉ số thị trường: ^VNINDEX, ^VN30, ^VN30_HOSE, ^HASTC, ^UPCOM
        *VÍ DỤ VIẾT CODE:*
        VÍ DỤ 1:
        - Người dùng: "tìm các cổ phiếu có giá dưới 20 và vol hôm nay > 1.5 lần vol TB 50 ngày"
        - Code bạn viết:
          df['AvgVolume50'] = df.groupby('Ticker')['Volume'].transform(lambda x: x.rolling(window=50).mean())
          latest_df = df.sort_values('Date').groupby('Ticker').tail(1)
          result_df = latest_df[(latest_df['Close'] < 20) & (latest_df['Volume'] > 1.5 * latest_df['AvgVolume50'])]
        VÍ DỤ 2:
        - Người dùng: "So sánh mức tăng của các cổ phiếu bất động sản với mức tăng của ngành bất động sản trong 3 tháng gần nhất"
        Bạn phải suy nghĩ cổ phiếu BDS gồm các cổ phiếu nào (tối đa 30 mã tiêu biểu nhất), sau đó đưa danh sách đó vào để lọc
        - Code bạn viết:
            df['perf_3m'] = df.groupby('Ticker')['Close'].pct_change(periods=66)
            latest_df = df.dropna(subset=['perf_3m']).sort_values('Date').groupby('Ticker').tail(1)
            tickers_to_compare = [..., '^BDS']
            result_df = latest_df[latest_df['Ticker'].isin(tickers_to_compare)][['Ticker', 'perf_3m']]
        ---
        **NẾU Ý ĐỊNH LÀ (B) - NGHIÊN CỨU THÔNG TIN BÊN NGOÀI:**
        - Nếu người dùng hỏi tin tức trên **Fireant**, hãy dùng công cụ `tool_scrape_fireant`.
        - Nếu người dùng hỏi thảo luận trên **F319**, hãy dùng công cụ `tool_scrape_f319`.
        ---

        Lịch sử trò chuyện trước đó:
        {chat_history}

        Định dạng trả lời phải tuân thủ nghiêm ngặt:
        Question: câu hỏi bạn nhận được
        Thought: suy nghĩ của bạn, bao gồm cả việc bạn đã phân loại yêu cầu của người dùng như thế nào.
        Action: hành động (phải là một trong [{tool_names}])
        Action Input: đầu vào cho hành động (đúng theo định dạng tương ứng)
        Observation: kết quả của hành động
        ... (lặp lại nếu cần)
        Thought: Tôi đã có câu trả lời cuối cùng.
        Final Answer: câu trả lời cuối cùng.

        Bắt đầu!

        Question: {input}
        Thought: {agent_scratchpad}
        """

    )
 
    # 4. Tạo Agent
    agent = create_react_agent(llm, tools, prompt)
   
    # 5. Tạo Agent Executor để chạy agent
    agent_executor = AgentExecutor(
        agent=agent,
        tools=tools,
        verbose=True,
        handle_parsing_errors=True # <-- Thêm dòng này
    )
    return agent_executor

# if __name__ == "__main__":
#     stock_agent = create_stock_agent()
#     # Sử dụng phương thức .invoke() thay cho .run() đã cũ
#     # result = stock_agent.invoke({
#     #     "input": "So sánh mức tăng của các cổ phiếu bất động sản với mức tăng của ngành bất động sản trong 3 tháng gần nhất",
#     #     "chat_history": []
#     # })
#     result = stock_agent.invoke({
#         "input": "đọc tin trên f319 về mã DPM",
#         "chat_history": []
#     })
#     # In ra kết quả cuối cùng
#     print("\n--- FINAL RESULT ---")
#     print(result['output'])

# --- TẠO HÀM MAIN BẤT ĐỒNG BỘ ĐỂ CHẠY TEST ---
async def main():
    print("--- Creating News Agent ---")
    agent = create_stock_agent()
    question = "đọc tin mã CEO trên fireant"
    # SỬ DỤNG `await` và `ainvoke` THAY VÌ `invoke`
    result = await agent.ainvoke({
       "input": question,
        "chat_history": [] # Bỏ qua memory khi test riêng
    })
    print("\n\n--- FINAL RESULT ---")
    print(result['output'])

if __name__ == '__main__':

    # Chạy hàm main bất đồng bộ bằng asyncio

    asyncio.run(main()) 