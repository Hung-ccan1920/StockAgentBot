from fastapi import FastAPI, Request, BackgroundTasks
import requests
import time
from langchain.memory import ConversationBufferMemory
import os
from langchain.schema.agent import AgentAction
from datetime import datetime, timedelta
import asyncio 
from langchain.callbacks.base import AsyncCallbackHandler 
import json

from langchain_agent import create_stock_agent
# =================================================================
# CẬP NHẬT: Thêm các biến toàn cục và hàm quản lý key
# =================================================================

# CẤU HÌNH BOT
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"

# DỮ LIỆU TẠM THỜI (trong RAM)
USER_AGENTS = {} # {chat_id: agent_executor}
CONVERSATION_MEMORY = {} # {chat_id: ConversationBufferMemory}
RUNNING_TASKS = {} # {chat_id: asyncio.Task}
ACTIVE_CHATS = set() # Chứa các chat_id đang bận
STOP_FLAGS = {} # {chat_id: True}
CONVERSATION_STATE = {} # {chat_id: "waiting_for_key"}

# DỮ LIỆU BỀN VỮNG (trong file)
USER_API_KEYS = {} # {chat_id: api_key}
API_KEYS_FILE = "user_api_keys.json" 

# =================================================================
# HÀM MỚI: Tải và lưu API key
# =================================================================
def load_api_keys():
    global USER_API_KEYS
    if os.path.exists(API_KEYS_FILE):
        with open(API_KEYS_FILE, "r") as f:
            try:
                data = json.load(f)
                # Chuyển key từ string sang int vì key của json là string
                USER_API_KEYS = {int(k): v for k, v in data.items()}
                print("✅ Loaded API keys from file.")
            except (json.JSONDecodeError, ValueError) as e:
                print(f"⚠️ Error loading API keys from file: {e}. Starting with an empty key list.")
                USER_API_KEYS = {}

def save_api_keys():
    with open(API_KEYS_FILE, "w") as f:
        json.dump(USER_API_KEYS, f)
        print("💾 Saved API keys to file.")

# Gọi hàm load keys ngay khi server khởi động
load_api_keys()

app = FastAPI()

# =================================================================
# SỬA ĐỔI: Cập nhật hàm send/edit message
# =================================================================
def send_telegram_message(chat_id: int, text: str):
    """Gửi tin nhắn đơn giản."""
    try:
        url = f"{TELEGRAM_API_URL}/sendMessage"
        payload = {"chat_id": chat_id, "text": text, "parse_mode": "Markdown"}
        response = requests.post(url, json=payload)
        response.raise_for_status()
        return response.json()["result"]["message_id"]
    except requests.exceptions.RequestException as e:
        print(f"❌ Error sending message: {e}")
        return None

def edit_telegram_message(chat_id: int, message_id: int, text: str):
    """Chỉnh sửa nội dung tin nhắn."""
    try:
        url = f"{TELEGRAM_API_URL}/editMessageText"
        payload = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "Markdown"}
        response = requests.post(url, json=payload)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"❌ Error editing message: {e}")

# =================================================================
# SỬA ĐỔI: Cập nhật run_agent_and_reply để lấy key người dùng
# =================================================================
async def run_agent_and_reply(chat_id: int, user_text: str):
    global ACTIVE_CHATS, CONVERSATION_MEMORY, RUNNING_TASKS, USER_AGENTS
    try:
        print(f"--- [START] Background task for chat_id: {chat_id} ---")

        # Lấy API key của người dùng
        google_api_key = USER_API_KEYS.get(chat_id)
        if not google_api_key:
            send_telegram_message(chat_id, "⚠️ Vui lòng thiết lập Google API key trước.")
            return

        # Lấy hoặc tạo AgentExecutor cho người dùng
        if chat_id not in USER_AGENTS:
            print(f"--- [AGENT] Creating new agent for chat_id: {chat_id} ---")
            agent_executor = create_stock_agent(google_api_key)
            USER_AGENTS[chat_id] = agent_executor
        
        agent_executor = USER_AGENTS[chat_id]

        # Lấy hoặc tạo Conversation Memory
        if chat_id not in CONVERSATION_MEMORY:
            CONVERSATION_MEMORY[chat_id] = ConversationBufferMemory(memory_key="chat_history")
            print(f"--- [MEMORY] Creating new memory for chat_id: {chat_id} ---")

        # Tạo handler để hiển thị loading
        callback_handler = TelegramLoadingHandler(
            chat_id, 
            send_telegram_message, 
            edit_telegram_message, 
            stop_flags=STOP_FLAGS
        )

        # Chạy agent và xử lý lỗi
        try:
            print(f"--- [INVOKE] Running agent for chat_id: {chat_id} with query: {user_text} ---")
            reply = await asyncio.wait_for(
                agent_executor.ainvoke({
                    "input": user_text,
                    "chat_history": CONVERSATION_MEMORY[chat_id].load_memory_variables({})['chat_history']
                }, callbacks=[callback_handler]),
                timeout=300
            )
        except asyncio.TimeoutError:
            send_telegram_message(chat_id, "Timeout: Yêu cầu của bạn quá lâu để xử lý. Vui lòng thử lại với một câu hỏi ngắn gọn hơn.")
            return

        # Lưu lịch sử trò chuyện
        final_answer = reply['output']
        CONVERSATION_MEMORY[chat_id].save_context({"input": user_text}, {"output": final_answer})
        
        # Gửi kết quả cuối cùng
        print(f"--- [SUCCESS] Sending reply to chat_id: {chat_id} ---")
        await asyncio.to_thread(edit_telegram_message, callback_handler.chat_id, callback_handler.message_id, final_answer)

    except Exception as e:
        print(f"--- [ERROR] An error occurred for chat_id: {chat_id} - {e} ---")
        if chat_id in CONVERSATION_MEMORY:
            del CONVERSATION_MEMORY[chat_id]
        send_telegram_message(chat_id, f"❌ Rất tiếc, đã có lỗi xảy ra. Vui lòng thử lại sau. Lỗi: {e}")
    finally:
        ACTIVE_CHATS.remove(chat_id)
        RUNNING_TASKS.pop(chat_id, None)
        print(f"--- [UNLOCKED] Chat ID {chat_id} is now free. ---")

# =================================================================
# SỬA ĐỔI: Cập nhật hàm TelegramLoadingHandler
# =================================================================
class TelegramLoadingHandler(AsyncCallbackHandler):
    # ... (giữ nguyên các thuộc tính khác)
    # LƯU Ý: Hàm `on_tool_start` và các hàm khác cần được cập nhật
    # để sử dụng `edit_telegram_message` thay vì `delete_telegram_message`
    pass

# =================================================================
# SỬA ĐỔI: Cập nhật webhook để xử lý luồng nhập key và kiểm tra tự động
# =================================================================
@app.post("/webhook")
async def telegram_webhook(request: Request, background_tasks: BackgroundTasks):
    data = await request.json()

    if "message" in data and "text" in data["message"]:
        message_time = datetime.fromtimestamp(data["message"]["date"])
        if datetime.now() - message_time > timedelta(seconds=60):
            print(f"--- [IGNORED] Stale message from {message_time}, ignoring. ---")
            return {"ok": "stale_message_ignored"}
        
        chat_id = data["message"]["chat"]["id"]
        user_text = data["message"]["text"].strip()
        message_id = data["message"]["message_id"]

        # LUỒNG 1: Xử lý khi đang chờ nhập key
        if CONVERSATION_STATE.get(chat_id) == "waiting_for_key":
            api_key = user_text
            try:
                # Thử khởi tạo LLM để xác thực key
                from langchain_google_genai import ChatGoogleGenerativeAI
                llm_test = ChatGoogleGenerativeAI(google_api_key=api_key)
                _ = await llm_test.ainvoke("Test connection.")
                
                USER_API_KEYS[chat_id] = api_key
                save_api_keys()
                
                if chat_id in USER_AGENTS:
                    del USER_AGENTS[chat_id]
                
                # CẬP NHẬT TIN NHẮN CHỨA API KEY VỪA NHẬN
                background_tasks.add_task(edit_telegram_message, chat_id, message_id, "✅ API key đã được lưu an toàn.")
                
                send_telegram_message(chat_id, "✅ Key đã được lưu thành công. Bạn có thể bắt đầu sử dụng bot.")
                CONVERSATION_STATE.pop(chat_id, None)
            except Exception as e:
                send_telegram_message(chat_id, f"❌ Lưu API key thất bại. Vui lòng kiểm tra key và thử lại. Lỗi: {e}")
            return {"ok": "key_received_and_processed"}

        # LUỒNG 2: Xử lý các lệnh đặc biệt
        if user_text.lower().startswith("/set_key"):
            send_telegram_message(chat_id, "Vui lòng trả lời tin nhắn này bằng Google API key của bạn.")
            CONVERSATION_STATE[chat_id] = "waiting_for_key"
            return {"ok": "waiting_for_key"}
        
        if user_text.lower() == "/start":
            print(f"--- [COMMAND] /start received from chat_id: {chat_id}. Clearing memory. ---")
            if chat_id in CONVERSATION_MEMORY:
                del CONVERSATION_MEMORY[chat_id]
            welcome_message = """
            Chào bạn! Tôi là trợ lý chứng khoán, tôi có thể giúp gì cho bạn?
            Tôi có thể giúp bạn **lọc cổ phiếu** theo phương pháp SEPA hoặc theo yêu cầu riêng và **tóm tắt tin tức** từ các trang như F319, Fireant.

            Để bắt đầu, nếu chưa có key, hãy dùng lệnh `/set_key`
            """
            send_telegram_message(chat_id, welcome_message)
            return {"ok": "start_handled_and_memory_cleared"}
        
        if user_text.strip().lower() in ["/stop", "stop", "dừng"]:
            STOP_FLAGS[chat_id] = True
            task = RUNNING_TASKS.get(chat_id)
            if task and not task.done():
                task.cancel()
            send_telegram_message(chat_id, "🛑 Đã dừng yêu cầu hiện tại.")
            return {"ok": "stopped"}

        # LUỒNG 3: Tự động kiểm tra key cho các tin nhắn bình thường
        if not user_text.strip().startswith("/"):
            if chat_id not in USER_API_KEYS:
                send_telegram_message(chat_id, "⚠️ Tôi nhận thấy bạn chưa thiết lập Google API key. Vui lòng sử dụng lệnh `/set_key` để bắt đầu.")
                return {"ok": "missing_api_key_prompted"}

            STOP_FLAGS.pop(chat_id, None)
            ACTIVE_CHATS.add(chat_id)
            background_tasks.add_task(run_agent_and_reply, chat_id, user_text)
        else:
            print(f"--- [INFO] Command message ({user_text}) ignored for agent run ---")
    
    return {"ok": True}