import sqlite3
from datetime import datetime
from typing import Optional, List, Dict
from datetime import datetime, timezone

class UserManager:
    """
    Quản lý thông tin người dùng trong database SQLite.
    """

    def __init__(self, db_path: str = "users.db"):
        self.db_path = db_path
        self._create_table()

    def _connect(self):
        return sqlite3.connect(self.db_path)

    def _create_table(self):
        """Tạo bảng users nếu chưa có."""
        with self._connect() as conn:
            conn.execute("""
            CREATE TABLE IF NOT EXISTS users (
                chat_id INTEGER PRIMARY KEY,
                username TEXT,
                name TEXT,                       -- 🔹 Họ tên (first + last)
                api_key TEXT,
                get_report INTEGER DEFAULT 1,
                plan TEXT DEFAULT 'free',
                subscribed_until TEXT,
                created_at TEXT
            )
        """)
            conn.commit()

    # =====================================================
    # 🟢 Thêm hoặc cập nhật user (từ message Telegram)
    # =====================================================

    def save_user_info_from_message(self, message: dict):
        """Lưu thông tin cơ bản của user Telegram (không ghi đè API key)."""
        user = message.get("from", {})
        chat = message.get("chat", {})
        chat_id = chat.get("id") or user.get("id")
        if not chat_id:
            return

        username = user.get("username")
        first_name = user.get("first_name") or ""
        last_name = user.get("last_name") or ""
        name = (first_name + " " + last_name).strip()
        created_at = datetime.now(timezone.utc).isoformat()

        with self._connect() as conn:
            cur = conn.execute("SELECT chat_id FROM users WHERE chat_id = ?", (chat_id,))
            exists = cur.fetchone()

            if exists:
                # Cập nhật nếu user đã tồn tại
                conn.execute("""
                    UPDATE users SET
                        username = COALESCE(?, username),
                        name = COALESCE(?, name)
                    WHERE chat_id = ?
                """, (username, name, chat_id))
            else:
                # Tạo mới user
                conn.execute("""
                    INSERT INTO users (chat_id, username, name, created_at, get_report)
                    VALUES (?, ?, ?, ?, 1)
                """, (chat_id, username, name, created_at))

            conn.commit()

        print(f"💾 Saved/updated user {chat_id}: {username or name or 'Unknown'}")

    # =====================================================
    # 🔑 Lưu API key
    # =====================================================
    def save_api_key(self, chat_id: int, api_key: str):
        with self._connect() as conn:
            conn.execute("""
                UPDATE users SET api_key = ? WHERE chat_id = ?
            """, (api_key, chat_id))
            conn.commit()
        print(f"✅ API key updated for chat_id={chat_id}")

    # =====================================================
    # 📬 Lấy API key của user
    # =====================================================
    def get_api_key(self, chat_id: int) -> Optional[str]:
        with self._connect() as conn:
            cur = conn.execute("SELECT api_key FROM users WHERE chat_id = ?", (chat_id,))
            row = cur.fetchone()
            return row[0] if row else None

    # =====================================================
    # 📢 Cập nhật trạng thái nhận báo cáo
    # =====================================================
    def update_user_report_flag(self, chat_id: int, enable: bool):
        with self._connect() as conn:
            conn.execute("""
                UPDATE users SET get_report = ? WHERE chat_id = ?
            """, (1 if enable else 0, chat_id))
            conn.commit()
        print(f"🔔 User {chat_id} get_report={'ON' if enable else 'OFF'}")

    # =====================================================
    # 📋 Lấy danh sách user có bật get_report = True
    # =====================================================
    def get_report_subscribers(self) -> List[int]:
        with self._connect() as conn:
            cur = conn.execute("SELECT chat_id FROM users WHERE get_report = 1")
            return [row[0] for row in cur.fetchall()]

    # =====================================================
    # 🔍 Lấy thông tin chi tiết user (dùng cho /whoami)
    # =====================================================
    def get_user_info(self, chat_id: int) -> Optional[Dict]:
        """Lấy thông tin chi tiết của 1 user theo chat_id."""
        with self._connect() as conn:
            cur = conn.execute("""
                SELECT chat_id, username, name, plan, subscribed_until, get_report, created_at
                FROM users
                WHERE chat_id = ?
            """, (chat_id,))
            row = cur.fetchone()

            if not row:
                return None

            return {
                "chat_id": row[0],
                "username": row[1],
                "name": row[2],
                "plan": row[3] or "free",
                "subscribed_until": row[4],
                "get_report": bool(row[5]),
                "created_at": row[6],
            }

    # =====================================================
    # 📋 Hiển thị toàn bộ danh sách user trong database
    # =====================================================
    def show_all_users(self):
        """In toàn bộ dữ liệu người dùng trong database (dành cho admin kiểm tra nhanh)."""
        with self._connect() as conn:
            cur = conn.execute("""
                SELECT chat_id, username, name, api_key, get_report, plan, subscribed_until, created_at
                FROM users
                ORDER BY created_at DESC
            """)
            rows = cur.fetchall()

            if not rows:
                print("📭 Database hiện chưa có người dùng nào.")
                return

            print("📋 DANH SÁCH NGƯỜI DÙNG TRONG DATABASE:")
            print("=============================================================")
            for r in rows:
                chat_id, username, name, api_key, get_report, plan, subscribed_until, created_at = r
                print(f"👤 Chat ID: {chat_id}")
                print(f"   Username: @{username or 'N/A'}")
                print(f"   Name: {name or '---'}")
                print(f"   API Key: {'Đã lưu' if api_key else 'Chưa có'}")
                print(f"   Báo cáo: {'✅' if get_report else '❌'}")
                print(f"   Gói: {plan or 'free'}")
                print(f"   Hết hạn: {subscribed_until or '---'}")
                print(f"   Tạo lúc: {created_at}")
                print("-------------------------------------------------------------")

 # =====================================================
    # ⚙️ Hàm quản trị: thêm / cập nhật / xóa user thủ công
    # =====================================================
    def manage_user(self, action: str, chat_id: int, **kwargs):
        """
        Quản trị dữ liệu người dùng thủ công.
        action: 'add', 'update', 'delete'
        kwargs:
            - username
            - name
            - api_key
            - get_report (True/False)
            - plan
            - subscribed_until
        """
        with self._connect() as conn:
            if action == "add":
                # Thêm mới user
                created_at = datetime.now(timezone.utc).isoformat()
                conn.execute("""
                    INSERT OR IGNORE INTO users (chat_id, username, name, api_key, get_report, plan, subscribed_until, created_at)
                    VALUES (?, ?, ?, ?, ?, ?, ?, ?)
                """, (
                    chat_id,
                    kwargs.get("username"),
                    kwargs.get("name"),
                    kwargs.get("api_key"),
                    1 if kwargs.get("get_report") else 0,
                    kwargs.get("plan", "free"),
                    kwargs.get("subscribed_until"),
                    created_at
                ))
                conn.commit()
                print(f"✅ Đã thêm user mới {chat_id}")

            elif action == "update":
                # Cập nhật user (chỉ cập nhật các trường có giá trị)
                fields = []
                values = []
                for key, value in kwargs.items():
                    fields.append(f"{key} = ?")
                    values.append(value)
                if not fields:
                    print("⚠️ Không có trường nào để cập nhật.")
                    return
                values.append(chat_id)
                sql = f"UPDATE users SET {', '.join(fields)} WHERE chat_id = ?"
                conn.execute(sql, values)
                conn.commit()
                print(f"🔄 Đã cập nhật thông tin user {chat_id}")

            elif action == "delete":
                conn.execute("DELETE FROM users WHERE chat_id = ?", (chat_id,))
                conn.commit()
                print(f"🗑️ Đã xóa user {chat_id}")

            else:
                print("❌ Hành động không hợp lệ. Sử dụng 'add', 'update' hoặc 'delete'.")

if __name__ == "__main__":
    user_manager = UserManager()
    

        # ➕ Thêm mới
    # user_manager.manage_user(
    #     "add",
    #     chat_id=123456,
    #     username="hungle",
    #     name="Hùng Lê",
    #     api_key="AIza...",
    #     get_report=True,
    #     plan="premium",
    #     subscribed_until="2025-12-31T23:59:59+00:00"
    # )

    # 🔄 Cập nhật
    # user_manager.manage_user(
    #     "update",
    #     chat_id=1344860847,
    #     get_report=True
    # )

    # 🗑️ Xóa
    # user_manager.manage_user("delete", chat_id=123456)
    user_manager.show_all_users()
    
