class ChatApp {
    constructor() {
        this.sessionId = null;
        this.isLoading = false;
        this.currentAssistantBubble = null;
        this.eventSource = null;

        this.initElements();
        this.initEventListeners();
        this.loadSessions();
    }

    initElements() {
        this.chatContainer = document.getElementById('chatContainer');
        this.chatMessages = document.getElementById('chatMessages');
        this.messageInput = document.getElementById('messageInput');
        this.sendBtn = document.getElementById('sendBtn');
        this.clearBtn = document.getElementById('clearBtn');
        this.refreshBtn = document.getElementById('refreshBtn');
        this.quickQuestions = document.getElementById('quickQuestions');
        this.typingIndicator = document.getElementById('typingIndicator');
        this.sidebar = document.getElementById('sidebar');
        this.sessionList = document.getElementById('sessionList');
        this.toggleSidebarBtn = document.getElementById('toggleSidebarBtn');
        this.loginForm = document.getElementById('loginForm');
    }

    initEventListeners() {
        this.sendBtn.addEventListener('click', () => this.sendMessage());

        this.messageInput.addEventListener('keydown', (e) => {
            if (e.key === 'Enter' && !e.shiftKey) {
                e.preventDefault();
                this.sendMessage();
            }
        });

        this.messageInput.addEventListener('input', () => {
            this.autoResize();
        });

        this.clearBtn.addEventListener('click', () => this.clearChat());
        this.refreshBtn.addEventListener('click', () => this.refreshChat());

        if (this.toggleSidebarBtn) {
            this.toggleSidebarBtn.addEventListener('click', () => {
                this.sidebar.classList.toggle('open');
            });
        }

        if (this.quickQuestions) {
            this.quickQuestions.querySelectorAll('.quick-btn').forEach(btn => {
                btn.addEventListener('click', () => {
                    const query = btn.getAttribute('data-query');
                    this.messageInput.value = query;
                    this.sendMessage();
                });
            });
        }

        if (this.loginForm) {
            this.loginForm.querySelector('button')?.addEventListener('click', () => this.handleLogin());
        }
    }

    autoResize() {
        this.messageInput.style.height = 'auto';
        this.messageInput.style.height = Math.min(this.messageInput.scrollHeight, 120) + 'px';
    }

    showTyping() {
        this.typingIndicator.style.display = 'flex';
    }

    hideTyping() {
        this.typingIndicator.style.display = 'none';
    }

    getCurrentTime() {
        const now = new Date();
        return now.toLocaleTimeString('zh-CN', { hour: '2-digit', minute: '2-digit' });
    }

    addMessage(role, content, time = null) {
        const messageDiv = document.createElement('div');
        messageDiv.className = `message ${role}`;

        const avatarSvg = role === 'assistant'
            ? `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                 <path d="M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C17.52 22 22 17.52 22 12C22 6.48 17.52 2 12 2ZM12 5C13.66 5 15 6.34 15 8C15 9.66 13.66 11 12 11C10.34 11 9 9.66 9 8C9 6.34 10.34 5 12 5ZM12 19.2C9.5 19.2 7.29 17.92 6 15.98C6.03 13.99 10 12.9 12 12.9C13.99 12.9 17.97 13.99 18 15.98C16.71 17.92 14.5 19.2 12 19.2Z" fill="currentColor"/>
               </svg>`
            : `<svg viewBox="0 0 24 24" fill="none" xmlns="http://www.w3.org/2000/svg">
                 <path d="M12 12C14.21 12 16 10.21 16 8C16 5.79 14.21 4 12 4C9.79 4 8 5.79 8 8C8 10.21 9.79 12 12 12ZM12 14C9.33 14 4 15.34 4 18V19H20V18C20 15.34 14.67 14 12 14Z" fill="currentColor"/>
               </svg>`;

        const contentHtml = role === 'assistant'
            ? `<div class="markdown-body">${this.renderMarkdown(content)}</div>`
            : `<p>${this.escapeHtml(content)}</p>`;

        messageDiv.innerHTML = `
            <div class="message-avatar">${avatarSvg}</div>
            <div class="message-content">${contentHtml}</div>
            <div class="message-time">${time || this.getCurrentTime()}</div>
        `;

        this.chatMessages.appendChild(messageDiv);
        this.scrollToBottom();
        return messageDiv;
    }

    renderMarkdown(text) {
        if (typeof marked !== 'undefined') {
            try {
                const raw = marked.parse(text);
                return raw;
            } catch (e) {
                console.error('Markdown parse error:', e);
            }
        }
        return this.escapeHtml(text);
    }

    escapeHtml(text) {
        const div = document.createElement('div');
        div.textContent = text;
        return div.innerHTML;
    }

    scrollToBottom() {
        this.chatMessages.scrollTop = this.chatMessages.scrollHeight;
    }

    async sendMessage() {
        const message = this.messageInput.value.trim();

        if (!message || this.isLoading) {
            return;
        }

        this.isLoading = true;
        this.sendBtn.disabled = true;

        this.addMessage('user', message);

        this.messageInput.value = '';
        this.autoResize();

        // 创建空的助手消息气泡
        this.currentAssistantBubble = this.addMessage('assistant', '');

        this.showTyping();

        try {
            // 使用 fetch + ReadableStream 消费 SSE 流
            const response = await fetch('/api/v1/chat/stream', {
                method: 'POST',
                headers: {
                    'Content-Type': 'application/json'
                },
                body: JSON.stringify({
                    query: message,
                    session_id: this.sessionId,
                    streaming: true
                })
            });

            if (!response.ok) {
                throw new Error('请求失败');
            }

            const reader = response.body.getReader();
            const decoder = new TextDecoder();
            let buffer = '';
            let fullContent = '';

            while (true) {
                const { done, value } = await reader.read();
                if (done) break;

                buffer += decoder.decode(value, { stream: true });
                const lines = buffer.split('\n');
                buffer = lines.pop() || '';

                for (const line of lines) {
                    if (line.startsWith('data: ')) {
                        const chunk = line.slice(6);
                        fullContent += chunk;
                        this.updateAssistantBubble(fullContent);
                    }
                }
            }

            // 处理剩余 buffer
            if (buffer.startsWith('data: ')) {
                const chunk = buffer.slice(6);
                fullContent += chunk;
                this.updateAssistantBubble(fullContent);
            }

            this.currentAssistantBubble = null;

        } catch (error) {
            console.error('发送消息失败:', error);
            this.updateAssistantBubble('抱歉，发生了错误，请稍后重试。');
        } finally {
            this.hideTyping();
            this.isLoading = false;
            this.sendBtn.disabled = false;
            this.loadSessions();
        }
    }

    updateAssistantBubble(content) {
        if (this.currentAssistantBubble) {
            const contentDiv = this.currentAssistantBubble.querySelector('.message-content');
            contentDiv.innerHTML = `<div class="markdown-body">${this.renderMarkdown(content)}<span class="typing-cursor">|</span></div>`;
            this.scrollToBottom();
        }
    }

    async loadSessions() {
        try {
            const response = await fetch('/api/v1/sessions');
            if (!response.ok) return;
            const data = await response.json();
            const sessions = data.sessions || [];

            if (this.sessionList) {
                this.sessionList.innerHTML = sessions.map(s => `
                    <div class="session-item" data-id="${s.session_id}">
                        <div class="session-title">${s.session_id.substring(0, 8)}...</div>
                        <div class="session-count">${s.history_count} 条消息</div>
                    </div>
                `).join('');

                this.sessionList.querySelectorAll('.session-item').forEach(item => {
                    item.addEventListener('click', () => {
                        const sid = item.getAttribute('data-id');
                        this.loadSessionMessages(sid);
                    });
                });
            }
        } catch (error) {
            console.error('加载会话列表失败:', error);
        }
    }

    async loadSessionMessages(sessionId) {
        try {
            const response = await fetch(`/api/v1/sessions/${sessionId}/messages`);
            if (!response.ok) return;

            const data = await response.json();
            const messages = data.messages || [];

            this.sessionId = sessionId;
            this.chatMessages.innerHTML = `
                <div class="message assistant">
                    <div class="message-avatar">
                        <svg viewBox="0 0 24 24" fill="none"><path d="M12 2C6.48 2 2 6.48 2 12C2 17.52 6.48 22 12 22C17.52 22 22 17.52 22 12C22 6.48 17.52 2 12 2ZM12 5C13.66 5 15 6.34 15 8C15 9.66 13.66 11 12 11C10.34 11 9 9.66 9 8C9 6.34 10.34 5 12 5ZM12 19.2C9.5 19.2 7.29 17.92 6 15.98C6.03 13.99 10 12.9 12 12.9C13.99 12.9 17.97 13.99 18 15.98C16.71 17.92 14.5 19.2 12 19.2Z" fill="currentColor"/></svg>
                    </div>
                    <div class="message-content"><p>已加载历史会话</p></div>
                    <div class="message-time">${this.getCurrentTime()}</div>
                </div>
            `;

            messages.forEach(msg => {
                this.addMessage(msg.role, msg.content, msg.created_at);
            });
        } catch (error) {
            console.error('加载会话消息失败:', error);
        }
    }

    async clearChat() {
        if (!this.sessionId) return;
        try {
            await fetch(`/api/sessions/${this.sessionId}/clear`, { method: 'POST' });
            this.chatMessages.innerHTML = '';
            this.addMessage('assistant', '对话已清空。请问有什么可以帮您的？');
        } catch (error) {
            console.error('清空对话失败:', error);
        }
    }

    refreshChat() {
        this.sessionId = null;
        this.chatMessages.innerHTML = '';
        this.addMessage('assistant', '您好！欢迎使用智能客服系统。请问有什么可以帮您的？');
    }

    async handleLogin() {
        const username = document.getElementById('loginUsername')?.value;
        const password = document.getElementById('loginPassword')?.value;
        if (!username || !password) return;

        try {
            const response = await fetch('/api/v1/auth/login', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ username, password })
            });
            const data = await response.json();
            if (response.ok) {
                localStorage.setItem('token', data.data?.access_token || '');
                document.getElementById('loginForm').style.display = 'none';
            }
        } catch (error) {
            console.error('登录失败:', error);
        }
    }
}

document.addEventListener('DOMContentLoaded', () => {
    new ChatApp();
});
