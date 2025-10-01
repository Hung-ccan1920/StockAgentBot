# TÍch hợp agent vào web cục bộ 
#Hướng dẫn:
# Bash: uvicorn main:app --reload
# Mở http://127.0.0.1:8000


from fastapi import FastAPI, Request
from fastapi.responses import HTMLResponse, JSONResponse
from fastapi.staticfiles import StaticFiles
# import markdown
from langchain_agent import create_stock_agent


# Khởi tạo FastAPI
app = FastAPI()

# Gắn folder chứa file tĩnh (css, js)
app.mount("/static", StaticFiles(directory="static"), name="static")

@app.get("/", response_class=HTMLResponse)
async def get_home():
    with open("templates/index.html", "r", encoding="utf-8") as f:
        return f.read()

@app.post("/chat")
async def chat(request: Request):
    data = await request.json()
    user_message = data.get("message", "")
    
    # Gọi agent chứng khoán 
    stock_agent = create_stock_agent()
    
    result = stock_agent.invoke({"input": user_message})

    return JSONResponse({"reply": result['output']})
