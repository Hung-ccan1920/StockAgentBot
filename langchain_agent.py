"""
langchain_agent.py
--------------------------------
Xây dựng Agent dùng LangChain với Google Gemini, có thể gọi các tool:
- download_data
- filter_sepa
- filter_canslim
- analyze_with_gemini
"""
import os
from langchain.agents import AgentExecutor, create_react_agent, Tool
from langchain_core.prompts import PromptTemplate
from langchain_google_genai import ChatGoogleGenerativeAI

# Import các hàm đã có từ các file khác của bạn
from stock_downloader import download_cophieu68
from stock_pipeline import load_data_txt, compute_indicators, filter_sepa_technical, filter_canslim_technical
from gemini_client import analyze_stocks

# ---------------------
# Các hàm wrapper cho Tool (Giữ nguyên như cũ)
# ---------------------
def tool_download_data(query: str) -> str:
    """Tải dữ liệu chứng khoán mới nhất từ cophieu68.vn."""
    path = download_cophieu68()
    return f"Dữ liệu đã được tải thành công và lưu tại: {path}"

def tool_filter_sepa(query: str) -> str:
    """Chạy bộ lọc cổ phiếu theo các tiêu chí kỹ thuật của phương pháp SEPA."""
    df = load_data_txt()
    df = compute_indicators(df)
    filtered = filter_sepa_technical(df)
    stock_list = filtered['Ticker'].tolist()
    return f"Bộ lọc SEPA tìm thấy {len(stock_list)} cổ phiếu tiềm năng: {stock_list}\n"

def tool_filter_canslim(query: str) -> str:
    """Chạy bộ lọc cổ phiếu theo các tiêu chí kỹ thuật của phương pháp CANSLIM."""
    df = load_data_txt()
    df = compute_indicators(df)
    filtered = filter_canslim_technical(df)
    stock_list = filtered['Ticker'].tolist()
    return f"Bộ lọc CANSLIM tìm thấy {len(stock_list)} cổ phiếu tiềm năng: {stock_list}"

def tool_analyze_sepa(query: str) -> str:
    """
    Nhận một danh sách cổ phiếu và sử dụng Gemini để phân tích, đánh giá.
    Hàm này phân tích kết quả từ bộ lọc SEPA.
    """
    analysis_result = analyze_stocks(query, method="SEPA")
    return analysis_result

def tool_analyze_canslim(query: str) -> str:
    """
    Nhận một danh sách cổ phiếu và sử dụng Gemini để phân tích, đánh giá.
    Hàm này hphân tích kết quả từ bộ lọc CANSLIM.
    """
    analysis_result = analyze_stocks(query, method="CANSLIM")
    return analysis_result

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
                                 temperature=0.2,
                                 max_output_tokens=8192)

    # 2. Định nghĩa danh sách các công cụ
    tools = [
        Tool(
            name="Download Stock Data",
            func=tool_download_data,
            description="Rất hữu ích khi người dùng yêu cầu tải hoặc cập nhật dữ liệu chứng khoán mới nhất."
        ),
        Tool(
            name="Filter SEPA Stocks",
            func=tool_filter_sepa,
            description="Rất hữu ích khi người dùng yêu cầu lọc cổ phiếu theo tiêu chí SEPA."
        ),
        Tool(
            name="Filter CANSLIM Stocks",
            func=tool_filter_canslim,
            description="Rất hữu ích khi người dùng yêu cầu lọc cổ phiếu theo tiêu chí CANSLIM."
        ),
        Tool(
            name="Analyze SEPA Stocks with Gemini",
            func=tool_analyze_sepa,
            description="Rất hữu ích khi người dùng yêu cầu phân tích, đánh giá hoặc tóm tắt về một danh sách cổ phiếu đã được lọc theo bộ lọc tiêu chí SEPA."
        ),
                Tool(
            name="Analyze CANSLIM Stocks with Gemini",
            func=tool_analyze_canslim,
            description="Rất hữu ích khi người dùng yêu cầu phân tích, đánh giá hoặc tóm tắt về một danh sách cổ phiếu đã được lọc theo bộ lọc tiêu chí CANSLIM."
        ),
    ]

# 3. Tạo Prompt Template cho Agent (phiên bản nghiêm khắc hơn)
    prompt = PromptTemplate.from_template(
        """
        Bạn là một trợ lý phân tích chứng khoán chuyên nghiệp. Hãy suy nghĩ và hành động theo từng bước một.
        Dưới đây là lịch sử cuộc trò chuyện trước đó giữa bạn và người dùng: {chat_history}
        Bây giờ, hãy tiếp tục cuộc trò chuyện. Hãy trả lời câu hỏi của người dùng.

        QUY TẮC QUAN TRỌNG: Yêu cầu của người dùng trong đó có hành động lọc (Filter), kiểm tra lịch sử trò chuyện xem đã tải dữ liệu chưa, nếu chưa thì bạn PHẢI gọi công cụ "Download Stock Data" đầu tiên để đảm bảo dữ liệu là mới nhất, nếu dữ liệu chứng khoán mới nhất thì không cần gọi tool nữa.
        Khi người dùng chỉ yêu cầu phân tích 1 hoặc vài cổ phiếu cụ thể, thì không cần gọi công cụ "Download Stock Data, sử dụng tool phân tích, nếu người dùng không nêu cụ thể trường phải thì mặc định trường phải SEPA
        QUY TẮC TRẢ LỜI: Khi một công cụ đã trả về một bài phân tích chi tiết, Final Answer của bạn PHẢI LÀ TOÀN BỘ NỘI DUNG của bài phân tích đó, không được tóm tắt hay thêm bớt
        Bạn có quyền truy cập vào các công cụ sau:

        {tools}

        Hãy tuân thủ định dạng sau một cách nghiêm ngặt:

        Question: câu hỏi bạn nhận được
        Thought: bạn nên suy nghĩ về những gì cần làm cho bước tiếp theo.
        Action: hành động DUY NHẤT cần thực hiện, phải là một trong các công cụ sau [{tool_names}]
        Action Input: đầu vào cho hành động đó

        SAU KHI ĐƯA RA "Action" và "Action Input", HÃY DỪNG LẠI. Đừng tự viết "Observation".

        Nếu bạn đã có đủ thông tin để trả lời, hãy sử dụng định dạng sau:
        Thought: Tôi đã có câu trả lời cuối cùng.
        Final Answer: câu trả lời cuối cùng cho câu hỏi ban đầu.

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


if __name__ == "__main__":
    stock_agent = create_stock_agent()
    
    # Sử dụng phương thức .invoke() thay cho .run() đã cũ
    result = stock_agent.invoke({
        "input": "Hãy lọc các cổ phiếu theo tiêu chí CANSLIM, sau đó phân tích danh sách cổ phiếu đó."
    })
    
    # In ra kết quả cuối cùng
    print("\n--- FINAL RESULT ---")
    print(result['output'])