// Floating Construction Assistant Widget Logic
document.addEventListener('DOMContentLoaded', function () {
    const toggleBtn = document.getElementById('chatToggleBtn');
    const chatWindow = document.getElementById('chatWidgetWindow');
    const closeBtn = document.getElementById('chatCloseBtn');
    const chatForm = document.getElementById('chatWidgetForm');
    const chatInput = document.getElementById('chatWidgetInput');
    const messagesBox = document.getElementById('chatWidgetMessages');
    const chipsContainer = document.getElementById('chatWidgetChips');

    if (!toggleBtn || !chatWindow) return;

    // Toggle Chat Window
    toggleBtn.addEventListener('click', function () {
        const isVisible = chatWindow.style.display === 'flex';
        chatWindow.style.display = isVisible ? 'none' : 'flex';
        if (!isVisible && chatInput) {
            chatInput.focus();
        }
    });

    closeBtn.addEventListener('click', function () {
        chatWindow.style.display = 'none';
    });

    // Send Message
    function sendMessage(text) {
        if (!text || !text.trim()) return;

        // Render user message bubble
        appendBubble(text, 'user');
        chatInput.value = '';

        // Show typing indicator
        const typingId = appendBubble("🔍 Querying construction database...", 'bot', true);

        // API Call
        fetch('/chatbot/ask', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'X-Requested-With': 'XMLHttpRequest'
            },
            body: JSON.stringify({ message: text })
        })
        .then(response => response.json().then(data => ({ ok: response.ok, data })))
        .then(({ ok, data }) => {
            // Remove typing indicator
            const typingElem = document.getElementById(typingId);
            if (typingElem) typingElem.remove();

            if (!ok || !data.reply) {
                appendBubble("⚠️ " + (data.error || "Unable to get a response from the assistant."), 'bot');
                return;
            }

            // Render Bot Reply
            appendBubble(data.reply, 'bot');

            // Render follow-up chips
            renderChips(data.chips || []);
        })
        .catch(err => {
            const typingElem = document.getElementById(typingId);
            if (typingElem) typingElem.remove();
            appendBubble("⚠️ An error occurred while communicating with the assistant. Please try again.", 'bot');
        });
    }

    if (chatForm) {
        chatForm.addEventListener('submit', function (e) {
            e.preventDefault();
            sendMessage(chatInput.value);
        });
    }

    function appendBubble(content, sender, isTemporary = false) {
        const bubble = document.createElement('div');
        bubble.className = `chat-bubble ${sender}`;
        const bubbleId = 'msg-' + Date.now() + '-' + Math.random().toString(36).substring(2, 6);
        bubble.id = bubbleId;

        // Format Markdown-like syntax for line breaks and bold
        let formatted = escapeHtml(content)
            .replace(/\*\*(.*?)\*\*/g, '<strong>$1</strong>')
            .replace(/\*(.*?)\*/g, '<em>$1</em>')
            .replace(/`(.*?)`/g, '<code class="bg-light px-1 rounded">$1</code>')
            .replace(/\n/g, '<br>');

        bubble.innerHTML = formatted;
        messagesBox.appendChild(bubble);
        messagesBox.scrollTop = messagesBox.scrollHeight;
        return bubbleId;
    }

    function renderChips(chips) {
        if (!chipsContainer) return;
        chipsContainer.innerHTML = '';
        chips.forEach(chipText => {
            const btn = document.createElement('button');
            btn.type = 'button';
            btn.className = 'chip-btn';
            btn.textContent = chipText;
            btn.addEventListener('click', function () {
                sendMessage(chipText);
            });
            chipsContainer.appendChild(btn);
        });
    }

    function escapeHtml(str) {
        return str
            .replace(/&/g, "&amp;")
            .replace(/</g, "&lt;")
            .replace(/>/g, "&gt;")
            .replace(/"/g, "&quot;")
            .replace(/'/g, "&#039;");
    }

    // Attach click listener for any initial chips
    document.querySelectorAll('.init-chip').forEach(function (btn) {
        btn.addEventListener('click', function () {
            sendMessage(btn.getAttribute('data-query'));
        });
    });
});
