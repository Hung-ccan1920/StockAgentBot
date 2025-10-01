document.addEventListener("DOMContentLoaded", () => {
    const chatForm = document.getElementById("chat-form");
    const userInput = document.getElementById("user-input");
    const chatBox = document.getElementById("chat-box");

    chatForm.addEventListener("submit", async (e) => {
        e.preventDefault();
        const userMessage = userInput.value.trim();

        if (!userMessage) return;

        // 1. Hiển thị tin nhắn của người dùng
        appendMessage(userMessage, "user");
        userInput.value = "";

        // 2. Hiển thị chỉ báo "đang gõ"
        const typingIndicator = showTypingIndicator();

        try {
            // 3. Gửi yêu cầu đến server
            const response = await fetch("/chat", {
                method: "POST",
                headers: {
                    "Content-Type": "application/json",
                },
                body: JSON.stringify({ message: userMessage }),
            });

            if (!response.ok) {
                throw new Error(`HTTP error! status: ${response.status}`);
            }

            const data = await response.json();

            // 4. Xóa chỉ báo và hiển thị câu trả lời của bot
            removeTypingIndicator(typingIndicator);

            if (data.reply) {
                appendTypedMessage(data.reply, "bot");
            } else if (data.error) {
                appendTypedMessage(`Đã có lỗi xảy ra: ${data.error}`, "bot");
            }

        } catch (error) {
            console.error("Fetch error:", error);
            removeTypingIndicator(typingIndicator);
            appendTypedMessage("Rất tiếc, đã có lỗi kết nối đến server. Vui lòng thử lại.", "bot");
        }
    });

    function appendMessage(message, sender) {
        const messageDiv = document.createElement("div");
        messageDiv.classList.add("message", `${sender}-message`);
        messageDiv.textContent = message;
        chatBox.appendChild(messageDiv);
        scrollToBottom();
    }

    function showTypingIndicator() {
        const messageDiv = document.createElement("div");
        messageDiv.classList.add("message", "bot-message");
        messageDiv.innerHTML = `
            <div class="typing-indicator">
                <span></span>
                <span></span>
                <span></span>
            </div>
        `;
        chatBox.appendChild(messageDiv);
        scrollToBottom();
        return messageDiv;
    }

    function removeTypingIndicator(indicatorElement) {
        chatBox.removeChild(indicatorElement);
    }

    function appendTypedMessage(text, sender) {
        const messageDiv = document.createElement("div");
        messageDiv.classList.add("message", `${sender}-message`);
        chatBox.appendChild(messageDiv);

        let i = 0;
        const speed = 0.001; // Bạn có thể điều chỉnh tốc độ ở đây

        function typeWriter() {
            if (i < text.length) {
                // --- LOGIC CẢI TIẾN NẰM Ở ĐÂY ---

                // 1. Kiểm tra xem người dùng có đang ở cuối cuộc trò chuyện không
                //    Chúng ta thực hiện việc này TRƯỚC KHI thêm ký tự mới.
                //    Thêm một khoảng nhỏ (10px) để chắc chắn hơn.
                const isUserAtBottom = chatBox.scrollHeight - chatBox.clientHeight <= chatBox.scrollTop + 10;

                // 2. Thêm ký tự mới vào tin nhắn
                messageDiv.textContent += text.charAt(i);
                i++;

                // 3. CHỈ cuộn xuống nếu trước đó người dùng đã ở dưới cùng
                if (isUserAtBottom) {
                    scrollToBottom();
                }

                // --- KẾT THÚC CẢI TIẾN ---

                setTimeout(typeWriter, speed);
            }
        }
        typeWriter();
    }

    function scrollToBottom() {
        chatBox.scrollTop = chatBox.scrollHeight;
    }
});