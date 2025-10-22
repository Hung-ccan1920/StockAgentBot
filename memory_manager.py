from collections import deque
import re

class MemoryManager:
    """Quản lý hội thoại cho từng user."""

    def __init__(self, max_turns: int = 3):
        # Giữ tối đa 3 cặp (user, ai)
        self.chat_history = deque(maxlen=max_turns)
        self.stocks = set()

    def add_user_message(self, text: str):
        """Thêm tin nhắn user và cập nhật danh sách cổ phiếu."""
        self.chat_history.append({"role": "user", "content": text})
        # self._extract_stocks(text)

    def add_ai_message(self, text: str):
        """Thêm phản hồi AI vào lịch sử."""
        self.chat_history.append({"role": "ai", "content": text})

    def get_recent_context(self) -> str:
        """Ghép hội thoại gần nhất thành 1 đoạn để gửi lại AI."""
        context = "\n".join(f"{m['role']}: {m['content']}" for m in self.chat_history)
        return context.strip()

    def clear(self):
        """Xóa toàn bộ lịch sử."""
        self.chat_history.clear()
        self.stocks.clear()

    # def _extract_stocks(self, text: str):
    #     """Tự động nhận diện mã cổ phiếu (VD: VNM, FPT, HPG...)."""
    #     codes = re.findall(r"\b[A-Z]{3,5}\b", text.upper())
    #     for code in codes:
    #         if 2 < len(code) <= 5:  # tránh chữ ngẫu nhiên
    #             self.stocks.add(code)

    # def get_stocks(self):
    #     """Trả về danh sách cổ phiếu đã xuất hiện."""
    #     return list(self.stocks)
