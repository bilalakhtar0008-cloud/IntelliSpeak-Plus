document.addEventListener("DOMContentLoaded", () => {
    fetchAccountInfo();
    fetchHistory();
});

// Modal Logic
function openAccountModal() { document.getElementById("account-modal").style.display = "flex"; }
function closeAccountModal() { document.getElementById("account-modal").style.display = "none"; }

// Fetch Account Info
async function fetchAccountInfo() {
    try {
        let res = await fetch('/get_account_info');
        let data = await res.json();
        document.getElementById('user-email').innerText = "Email: " + data.email;
        document.getElementById('last-login').innerText = "Login: " + data.last_login;
    } catch (e) { console.error("Error fetching account", e); }
}

// Update API Key
async function updateAPIKey() {
    let newKey = document.getElementById('api-key-input').value;
    if (!newKey) return alert("Please enter a key!");
    
    let res = await fetch('/update_api_key', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ api_key: newKey })
    });
    let data = await res.json();
    alert(data.message || "API Key updated!");
    if (data.status === "success") {
        document.getElementById('api-key-input').value = "";
    }
}

// Chat Logic

function appendMessage(sender, text) {
    let chatBox = document.getElementById('chat-box');
    let msgDiv = document.createElement("div");
    msgDiv.className = `msg ${sender}`;
    
    if (sender === 'user') {
        msgDiv.innerHTML = `<div class="text-bubble">${text}</div>`;
    } else {
        msgDiv.innerHTML = `<span class="icon">I+</span> <div class="text-bubble">${text}</div>`;
    }
    
    chatBox.appendChild(msgDiv);
    chatBox.scrollTop = chatBox.scrollHeight;
}


async function logoutApp() {
    if(confirm("Shut down IntelliSpeak?")) {
        await fetch('/logout');
        document.body.innerHTML = "<h1 style='color:#ececec; text-align:center; margin-top:40vh;'>System Offline</h1>";
    }
}

async function fetchHistory() {
    try {
        let res = await fetch('/get_history');
        let history = await res.json();
        let logDiv = document.getElementById('history-log');
        logDiv.innerHTML = "";
        
        history.slice(0, 10).forEach(session => {
            let div = document.createElement("div");
            div.className = "history-item";
            div.innerText = "💬 " + session.title;
            logDiv.appendChild(div);
        });
    } catch (e) { console.error("History fetch failed"); }
}

// Live Chat Polling Logic
let lastChatLength = 0;

setInterval(async () => {
    try {
        let res = await fetch('/get_live_chat');
        let chatLog = await res.json();
        
        // Agar naya message aaya hai tabhi update karo
        if (chatLog.length > lastChatLength) {
            let chatBox = document.getElementById('chat-box');
            chatBox.innerHTML = ""; // Clear old chat
            
            chatLog.forEach(msg => {
                let msgDiv = document.createElement("div");
                msgDiv.className = `msg ${msg.sender}`;
                
                if (msg.sender === 'user') {
                    msgDiv.innerHTML = `<div class="text-bubble">${msg.text}</div>`;
                } else {
                    msgDiv.innerHTML = `<span class="icon"><img src="../static/images/sparkle_icon.png" class="small-icon-img"></span> <div class="text-bubble">${msg.text}</div>`;
                }
                chatBox.appendChild(msgDiv);
            });
            
            chatBox.scrollTop = chatBox.scrollHeight;
            lastChatLength = chatLog.length; // Update tracker
        }
    } catch (e) {
        // Agar error aaye toh console mein log karo, lekin UI ko disturb mat karo
    }
}, 1500); // 1500ms = 1.5 seconds

// Security Modal Logic
function openSecurityModal() { document.getElementById("security-modal").style.display = "flex"; }
function closeSecurityModal() { document.getElementById("security-modal").style.display = "none"; }

function exportLogs() {
    alert("Firewall Audit Logs exported to Desktop as CSV.");
}

// Macro Triggers
async function triggerMacro(mode) {
    const commandText = mode === 'coding' 
        ? "Activate coding deep work mode" 
        : "Activate study deep work mode";

    try {
        await fetch('/process', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: commandText, mode: 'text' })
        });
    } catch (e) {
        alert("Failed to trigger macro: " + e);
    }
}
// Live System Stats Polling 
async function fetchSystemStats() {
    try {
        let res = await fetch('/system_stats');
        let stats = await res.json();
        document.getElementById('cpu-stat').innerText = `CPU: ${stats.cpu}%`;
        document.getElementById('ram-stat').innerText = `RAM: ${stats.ram}%`;
        document.getElementById('app-status').innerText = stats.status;
    } catch (e) {
        // Ignore transient fetch errors
    }
}