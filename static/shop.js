// Shopping Site JavaScript

// API Base URL
const API_BASE = '/api/shopping';

// State
let products = [];
let cart = { items: [], total: 0 };
let cartId = localStorage.getItem('cartId') || generateCartId();
let chatSessionId = localStorage.getItem('chatSessionId') || null;

// Initialize
document.addEventListener('DOMContentLoaded', () => {
    initializeApp();
});

function initializeApp() {
    loadProducts();
    setupEventListeners();
    loadCart();
}

// Generate unique cart ID
function generateCartId() {
    const id = 'cart_' + Date.now() + '_' + Math.random().toString(36).substr(2, 9);
    localStorage.setItem('cartId', id);
    return id;
}

// Setup Event Listeners
function setupEventListeners() {
    // Cart
    document.getElementById('cartBtn').addEventListener('click', toggleCart);
    document.getElementById('closeCartBtn').addEventListener('click', toggleCart);
    document.getElementById('cartOverlay').addEventListener('click', toggleCart);
    document.getElementById('checkoutBtn').addEventListener('click', openCheckout);

    // Checkout
    document.getElementById('closeCheckoutBtn').addEventListener('click', closeCheckout);
    document.getElementById('modalOverlay').addEventListener('click', closeCheckout);
    document.getElementById('checkoutForm').addEventListener('submit', handleCheckout);

    // Filters
    document.getElementById('searchInput').addEventListener('input', handleSearch);
    document.querySelectorAll('.filter-btn').forEach(btn => {
        btn.addEventListener('click', (e) => {
            document.querySelectorAll('.filter-btn').forEach(b => b.classList.remove('active'));
            e.target.classList.add('active');
            filterProducts(e.target.dataset.category);
        });
    });

    // Chat
    document.getElementById('chatButton').addEventListener('click', toggleChat);
    document.getElementById('closeChatBtn').addEventListener('click', toggleChat);
    document.getElementById('sendChatBtn').addEventListener('click', sendChatMessage);
    document.getElementById('chatInput').addEventListener('keypress', (e) => {
        if (e.key === 'Enter') {
            sendChatMessage();
        }
    });
}

// Load Products
async function loadProducts() {
    try {
        showLoading(true);
        const response = await fetch(`${API_BASE}/products`);
        if (!response.ok) throw new Error('Failed to load products');
        
        products = await response.json();
        displayProducts(products);
    } catch (error) {
        console.error('Error loading products:', error);
        showError('Failed to load products. Please refresh the page.');
    } finally {
        showLoading(false);
    }
}

// Display Products
function displayProducts(productsToShow) {
    const grid = document.getElementById('productsGrid');
    grid.innerHTML = '';

    if (productsToShow.length === 0) {
        grid.innerHTML = '<p style="text-align: center; grid-column: 1/-1; padding: 2rem;">No products found.</p>';
        return;
    }

    productsToShow.forEach(product => {
        const card = createProductCard(product);
        grid.appendChild(card);
    });
}

// Create Product Card
function createProductCard(product) {
    const card = document.createElement('div');
    card.className = 'product-card';
    
    const stars = '★'.repeat(Math.floor(product.rating)) + '☆'.repeat(5 - Math.floor(product.rating));
    
    card.innerHTML = `
        <div class="product-image">
            <i class="fas fa-box"></i>
        </div>
        <div class="product-info">
            <h3 class="product-name">${product.name}</h3>
            <p class="product-description">${product.description}</p>
            <div class="product-footer">
                <div>
                    <div class="product-price">$${product.price.toFixed(2)}</div>
                    <div class="product-rating">${stars} ${product.rating}</div>
                </div>
                <button class="add-to-cart-btn" onclick="addToCart('${product.id}')">
                    <i class="fas fa-cart-plus"></i> Add to Cart
                </button>
            </div>
        </div>
    `;
    
    return card;
}

// Search and Filter
function handleSearch(e) {
    const query = e.target.value.toLowerCase();
    const filtered = products.filter(p => 
        p.name.toLowerCase().includes(query) || 
        p.description.toLowerCase().includes(query) ||
        p.category.toLowerCase().includes(query)
    );
    displayProducts(filtered);
}

function filterProducts(category) {
    if (category === 'all') {
        displayProducts(products);
    } else {
        const filtered = products.filter(p => p.category === category);
        displayProducts(filtered);
    }
}

// Cart Functions
async function loadCart() {
    try {
        const response = await fetch(`${API_BASE}/cart/${cartId}`);
        if (!response.ok) throw new Error('Failed to load cart');
        
        cart = await response.json();
        updateCartUI();
    } catch (error) {
        console.error('Error loading cart:', error);
    }
}

async function addToCart(productId) {
    try {
        const response = await fetch(`${API_BASE}/cart/${cartId}/add`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ product_id: productId, quantity: 1 })
        });
        
        if (!response.ok) throw new Error('Failed to add to cart');
        
        cart = await response.json();
        updateCartUI();
        showNotification('Product added to cart!');
    } catch (error) {
        console.error('Error adding to cart:', error);
        showError('Failed to add product to cart.');
    }
}

async function removeFromCart(productId) {
    try {
        const response = await fetch(`${API_BASE}/cart/${cartId}/item/${productId}`, {
            method: 'DELETE'
        });
        
        if (!response.ok) throw new Error('Failed to remove from cart');
        
        cart = await response.json();
        updateCartUI();
    } catch (error) {
        console.error('Error removing from cart:', error);
        showError('Failed to remove product from cart.');
    }
}

function updateCartUI() {
    const count = cart.items.reduce((sum, item) => sum + item.quantity, 0);
    document.getElementById('cartCount').textContent = count;
    document.getElementById('cartCount').style.display = count > 0 ? 'flex' : 'none';
    
    const cartItems = document.getElementById('cartItems');
    const checkoutBtn = document.getElementById('checkoutBtn');
    
    if (cart.items.length === 0) {
        cartItems.innerHTML = `
            <div class="empty-cart">
                <i class="fas fa-shopping-cart"></i>
                <p>Your cart is empty</p>
            </div>
        `;
        checkoutBtn.disabled = true;
    } else {
        cartItems.innerHTML = cart.items.map(item => `
            <div class="cart-item">
                <div class="cart-item-image">
                    <i class="fas fa-box"></i>
                </div>
                <div class="cart-item-info">
                    <div class="cart-item-name">${item.product.name}</div>
                    <div class="cart-item-price">$${item.product.price.toFixed(2)}</div>
                    <div class="cart-item-quantity">
                        <button class="quantity-btn" onclick="updateQuantity('${item.product_id}', ${item.quantity - 1})">-</button>
                        <span>${item.quantity}</span>
                        <button class="quantity-btn" onclick="updateQuantity('${item.product_id}', ${item.quantity + 1})">+</button>
                    </div>
                </div>
                <button class="cart-item-remove" onclick="removeFromCart('${item.product_id}')">
                    <i class="fas fa-trash"></i>
                </button>
            </div>
        `).join('');
        checkoutBtn.disabled = false;
    }
    
    document.getElementById('cartTotal').textContent = `$${cart.total.toFixed(2)}`;
}

async function updateQuantity(productId, newQuantity) {
    if (newQuantity <= 0) {
        removeFromCart(productId);
        return;
    }
    
    try {
        const response = await fetch(`${API_BASE}/cart/${cartId}/add`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ product_id: productId, quantity: newQuantity })
        });
        
        if (!response.ok) throw new Error('Failed to update quantity');
        
        cart = await response.json();
        updateCartUI();
    } catch (error) {
        console.error('Error updating quantity:', error);
    }
}

function toggleCart() {
    const sidebar = document.getElementById('cartSidebar');
    const overlay = document.getElementById('cartOverlay');
    
    sidebar.classList.toggle('open');
    overlay.classList.toggle('show');
}

// Checkout
function openCheckout() {
    if (cart.items.length === 0) return;
    
    const modal = document.getElementById('checkoutModal');
    const overlay = document.getElementById('modalOverlay');
    const checkoutItems = document.getElementById('checkoutItems');
    
    checkoutItems.innerHTML = cart.items.map(item => `
        <div style="display: flex; justify-content: space-between; padding: 0.5rem 0; border-bottom: 1px solid var(--border-color);">
            <span>${item.product.name} x${item.quantity}</span>
            <span>$${(item.product.price * item.quantity).toFixed(2)}</span>
        </div>
    `).join('');
    
    document.getElementById('checkoutTotal').textContent = `$${cart.total.toFixed(2)}`;
    
    modal.classList.add('open');
    overlay.classList.add('show');
}

function closeCheckout() {
    const modal = document.getElementById('checkoutModal');
    const overlay = document.getElementById('modalOverlay');
    
    modal.classList.remove('open');
    overlay.classList.remove('show');
}

async function handleCheckout(e) {
    e.preventDefault();
    
    const formData = new FormData(e.target);
    const orderData = {
        items: cart.items.map(item => ({
            product_id: item.product_id,
            product_name: item.product.name,
            quantity: item.quantity,
            price: item.product.price
        })),
        shipping_address: {
            name: formData.get('name'),
            street: formData.get('street'),
            city: formData.get('city'),
            state: formData.get('state'),
            zip_code: formData.get('zip'),
            country: formData.get('country')
        },
        email: formData.get('email'),
        payment_method: 'credit_card'
    };
    
    try {
        const response = await fetch(`${API_BASE}/orders`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify(orderData)
        });
        
        if (!response.ok) throw new Error('Failed to place order');
        
        const order = await response.json();
        showOrderConfirmation(order);
        closeCheckout();
        toggleCart();
        
        // Clear cart
        cart = { items: [], total: 0 };
        updateCartUI();
    } catch (error) {
        console.error('Error placing order:', error);
        showError('Failed to place order. Please try again.');
    }
}

function showOrderConfirmation(order) {
    const confirmation = document.getElementById('orderConfirmation');
    const details = document.getElementById('orderDetails');
    
    details.innerHTML = `
        <p><strong>Order ID:</strong> ${order.order_id}</p>
        <p><strong>Status:</strong> ${order.status}</p>
        <p><strong>Total:</strong> $${order.total.toFixed(2)}</p>
        ${order.tracking_number ? `<p><strong>Tracking:</strong> ${order.tracking_number}</p>` : ''}
        ${order.estimated_delivery ? `<p><strong>Estimated Delivery:</strong> ${order.estimated_delivery}</p>` : ''}
    `;
    
    confirmation.style.display = 'block';
}

function closeOrderConfirmation() {
    document.getElementById('orderConfirmation').style.display = 'none';
}

// Chat Functions
function toggleChat() {
    const window = document.getElementById('chatWindow');
    window.classList.toggle('open');
}

function openChat() {
    const window = document.getElementById('chatWindow');
    window.classList.add('open');
    document.getElementById('chatInput').focus();
}

async function sendChatMessage() {
    const input = document.getElementById('chatInput');
    const message = input.value.trim();
    
    if (!message) return;
    
    // Add user message to chat
    addChatMessage(message, 'user');
    input.value = '';
    
    // Show typing indicator
    const typingId = addChatMessage('Typing...', 'bot');
    
    try {
        const response = await fetch(`${API_BASE}/customer-service/chat`, {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({
                message: message,
                session_id: chatSessionId
            })
        });
        
        if (!response.ok) throw new Error('Failed to send message');
        
        const data = await response.json();
        
        // Save session ID
        if (data.session_id) {
            chatSessionId = data.session_id;
            localStorage.setItem('chatSessionId', chatSessionId);
        }
        
        // Remove typing indicator
        removeChatMessage(typingId);
        
        // Add bot response
        addChatMessage(data.response, 'bot');
        
        // Show products if any
        if (data.products && data.products.length > 0) {
            showProductsInChat(data.products);
        }
        
        // Update badge if there's an error
        if (data.error) {
            document.getElementById('chatBadge').style.display = 'flex';
        }
    } catch (error) {
        console.error('Error sending chat message:', error);
        removeChatMessage(typingId);
        addChatMessage('I apologize, but I encountered an error. Please try again.', 'bot');
    }
}

function addChatMessage(text, type) {
    const messages = document.getElementById('chatMessages');
    const messageDiv = document.createElement('div');
    const messageId = 'msg_' + Date.now();
    messageDiv.id = messageId;
    messageDiv.className = `message ${type}-message`;
    
    messageDiv.innerHTML = `
        <div class="message-content">
            <p>${text}</p>
        </div>
    `;
    
    messages.appendChild(messageDiv);
    messages.scrollTop = messages.scrollHeight;
    
    return messageId;
}

function removeChatMessage(messageId) {
    const message = document.getElementById(messageId);
    if (message) {
        message.remove();
    }
}

function showProductsInChat(products) {
    const messages = document.getElementById('chatMessages');
    const productsDiv = document.createElement('div');
    productsDiv.className = 'message bot-message';
    
    productsDiv.innerHTML = `
        <div class="message-content">
            <p><strong>Here are some products that might interest you:</strong></p>
            ${products.slice(0, 3).map(p => `
                <div style="margin-top: 0.5rem; padding: 0.5rem; background: rgba(0,0,0,0.05); border-radius: 0.5rem;">
                    <strong>${p.name}</strong> - $${p.price.toFixed(2)}<br>
                    <small>${p.description.substring(0, 100)}...</small>
                </div>
            `).join('')}
        </div>
    `;
    
    messages.appendChild(productsDiv);
    messages.scrollTop = messages.scrollHeight;
}

// Utility Functions
function showLoading(show) {
    document.getElementById('loadingState').style.display = show ? 'block' : 'none';
}

function showError(message) {
    alert(message); // In production, use a better notification system
}

function showNotification(message) {
    // Simple notification (can be enhanced with a toast library)
    const notification = document.createElement('div');
    notification.style.cssText = `
        position: fixed;
        top: 20px;
        right: 20px;
        background: var(--success-color);
        color: white;
        padding: 1rem 1.5rem;
        border-radius: 0.5rem;
        box-shadow: var(--shadow-lg);
        z-index: 10000;
        animation: slideIn 0.3s ease;
    `;
    notification.textContent = message;
    document.body.appendChild(notification);
    
    setTimeout(() => {
        notification.style.animation = 'slideOut 0.3s ease';
        setTimeout(() => notification.remove(), 300);
    }, 3000);
}

// Add CSS animations for notifications
const style = document.createElement('style');
style.textContent = `
    @keyframes slideIn {
        from {
            transform: translateX(100%);
            opacity: 0;
        }
        to {
            transform: translateX(0);
            opacity: 1;
        }
    }
    @keyframes slideOut {
        from {
            transform: translateX(0);
            opacity: 1;
        }
        to {
            transform: translateX(100%);
            opacity: 0;
        }
    }
`;
document.head.appendChild(style);

