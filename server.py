"""
server.py
--------------------------------
API server cho Stock Agent (LangChain + Gemini)
"""

from fastapi import FastAPI
from pydantic import BaseModel
from langchain_agent import create_stock_agent

# Khởi tạo FastAPI app
app = FastAPI(title="Stock Agent API")

# Khởi tạo Agent khi server start
agent = create_stock_agent()


# Định nghĩa schema cho request
class ChatRequest(BaseModel):
    query: str


@app.post("/chat")
def chat(request: ChatRequest):
    """
    Nhận query từ user và trả lời bằng Agent.
    """
    try:
        # Dùng .invoke() và lấy kết quả từ key 'output'
        response_data = agent.invoke({"input": request.query})
        response = response_data['output']
        return {"query": request.query, "response": response}
    except Exception as e:
        return {"error": str(e)}


@app.get("/")
def root():
    return {"message": "Stock Agent API is running. Use POST /chat to interact."}
