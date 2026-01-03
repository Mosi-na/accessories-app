document.addEventListener('DOMContentLoaded', () => {
    const chatToggle = document.getElementById('chat-toggle');
    const chatBox = document.getElementById('chat-box');
    const closeChat = document.querySelector('.close-chat');
    const sendBtn = document.getElementById('send-btn');
    const chatInput = document.getElementById('chat-input');
    const messagesContainer = document.getElementById('chat-messages');

    // Toggle Chat
    chatToggle.addEventListener('click', () => {
        chatBox.classList.toggle('open');
        if (chatBox.classList.contains('open')) {
            chatInput.focus();
        }
    });

    closeChat.addEventListener('click', () => {
        chatBox.classList.remove('open');
    });

    // Send Message
    async function sendMessage() {
        const text = chatInput.value.trim();
        if (!text) return;

        appendMessage(text, 'user');
        chatInput.value = '';

        // Add loading
        const loadingDiv = document.createElement('div');
        loadingDiv.className = 'msg assistant';
        loadingDiv.textContent = '...';
        messagesContainer.appendChild(loadingDiv);
        scrollToBottom();

        try {
            const response = await fetch('/chat', {
                method: 'POST',
                headers: { 'Content-Type': 'application/json' },
                body: JSON.stringify({ message: text, user_id: 'web_user' })
            });
            const data = await response.json();

            // Remove loading
            messagesContainer.removeChild(loadingDiv);

            // Add response
            appendMessage(data.text, 'assistant');

            // Handle UI signals
            if (data.ui === 'carousel' && data.data.products) {
                appendCarousel(data.data.products);
            }
            // Handle Cart
            if (data.ui === 'cart_toast') {
                // Ideally update cart count on UI
                console.log("Item added to cart");
            }

        } catch (error) {
            console.error(error);
            loadingDiv.textContent = 'Error connecting to stylist.';
        }
    }

    sendBtn.addEventListener('click', sendMessage);
    chatInput.addEventListener('keypress', (e) => {
        if (e.key === 'Enter') sendMessage();
    });

    function appendMessage(text, role) {
        const div = document.createElement('div');
        div.className = `msg ${role}`;
        // Basic formatting
        let html = text.replace(/\*\*(.*?)\*\*/g, '<b>$1</b>');
        html = html.replace(/\n/g, '<br>');
        div.innerHTML = html;
        messagesContainer.appendChild(div);
        scrollToBottom();
    }

    function appendCarousel(products) {
        const wrapper = document.createElement('div');
        wrapper.className = 'chat-carousel';

        products.forEach(p => {
            const card = document.createElement('div');
            card.className = 'chat-product-card';
            card.innerHTML = `
                <img src="${p.image}" style="width:100%; height:120px; object-fit:cover; border-radius:4px; margin-bottom:5px;">
                <div class="chat-product-title">${p.name}</div>
                <div style="font-size:0.7rem; color:#666;">${p.brand}</div>
                <div class="chat-product-price">$${p.price}</div>
                <button class="chat-add-btn" onclick="addToCart('${p.id}')">Add to Cart</button>
            `;
            wrapper.appendChild(card);
        });

        const container = document.createElement('div');
        container.className = 'msg assistant';
        container.style.background = 'transparent';
        container.style.padding = '0';
        container.style.boxShadow = 'none';
        container.appendChild(wrapper);

        messagesContainer.appendChild(container);
        scrollToBottom();
    }

    function scrollToBottom() {
        messagesContainer.scrollTop = messagesContainer.scrollHeight;
    }
});

// exposed to window for inline calls
window.addToCart = function (productId) {
    // Hidden execution to trigger agent cart logic
    const input = document.getElementById('chat-input');
    // We cheat a bit and send a message. In real app, call API directly.
    // Finding name to send natural language command
    fetch('/chat', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ message: "Add this product to cart", user_id: 'web_user' })
    }).then(res => res.json()).then(data => {
        // Just show the confirmation
        const messages = document.getElementById('chat-messages');
        const div = document.createElement('div');
        div.className = 'msg assistant';
        div.textContent = "Added to cart! 🛒";
        messages.appendChild(div);
        messages.scrollTop = messages.scrollHeight;
    });
};
