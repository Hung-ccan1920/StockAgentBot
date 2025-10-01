# Tích hợp agent vào telegram, nhưng server vẫn cục bộ
#Hướng dẫn:
# Bash: uvicorn telegram:app --host 0.0.0.0 --port 8000
# Bash mở ngrok: ngrok http 8000
# Bash để tạo webhook: curl -X POST "https://api.telegram.org/bot7772566751:AAGKyWEzFgmFGca2pQzG-pFHqk1KaWxuAtg/setWebhook?url=https://keenan-unvitiable-nonunderstandingly.ngrok-free.dev/webhook"


from fastapi import FastAPI, Request, BackgroundTasks
import requests
import time
from langchain_agent import create_stock_agent
# --- THÊM IMPORT MỚI CHO MEMORY ---
from langchain.memory import ConversationBufferMemory

# ====== CẤU HÌNH =======
TELEGRAM_TOKEN = "7772566751:AAGKyWEzFgmFGca2pQzG-pFHqk1KaWxuAtg" # Thay token của bạn
TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
TELEGRAM_MAX_LENGTH = 4096

app = FastAPI()

# --- KHỞI TẠO AGENT MỘT LẦN DUY NHẤT ---
print("--- Initializing Stock Agent... ---")
stock_agent = create_stock_agent()
print("--- Stock Agent Initialized. Server is ready. ---")

# --- QUẢN LÝ TÁC VỤ VÀ BỘ NHỚ ---
ACTIVE_CHATS = set()
# Tạo một dictionary để lưu trữ bộ nhớ cho mỗi cuộc trò chuyện (mỗi chat_id)
CONVERSATION_MEMORY = {}

# --- HÀM GỬI TIN NHẮN TELEGRAM ---
def send_telegram_message(chat_id: int, text: str):
    # ... (hàm này giữ nguyên như cũ, không cần thay đổi)
    if not text: return
    if len(text) <= TELEGRAM_MAX_LENGTH:
        json_payload = {"chat_id": chat_id, "text": text}
        response = requests.post(f"{TELEGRAM_API_URL}/sendMessage", json=json_payload)
        if response.status_code != 200: print(f"!!! Telegram API Error: {response.text}")
    else:
        chunks = [text[i:i + TELEGRAM_MAX_LENGTH] for i in range(0, len(text), TELEGRAM_MAX_LENGTH)]
        for i, chunk in enumerate(chunks):
            json_payload = {"chat_id": chat_id, "text": chunk}
            requests.post(f"{TELEGRAM_API_URL}/sendMessage", json=json_payload)
            time.sleep(1)

# ====== HÀM XỬ LÝ AGENT TRONG NỀN ======
def run_agent_and_reply(chat_id: int, user_text: str):
    global stock_agent, ACTIVE_CHATS, CONVERSATION_MEMORY
    try:
        print(f"--- [START] Background task for chat_id: {chat_id} ---")
        
        # --- LẤY HOẶC TẠO BỘ NHỚ CHO USER ---
        if chat_id not in CONVERSATION_MEMORY:
            print(f"--- [MEMORY] Creating new memory for chat_id: {chat_id} ---")
            CONVERSATION_MEMORY[chat_id] = ConversationBufferMemory(memory_key="chat_history", return_messages=True)
        
        memory = CONVERSATION_MEMORY[chat_id]

        # --- CHẠY AGENT VỚI BỘ NHỚ ---
        # Truyền cả input và lịch sử trò chuyện (messages) vào agent
        reply = stock_agent.invoke({
            "input": user_text,
            "chat_history": memory.chat_memory.messages 
        })
        
        # --- LƯU LẠI CUỘC TRÒ CHUYỆN VÀO BỘ NHỚ ---
        memory.save_context({"input": user_text}, {"output": reply['output']})
        
        # Gửi lại kết quả về Telegram
        send_telegram_message(chat_id, reply['output'])
        print(f"--- [FINISH] Background task for chat_id: {chat_id} ---")
    except Exception as e:
        # ... (phần xử lý lỗi giữ nguyên)
        print(f"!!! [ERROR] in background task for {chat_id}: {e}")
        send_telegram_message(chat_id, f"Đã có lỗi xảy ra trong quá trình xử lý: {e}")
    finally:
        ACTIVE_CHATS.remove(chat_id)
        print(f"--- [UNLOCKED] Chat ID {chat_id} is now free. ---")

# ====== WEBHOOK ======
@app.post("/webhook")
async def telegram_webhook(request: Request, background_tasks: BackgroundTasks):
    # ... (phần code này giữ nguyên như cũ, trừ logic /start)
    data = await request.json()
    if "message" in data and "text" in data["message"]:
        chat_id = data["message"]["chat"]["id"]
        user_text = data["message"]["text"]

        # --- CẬP NHẬT LOGIC /start ĐỂ XÓA BỘ NHỚ CŨ ---
        if user_text == "/start":
            print(f"--- [COMMAND] /start received from chat_id: {chat_id}. Clearing memory. ---")
            if chat_id in CONVERSATION_MEMORY:
                del CONVERSATION_MEMORY[chat_id] # Xóa lịch sử trò chuyện cũ
            welcome_message = "Chào bạn! Tôi là trợ lý chứng khoán, tôi có thể giúp gì cho bạn?"
            send_telegram_message(chat_id, welcome_message)
            return {"ok": "start_handled_and_memory_cleared"}
        
        if chat_id in ACTIVE_CHATS:
            send_telegram_message(chat_id, "Tôi đang xử lý yêu cầu trước đó của bạn, vui lòng đợi một lát... ⏳")
            return {"ok": "already_processing"}

        ACTIVE_CHATS.add(chat_id)
        background_tasks.add_task(run_agent_and_reply, chat_id, user_text)
    return {"ok": True}