# Tích hợp agent vào telegram, nhưng server vẫn cục bộ
# Hướng dẫn:
# Bash: uvicorn telegram:app --host 0.0.0.0 --port 8000
# Bash mở ngrok: ngrok http 8000
# Bash để tạo webhook: curl -X POST "https://api.telegram.org/bot7772566751:AAGKyWEzFgmFGca2pQzG-pFHqk1KaWxuAtg/setWebhook?url=https://keenan-unvitiable-nonunderstandingly.ngrok-free.dev/webhook"

# Đưa lên web service render free
# Bash để tạo webhook trên render curl -X POST "https://api.telegram.org/bot7772566751:AAGKyWEzFgmFGca2pQzG-pFHqk1KaWxuAtg/setWebhook?url=https://stockagentbot.onrender.com/webhook"

from fastapi import FastAPI, Request, BackgroundTasks
import requests
import time
from langchain.memory import ConversationBufferMemory
import os
from langchain.callbacks.base import BaseCallbackHandler
from langchain.schema.agent import AgentAction
from typing import Any, Dict, List
from datetime import datetime, timedelta
import asyncio 
from langchain.callbacks.base import AsyncCallbackHandler 

from langchain_agent import create_stock_agent
import requests
from fastapi.responses import FileResponse
# ====== CẤU HÌNH =======
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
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
RUNNING_TASKS = {}  # Lưu asyncio.Task đang chạy cho từng chat_id
STOP_FLAGS = {}

# --- HÀM GỬI TIN NHẮN TELEGRAM ---
def send_telegram_message(chat_id: int, text: str):
    if not text: return
    if len(text) <= TELEGRAM_MAX_LENGTH:
        json_payload = {"chat_id": chat_id, "text": text}
        response = requests.post(f"{TELEGRAM_API_URL}/sendMessage", json=json_payload)
        if response.status_code != 200: print(f"!!! Telegram API Error: {response.text}")
    else:
        chunks = [text[i:i + TELEGRAM_MAX_LENGTH] for i in range(0, len(text), TELEGRAM_MAX_LENGTH)]
        for i, chunk in enumerate(chunks):
            json_payload = {"chat_id": chat_id, "text": chunk}
            response = requests.post(f"{TELEGRAM_API_URL}/sendMessage", json=json_payload)
            time.sleep(1)
    return response.json()["result"]["message_id"]

def edit_telegram_message(chat_id: int, message_id: int, text: str):
    """Chỉnh sửa nội dung tin nhắn."""
    url = f"{TELEGRAM_API_URL}/editMessageText"
    requests.post(url, json={"chat_id": chat_id, "message_id": message_id, "text": text})

def delete_telegram_message(chat_id: int, message_id: int):
    """Xoá tin nhắn."""
    url = f"{TELEGRAM_API_URL}/deleteMessage"
    requests.post(url, json={"chat_id": chat_id, "message_id": message_id})

# ====== HÀM XỬ LÝ AGENT TRONG NỀN ======
async def run_agent_and_reply(chat_id: int, user_text: str):
    global stock_agent, ACTIVE_CHATS, CONVERSATION_MEMORY, RUNNING_TASKS
    try:
        print(f"--- [START] Background task for chat_id: {chat_id} ---")

        # Kiểm tra nếu task bị hủy trước khi bắt đầu
        await asyncio.sleep(0)  # cho phép kiểm tra cancel ngay lập tức
        if asyncio.current_task().cancelled():
            raise asyncio.CancelledError
    
        # --- LẤY HOẶC TẠO BỘ NHỚ CHO USER ---
        if chat_id not in CONVERSATION_MEMORY:
            print(f"--- [MEMORY] Creating new memory for chat_id: {chat_id} ---")
            CONVERSATION_MEMORY[chat_id] = ConversationBufferMemory(memory_key="chat_history", return_messages=True)
        
        memory = CONVERSATION_MEMORY[chat_id]

        # send_telegram_message(chat_id, "Đã nhận yêu cầu. Tôi đang bắt đầu phân tích... 🤔")

        # Khởi tạo handler mới (phiên bản async)
        callback_handler = AsyncTelegramCallbackHandler(chat_id=chat_id)

        RUNNING_TASKS[chat_id] = asyncio.current_task()

        # ⚠️ Thêm khối try riêng để bắt CancelledError
        # try:
        #     reply = await stock_agent.ainvoke(
        #         {"input": user_text, "chat_history": memory.chat_memory.messages},
        #         config={"callbacks": [callback_handler]},
        #     )
        # except asyncio.CancelledError:
        #     print(f"--- [CANCELLED] Task for chat_id {chat_id} cancelled ---")
        #     send_telegram_message(chat_id, "⚠️ Yêu cầu đã bị dừng.")
        #     raise  # ném ra để finally xử lý cleanup

        # ⚙️ Chạy agent có thể bị hủy giữa chừng
        async def run_agent_safe():
            """Bao bọc để có thể hủy an toàn trong khi agent chạy."""
            agent_task = asyncio.create_task(
                stock_agent.ainvoke(
                    {"input": user_text, "chat_history": memory.chat_memory.messages},
                    config={"callbacks": [callback_handler]},
                )
            )
            try:
                while not agent_task.done():
                    # Cho phép event loop kiểm tra hủy
                    await asyncio.sleep(0.3)
                    if asyncio.current_task().cancelled():
                        agent_task.cancel()
                        raise asyncio.CancelledError
                return await agent_task
            except asyncio.CancelledError:
                agent_task.cancel()
                raise

        try:
            reply = await asyncio.wait_for(run_agent_safe(), timeout=120)
        except asyncio.TimeoutError:
            print(f"--- [TIMEOUT] Chat ID {chat_id} quá 2 phút, tự động dừng ---")
            STOP_FLAGS[chat_id] = True
            send_telegram_message(chat_id, "⏰ Quá thời gian xử lý (2 phút), tôi đã dừng tiến trình này.")
            return
        except asyncio.CancelledError:
            print(f"--- [CANCELLED] Task for chat_id {chat_id} cancelled ---")
            # send_telegram_message(chat_id, "⚠️ Yêu cầu đã bị dừng.")
            raise
        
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
        RUNNING_TASKS.pop(chat_id, None)
        print(f"--- [UNLOCKED] Chat ID {chat_id} is now free. ---")

# ====== WEBHOOK ======
@app.post("/webhook")
async def telegram_webhook(request: Request, background_tasks: BackgroundTasks):
    data = await request.json()

    if "message" in data and "text" in data["message"]:

        # --- THÊM BỘ LỌC TIN NHẮN CŨ ---
        message_time = datetime.fromtimestamp(data["message"]["date"])
        # Bỏ qua tất cả các tin nhắn cũ hơn 60 giây
        if datetime.now() - message_time > timedelta(seconds=60):
            print(f"--- [IGNORED] Stale message from {message_time}, ignoring. ---")
            return {"ok": "stale_message_ignored"}
        
        chat_id = data["message"]["chat"]["id"]
        user_text = data["message"]["text"]

        # ---  /start ĐỂ XÓA BỘ NHỚ CŨ ---
        if user_text == "/start":
            print(f"--- [COMMAND] /start received from chat_id: {chat_id}. Clearing memory. ---")
            if chat_id in CONVERSATION_MEMORY:
                del CONVERSATION_MEMORY[chat_id] # Xóa lịch sử trò chuyện cũ
            welcome_message = """
            Chào bạn! Tôi là trợ lý chứng khoán, tôi có thể giúp gì cho bạn?
            Tôi có thể giúp bạn **lọc cổ phiếu** theo phương pháp SEPA, CANSLIM hoặc theo yêu cầu riêng và **tóm tắt tin tức** từ các trang như F319, Fireant.

            **Ví dụ, bạn có thể hỏi:**
            - "Đọc tin mã VNM trên Fireant"
            - "Lọc và phân tích cổ phiếu theo phương pháp SEPA"
            - "Lọc các cổ phiếu có giá trên 50 và vol > 2 triệu"

            Bạn cần tôi giúp gì hôm nay?
            """
            send_telegram_message(chat_id, welcome_message)
            return {"ok": "start_handled_and_memory_cleared"}
        
        # --- /stop ---
        if user_text.strip().lower() in ["/stop", "stop", "dừng"]:
            STOP_FLAGS[chat_id] = True
            task = RUNNING_TASKS.get(chat_id)
            if task and not task.done():
                task.cancel()
            send_telegram_message(chat_id, "🛑 Đã dừng yêu cầu hiện tại.")
            return {"ok": "stopped"}
    
        if chat_id in ACTIVE_CHATS:
            send_telegram_message(chat_id, "Tôi đang xử lý yêu cầu trước đó của bạn, vui lòng đợi một lát... ⏳")
            return {"ok": "already_processing"}

        if not user_text.strip().startswith("/"):
            STOP_FLAGS.pop(chat_id, None)
            ACTIVE_CHATS.add(chat_id)
            background_tasks.add_task(run_agent_and_reply, chat_id, user_text)
        else:
            print(f"--- [INFO] Command message ({user_text}) ignored for agent run ---")
    
    return {"ok": True}

# @app.get("/get_filtered_file")
# def get_filtered_file():
#     """Cho phép tải file filtered_stocks.txt"""
#     file_path = "/tmp/filtered_stocks.txt"
#     if os.path.exists(file_path):
#         return FileResponse(file_path, filename="filtered_stocks.txt")
#     return {"error": "File not found"}


# --- TẠO  CALLBACK HANDLER CẬP NHẬT TRẠNG THÁI---
class AsyncTelegramCallbackHandler(AsyncCallbackHandler):
    """Callback handler gửi tiến trình về Telegram, và chỉ hiển thị 1 tin duy nhất."""

    def __init__(self, chat_id: int):
        self.chat_id = chat_id
        self.message_id = None  # lưu tin nhắn tiến trình
        self.loading_task = None  # task để chạy hiệu ứng
        self.stop_loading = asyncio.Event()

    async def start_loading(self, base_message: str):
        """Hiệu ứng 3 chấm xoay."""

        if STOP_FLAGS.get(self.chat_id):
            # Nếu user đã yêu cầu dừng thì dừng luôn
            if self.message_id:
                await asyncio.to_thread(delete_telegram_message, self.chat_id, self.message_id)
            return
    
        dots = [".", "..", "..."]
        i = 0
        while not self.stop_loading.is_set():
            # 🛑 Cũng kiểm tra liên tục
            if STOP_FLAGS.get(self.chat_id):
                if self.message_id:
                    await asyncio.to_thread(delete_telegram_message, self.chat_id, self.message_id)
                return
            
            text = f"{base_message}{dots[i % 3]}"
            if self.message_id:
                await asyncio.to_thread(edit_telegram_message, self.chat_id, self.message_id, text)
            i += 1
            await asyncio.sleep(0.7)  # tốc độ xoay

    async def on_agent_action(self, action: AgentAction, **kwargs):
        if STOP_FLAGS.get(self.chat_id):
            if self.message_id:
                await asyncio.to_thread(delete_telegram_message, self.chat_id, self.message_id)
            return

        tool_name = action.tool
        print(f"[CALLBACK] Agent is using tool: {tool_name}")

        # Dừng hiệu ứng cũ (nếu có)
        self.stop_loading.set()
        if self.loading_task:
            await self.loading_task

        # Reset lại cờ hiệu ứng
        self.stop_loading.clear()

        # Tạo nội dung base
        if "f319" in tool_name:
            base = "📰 Đang đọc tin trên F319"
        elif "fireant" in tool_name:
            base = "📊 Đang lấy dữ liệu từ Fireant"
        elif "dynamic_filter" in tool_name:
            base = "⚙️ Đang lọc dữ liệu động"
        elif "filter_sepa" in tool_name:
            base = "🔍 Đang lọc cổ phiếu SEPA"
        elif "filter_canslim" in tool_name:
            base = "🔍 Đang lọc cổ phiếu CANSLIM"
        elif "analyze_sepa" in tool_name:
            base = "📈 Đang phân tích cổ phiếu SEPA"
        elif "analyze_canslim" in tool_name:
            base = "📊 Đang phân tích cổ phiếu CANSLIM"
        else:
            base = f"🤖 Đang chạy {tool_name}"

        # Gửi tin đầu tiên
        if self.message_id is None:
            self.message_id = await asyncio.to_thread(send_telegram_message, self.chat_id, base)
        else:
            await asyncio.to_thread(edit_telegram_message, self.chat_id, self.message_id, base)

        # Bắt đầu hiệu ứng loading
        self.loading_task = asyncio.create_task(self.start_loading(base))

    async def on_chain_end(self, outputs, **kwargs):
        """Khi toàn bộ agent kết thúc."""
        # Dừng hiệu ứng
        self.stop_loading.set()
        if self.loading_task:
            await self.loading_task

        # Xoá tin nhắn tiến trình
        if self.message_id:
            await asyncio.to_thread(delete_telegram_message, self.chat_id, self.message_id)
            self.message_id = None