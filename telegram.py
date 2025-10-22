# Tích hợp agent vào telegram, nhưng server vẫn cục bộ
# Hướng dẫn:
# Bash: uvicorn telegram:app --host 0.0.0.0 --port 8000

# Trong code có chạy ngrok rồi nên ko cần chạy ngrok thủ công nữa
# Bash mở ngrok: ngrok http 8000

# Bash để tạo webhook: curl -X POST "https://api.telegram.org/bot7772566751:AAGKyWEzFgmFGca2pQzG-pFHqk1KaWxuAtg/setWebhook?url=https://keenan-unvitiable-nonunderstandingly.ngrok-free.dev/webhook"

# Đưa lên web service render free
# Bash để tạo webhook trên render curl -X POST "https://api.telegram.org/bot7772566751:AAGKyWEzFgmFGca2pQzG-pFHqk1KaWxuAtg/setWebhook?url=https://stockagentbot.onrender.com/webhook"

# Chạy ở server cần chạy thêm:
# playwright install chromium
# python -c "import nltk; nltk.download('punkt')"
# python -c "import nltk; nltk.download('punkt_tab')"

# import threading

import requests
import time
# from langchain.memory import ConversationBufferMemory
import os
from langchain.schema.agent import AgentAction
from datetime import datetime, timedelta
import asyncio 
from langchain.callbacks.base import AsyncCallbackHandler 
# import json
from contextlib import asynccontextmanager
# from pyngrok import ngrok
from memory_manager import MemoryManager

from ngrok_manager import start_ngrok_auto_restart, stop_ngrok_monitor
from langchain_agent import create_stock_agent
# from stock_tool import scrape_article_24hmoney
# from AI_client import summarize_with_ai
import schedule
from user_manager import UserManager
import sys

# CẤU HÌNH BOT
TELEGRAM_TOKEN = os.getenv("TELEGRAM_TOKEN")
TELEGRAM_API_URL = f"https://api.telegram.org/bot{TELEGRAM_TOKEN}"
TELEGRAM_MAX_LENGTH = 4096

# DỮ LIỆU TẠM THỜI (trong RAM)
USER_AGENTS = {} # {chat_id: agent_executor}
CONVERSATION_MEMORY = {} # {chat_id: ConversationBufferMemory}
RUNNING_TASKS = {} # {chat_id: asyncio.Task}
ACTIVE_CHATS = set() # Chứa các chat_id đang bận
STOP_FLAGS = {} # {chat_id: True}
CONVERSATION_STATE = {} # {chat_id: "waiting_for_key"}

SCHEDULER_TASK = None     
DAILY_TASK = None 

# ⚙️ Dành riêng cho Windows để tránh lỗi WinError 64
if sys.platform == "win32":
    asyncio.set_event_loop_policy(asyncio.WindowsSelectorEventLoopPolicy())
user_manager = UserManager()  # Tạo instance dùng chung

from fastapi import FastAPI, Request, BackgroundTasks
from fastapi.middleware.cors import CORSMiddleware

@asynccontextmanager
async def lifespan(app: FastAPI):
    """Quản lý vòng đời ứng dụng — khởi động và dừng scheduler khi app start/stop."""
    global SCHEDULER_TASK, DAILY_TASK
    
    # Khởi động ngrok
    public_url = start_ngrok_auto_restart(port=8000)
    print("Ngrok Public URL:", public_url)

    # 🚀 Khi ứng dụng khởi động
    SCHEDULER_TASK = asyncio.create_task(schedule.report_scheduler_loop())
    DAILY_TASK = asyncio.create_task(schedule.daily_scheduler_loop())

    print("🚀 Scheduler loop started in background.")

    try:
        yield  # 👈 cho phép app chạy

        print("🛑 Đang tắt ngrok...")
        stop_ngrok_monitor()
    finally:
        # 🛑 Khi ứng dụng dừng
        if SCHEDULER_TASK:
            SCHEDULER_TASK.cancel()
        if DAILY_TASK:
            DAILY_TASK.cancel()
            
        try:
            await asyncio.gather(SCHEDULER_TASK, DAILY_TASK, return_exceptions=True)
        except asyncio.CancelledError:
            pass

# Tạo app FastAPI với lifespan handler
app = FastAPI(lifespan=lifespan)

# Cho phép truy cập từ ngrok, render, v.v.
app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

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

# Gán callback cho module schedule
schedule.send_telegram_callback = send_telegram_message
schedule.get_subscribers_callback = user_manager.get_report_subscribers

def edit_telegram_message(chat_id: int, message_id: int, text: str):
    """Chỉnh sửa nội dung tin nhắn."""
    # url = f"{TELEGRAM_API_URL}/editMessageText"
    # requests.post(url, json={"chat_id": chat_id, "message_id": message_id, "text": text})
    try:
        url = f"{TELEGRAM_API_URL}/editMessageText"
        payload = {"chat_id": chat_id, "message_id": message_id, "text": text, "parse_mode": "Markdown"}
        response = requests.post(url, json=payload)
        response.raise_for_status()
    except requests.exceptions.RequestException as e:
        print(f"❌ Error editing message: {e}")

def delete_telegram_message(chat_id: int, message_id: int):
    """Xoá tin nhắn."""
    url = f"{TELEGRAM_API_URL}/deleteMessage"
    requests.post(url, json={"chat_id": chat_id, "message_id": message_id})

async def is_valid_api_key(api_key: str) -> bool:
    """
    Kiểm tra xem API key có hợp lệ hay không.
    - sanitize input (loại bỏ newline/quote/leading-trailing spaces)
    - gọi kiểm tra với timeout ngắn để tránh vòng retry lâu của client
    """
    if not api_key:
        print("--- [KEY VALIDATION] No key provided.")
        return False

    # sanitize: loại bỏ quotes/newlines và trim
    sanitized = api_key.strip().replace("\n", "").replace("\r", "")
    # loại bỏ dấu nháy vô tình copy vào
    if sanitized.startswith('"') and sanitized.endswith('"'):
        sanitized = sanitized[1:-1].strip()
    sanitized = sanitized.replace("'", "")

    # check basic length so không gửi request vô nghĩa
    if len(sanitized) < 10:
        print(f"--- [KEY VALIDATION] Key too short after sanitize: '{sanitized}'")
        return False

    try:
        from langchain_google_genai import ChatGoogleGenerativeAI
    except Exception as e:
        print(f"--- [KEY VALIDATION ERROR] Can't import ChatGoogleGenerativeAI: {e}")
        return False

    try:
        model = os.getenv("MODEL")
        llm_test = ChatGoogleGenerativeAI(model=model, google_api_key=sanitized)

        # Gọi validation nhưng ép timeout ngắn để tránh retry lâu của client
        # nếu client bắt retry lâu, asyncio.wait_for sẽ raise TimeoutError
        try:
            await asyncio.wait_for(llm_test.ainvoke("ping"), timeout=5.0)
        except asyncio.TimeoutError:
            print("--- [KEY VALIDATION] Request timed out (possible long retries by underlying client).")
            return False
        except asyncio.CancelledError:
            print("--- [KEY VALIDATION] Validation cancelled.")
            return False

        # nếu đến đây không lỗi -> key khả dĩ hợp lệ
        return True

    except Exception as e:
        # log rõ exception, có thể là authentication/gRPC/header error (illegal header value...)
        # tránh in nguyên key ra log; chỉ in masked
        masked = sanitized[:6] + "..." if len(sanitized) > 6 else "****"
        print(f"--- [KEY VALIDATION ERROR] Invalid API key ({masked}): {e}")
        return False
    
# ====== HÀM XỬ LÝ AGENT TRONG NỀN ======
async def run_agent_and_reply(chat_id: int, user_text: str):
    global  ACTIVE_CHATS, CONVERSATION_MEMORY, RUNNING_TASKS, USER_AGENTS
    try:

        # Lấy API key của người dùng
        google_api_key = user_manager.get_api_key(chat_id)
        
        if not google_api_key:
            send_telegram_message(chat_id, "⚠️ Bạn chưa thiết lập Google API key. Vui lòng sử dụng lệnh `/set_key` để bắt đầu.")
            return 
            
        # Lấy hoặc tạo AgentExecutor cho người dùng
        if chat_id not in USER_AGENTS:
            print(f"--- [AGENT] Creating new agent for chat_id: {chat_id} ---")
            agent_executor = create_stock_agent(google_api_key=google_api_key)
            USER_AGENTS[chat_id] = agent_executor
        
        agent_executor = USER_AGENTS[chat_id]

        # Kiểm tra nếu task bị hủy trước khi bắt đầu
        await asyncio.sleep(0)  # cho phép kiểm tra cancel ngay lập tức
        if asyncio.current_task().cancelled():
            raise asyncio.CancelledError
        
        print(f"--- [START] Background task for chat_id: {chat_id} ---")

        
        if chat_id not in CONVERSATION_MEMORY:
            print(f"--- [MEMORY] Creating new memory for chat_id: {chat_id} ---")
            CONVERSATION_MEMORY[chat_id] = MemoryManager(max_turns=3)

        memory = CONVERSATION_MEMORY[chat_id]

        # send_telegram_message(chat_id, "Đã nhận yêu cầu. Tôi đang bắt đầu phân tích... 🤔")

        # Khởi tạo handler mới (phiên bản async)
        callback_handler = AsyncTelegramCallbackHandler(chat_id=chat_id)

        RUNNING_TASKS[chat_id] = asyncio.current_task()

        # ⚙️ Chạy agent có thể bị hủy giữa chừng
        async def run_agent_safe():
            """Bao bọc để có thể hủy an toàn trong khi agent chạy."""

            # Lấy các đoạn hội thoại trong bộ nhớ
            context = memory.get_recent_context()

            agent_task = asyncio.create_task(
                agent_executor.ainvoke(
                    {"input": user_text, "chat_history": context},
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
            reply = await asyncio.wait_for(run_agent_safe(), timeout=300)
        except asyncio.TimeoutError:
            print(f"--- [TIMEOUT] Chat ID {chat_id} quá 5 phút, tự động dừng ---")
            STOP_FLAGS[chat_id] = True
            send_telegram_message(chat_id, "⏰ Quá thời gian xử lý (5 phút), tôi đã dừng tiến trình này.")
            return
        except asyncio.CancelledError:
            print(f"--- [CANCELLED] Task for chat_id {chat_id} cancelled ---")
            # send_telegram_message(chat_id, "⚠️ Yêu cầu đã bị dừng.")
            raise
        
        # --- LƯU LẠI CUỘC TRÒ CHUYỆN VÀO BỘ NHỚ ---
        # memory.save_context({"input": user_text}, {"output": reply['output']})
        memory.add_user_message(user_text)
        memory.add_ai_message(reply["output"])

        # Gửi lại kết quả về Telegram
        send_telegram_message(chat_id, reply['output'])
        print(f"--- [FINISH] Background task for chat_id: {chat_id} ---")
    except Exception as e:
        # ... (phần xử lý lỗi giữ nguyên)
        print(f"!!! [ERROR] in background task for {chat_id}: {e}")
        send_telegram_message(chat_id, f"Đã có lỗi xảy ra trong quá trình xử lý: {e}")
    finally:
        ACTIVE_CHATS.discard(chat_id)
        RUNNING_TASKS.pop(chat_id, None)
        print(f"--- [UNLOCKED] Chat ID {chat_id} is now free. ---")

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
        elif "analyze" in tool_name:
            base = "📈 Đang phân tích cổ phiếu SEPA"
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

# ====== WEBHOOK ======
@app.post("/webhook")
async def telegram_webhook(request: Request, background_tasks: BackgroundTasks):
    data = await request.json()

    if "message" in data and "text" in data["message"]:
        # Lưu thông tin user từ message
        user_manager.save_user_info_from_message(data["message"])

        # --- THÊM BỘ LỌC TIN NHẮN CŨ ---
        message_time = datetime.fromtimestamp(data["message"]["date"])
        # Bỏ qua tất cả các tin nhắn cũ hơn 60 giây
        if datetime.now() - message_time > timedelta(seconds=60):
            print(f"--- [IGNORED] Stale message from {message_time}, ignoring. ---")
            return {"ok": "stale_message_ignored"}
        
        chat_id = data["message"]["chat"]["id"]
        user_text = data["message"]["text"]
        message_id = data["message"]["message_id"]

        # LUỒNG 1: Xử lý khi đang chờ nhập key
        if CONVERSATION_STATE.get(chat_id) == "waiting_for_key":
            api_key = user_text
            
            is_valid = await is_valid_api_key(api_key)
            
            if is_valid:
                user_manager.save_api_key(chat_id, api_key)
                
                if chat_id in USER_AGENTS:
                    del USER_AGENTS[chat_id]
                
                background_tasks.add_task(delete_telegram_message, chat_id, message_id)
                send_telegram_message(chat_id, "✅ Key đã được lưu thành công. Bạn có thể bắt đầu sử dụng bot.")
                CONVERSATION_STATE.pop(chat_id, None)
            else:
                send_telegram_message(chat_id, "❌ Lưu API key thất bại. Vui lòng kiểm tra key và thử lại.")
                
            return {"ok": "key_received_and_processed"}

        # LUỒNG 2: Xử lý các lệnh đặc biệt
        if user_text.strip().startswith("/"):
            # ---   /set_key ---
            if user_text.strip().lower() == "/set_key":
                send_telegram_message(chat_id, "Vui lòng trả lời tin nhắn này bằng Google API key của bạn.")
                CONVERSATION_STATE[chat_id] = "waiting_for_key"
                return {"ok": "waiting_for_key"}
            
            # ---  /start ---
            if user_text.strip().lower() == "/start":
                print(f"--- [COMMAND] /start received from chat_id: {chat_id}. Clearing memory. ---")
                # if chat_id in CONVERSATION_MEMORY:
                #     del CONVERSATION_MEMORY[chat_id] # Xóa lịch sử trò chuyện cũ
                if chat_id in CONVERSATION_MEMORY:
                    CONVERSATION_MEMORY[chat_id].clear()
                else:
                    CONVERSATION_MEMORY[chat_id] = MemoryManager(max_turns=3)

                welcome_message = (
                'Chào bạn! Tôi là trợ lý chứng khoán, tôi có thể giúp gì cho bạn?\n'
                'Tôi có thể giúp bạn **lọc cổ phiếu** theo phương pháp SEPA hoặc theo yêu cầu riêng và **tóm tắt tin tức 1 mã cổ phiếu** từ các trang như F319, Fireant.\n'
                'Tôi có thể gởi báo cáo tin tức định kỳ hằng ngày.\n'
                '**Ví dụ, bạn có thể hỏi:**\n'
                ' - Đọc tin mã VNM trên Fireant (hoặc F319)\n'
                ' - Lọc và phân tích cổ phiếu theo phương pháp SEPA\n'
                ' - Lọc các cổ phiếu có giá trên 50 và vol > 2 triệu\n\n'
                'Bấm `/help` để xem hướng dẫn lệnh\n'
                'Bạn cần tôi giúp gì hôm nay?'
                )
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

            # --- /get_news ---
            if user_text.strip().lower() == "/get_news":
                user_manager.update_user_report_flag(chat_id, True)
                send_telegram_message(chat_id, "✅ Đã đăng ký nhận tin tức định kỳ (07:00, 09:00, 11:00, 13:00, 15:00, 17:00).")
                return {"ok": "report_subscription_enabled"}

            # --- /stop_news ---
            if user_text.strip().lower() == "/stop_news":
                user_manager.update_user_report_flag(chat_id, False)
                send_telegram_message(chat_id, "🛑 Đã hủy đăng ký nhận tin tức định kỳ.")
                return {"ok": "report_subscription_disabled"}

            # --- /news_now ---
            if user_text.strip().lower() == "/news_now":
                msg_id = send_telegram_message(chat_id, "✅ Đợi xíu, sẽ gửi tin tức ngay lập tức.")
                await schedule.send_periodic_report([chat_id], False)
                # Xóa tin nhắn đợi xíu
                if msg_id:
                    delete_telegram_message(chat_id, msg_id)
                    
                return {"ok": "manual_report_sent"}

            # --- /scheduler_status ---
            if user_text.strip().lower() == "/scheduler_status":
                send_telegram_message(chat_id, f"Scheduler status: {schedule.REPORT_ACTIVE}")
                return {"ok": "scheduler_status_sent"}
            
            # --- /help ---
            if user_text.strip().lower() == "/help":
                help_message = (
                    "📘 *Hướng dẫn sử dụng:*\n"
                    "━━━━━━━━━━━━━━━━━\n"
                    "`/start` — Bắt đầu lại, xóa lịch sử trò chuyện cũ\n"
                    "`/set_key` — Thiết lập hoặc thay đổi Google API key\n"
                    "`/stop` hoặc stop hoặc dừng — Dừng tiến trình hiện tại\n"
                    "`/get_news` — Bắt đầu nhận tin tức định kỳ\n"
                    "`/stop_news` — Dừng nhận tin tức định kỳ\n"
                    "`/news_now` — Gửi tin tức ngay lập tức\n"
                    "`/help` — Hiển thị hướng dẫn\n"
                    "- Câu hỏi thông thường không cần dấu /\n"
                )
                send_telegram_message(chat_id, help_message)
                return {"ok": "help_handled"}

        # --- các tin nhắn chen ngang tác vụ đang làm ---
        if chat_id in ACTIVE_CHATS:
            send_telegram_message(chat_id, "Tôi đang xử lý yêu cầu trước đó của bạn, vui lòng đợi một lát... ⏳")
            return {"ok": "already_processing"}
        
        # --- các tin nhăn thông thường ---
        if not user_text.strip().startswith("/"):                       
            STOP_FLAGS.pop(chat_id, None)
            ACTIVE_CHATS.add(chat_id)
            background_tasks.add_task(run_agent_and_reply, chat_id, user_text)
        else:
            print(f"--- [INFO] Command message ({user_text}) ignored for agent run ---")  
    return {"ok": True}

# ==========================
# KHỞI CHẠY SERVER VÀ CHỐNG CRASH
# ==========================
if __name__ == "__main__":
    import signal
    import sys

    def handle_exit(sig, frame):
        print("🛑 Shutting down manually...")
        stop_ngrok_monitor()
        sys.exit(0)

    signal.signal(signal.SIGINT, handle_exit)  # Ctrl+C
    signal.signal(signal.SIGTERM, handle_exit)  # Khi shutdown server

    import uvicorn
    uvicorn.run("telegram:app", host="0.0.0.0", port=8000, reload=False)
