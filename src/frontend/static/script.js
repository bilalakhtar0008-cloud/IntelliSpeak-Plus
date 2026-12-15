// ==========================================
// 1. 3D REACTIVE NEURAL PARTICLE ORB ENGINE
// ==========================================
let orbState = "idle"; // "idle" | "thinking" | "speaking"

function setOrbState(state, statusLabel) {
    orbState = state;
    const badge = document.getElementById("orb-state-badge");
    const statusText = document.getElementById("orb-status-text");
    const coreLogo = document.getElementById("core-logo");

    badge.className = "state-badge";
    if (coreLogo) coreLogo.className = "core-logo-img";

    if (state === "thinking") {
        badge.classList.add("thinking");
        if (coreLogo) coreLogo.classList.add("thinking");
        badge.innerText = "PROCESSING // NEURAL ROUTING";
        statusText.innerText = statusLabel || "Analyzing Directive...";
    } else if (state === "speaking") {
        badge.classList.add("speaking");
        if (coreLogo) coreLogo.classList.add("speaking");
        badge.innerText = "TRANSMITTING // RESPONSE READY";
        statusText.innerText = statusLabel || "Delivering Output...";
    } else {
        badge.innerText = 'STANDBY // SAY "HEY SYSTEM"';
        statusText.innerText = statusLabel || "Neural Core Online & Listening";
    }
}

function initNeuralOrb() {
    const canvas = document.getElementById("orb-canvas");
    if (!canvas) return;
    const ctx = canvas.getContext("2d");

    const width = canvas.width;
    const height = canvas.height;
    const cx = width / 2;
    const cy = height / 2;

    // Generate 3D Fibonacci Sphere Points
    const numPoints = 260;
    const points = [];
    const goldenRatio = (1 + Math.sqrt(5)) / 2;

    for (let i = 0; i < numPoints; i++) {
        const theta = (2 * Math.PI * i) / goldenRatio;
        const phi = Math.acos(1 - (2 * (i + 0.5)) / numPoints);
        points.push({
            x: Math.cos(theta) * Math.sin(phi),
            y: Math.sin(theta) * Math.sin(phi),
            z: Math.cos(phi),
            phase: Math.random() * Math.PI * 2
        });
    }

    let angleY = 0;
    let angleX = 0;
    let tick = 0;

    function render() {
        ctx.clearRect(0, 0, width, height);
        tick += 0.04;

        // State-based speed, radius & colors
        let rotSpeed = 0.006;
        let baseRadius = 108;
        let primaryRGB = "0, 245, 212";   // Cyan-Teal
        let secondaryRGB = "0, 187, 249"; // Electric Blue

        if (orbState === "thinking") {
            rotSpeed = 0.024;
            baseRadius = 114 + Math.sin(tick * 2.5) * 6;
            primaryRGB = "192, 132, 252"; // Neon Purple
            secondaryRGB = "0, 245, 212";
        } else if (orbState === "speaking") {
            rotSpeed = 0.014;
            baseRadius = 112 + Math.sin(tick * 4) * 11;
            primaryRGB = "56, 189, 248";  // Bright Sky Cyan
            secondaryRGB = "0, 245, 212";
        } else {
            baseRadius = 108 + Math.sin(tick * 0.8) * 3;
        }

        angleY += rotSpeed;
        angleX += rotSpeed * 0.45;

        // Inner Ambient Core Glow
        const coreGrad = ctx.createRadialGradient(cx, cy, 8, cx, cy, baseRadius * 1.25);
        coreGrad.addColorStop(0, `rgba(${primaryRGB}, 0.25)`);
        coreGrad.addColorStop(0.55, `rgba(${secondaryRGB}, 0.07)`);
        coreGrad.addColorStop(1, "rgba(0, 0, 0, 0)");
        ctx.fillStyle = coreGrad;
        ctx.beginPath();
        ctx.arc(cx, cy, baseRadius * 1.25, 0, Math.PI * 2);
        ctx.fill();

        // Outer HUD Orbital Rings
        ctx.save();
        ctx.translate(cx, cy);
        ctx.rotate(angleY * 0.6);
        ctx.strokeStyle = `rgba(${primaryRGB}, 0.22)`;
        ctx.lineWidth = 1.2;
        ctx.setLineDash([18, 12, 4, 12]);
        ctx.beginPath();
        ctx.arc(0, 0, baseRadius + 28, 0, Math.PI * 2);
        ctx.stroke();

        ctx.rotate(-angleY * 1.1);
        ctx.strokeStyle = `rgba(${secondaryRGB}, 0.16)`;
        ctx.setLineDash([35, 20]);
        ctx.beginPath();
        ctx.arc(0, 0, baseRadius + 42, 0, Math.PI * 2);
        ctx.stroke();
        ctx.restore();

        // Project 3D Sphere Particles
        const cosY = Math.cos(angleY);
        const sinY = Math.sin(angleY);
        const cosX = Math.cos(angleX);
        const sinX = Math.sin(angleX);

        const projected = [];

        for (let p of points) {
            // Wave displacement during speaking/thinking
            let wave = 0;
            if (orbState === "speaking") {
                wave = Math.sin(p.phase + tick * 3.5) * 9;
            } else if (orbState === "thinking") {
                wave = Math.cos(p.phase + tick * 2.2) * 5;
            }

            const r = baseRadius + wave;

            // Rotate Y
            let x1 = p.x * r * cosY - p.z * r * sinY;
            let z1 = p.z * r * cosY + p.x * r * sinY;

            // Rotate X
            let y2 = p.y * r * cosX - z1 * sinX;
            let z2 = z1 * cosX + p.y * r * sinX;

            const fov = 340;
            const scale = fov / (fov + z2);
            const sx = cx + x1 * scale;
            const sy = cy + y2 * scale;
            const alpha = Math.max(0.15, (z2 + r) / (2 * r));

            projected.push({ sx, sy, z2, scale, alpha });
        }

        // Depth sort back-to-front
        projected.sort((a, b) => b.z2 - a.z2);

        for (let pt of projected) {
            ctx.beginPath();
            ctx.arc(pt.sx, pt.sy, Math.max(1.1, 2.3 * pt.scale), 0, Math.PI * 2);
            ctx.fillStyle = `rgba(${primaryRGB}, ${pt.alpha.toFixed(2)})`;
            ctx.fill();
        }

        requestAnimationFrame(render);
    }

    render();
}

// ==========================================
// 2. INITIALIZATION & UI CONTROLS
// ==========================================
document.addEventListener("DOMContentLoaded", () => {
    initNeuralOrb();
    fetchAccountInfo();
    fetchHistory();
    fetchSystemStats();
});

function toggleChatDrawer() {
    const drawer = document.getElementById("chat-drawer");
    drawer.classList.toggle("collapsed");
}

// Modals
function openAccountModal() {
    fetchAccountInfo();
    fetchStartupStatus();
    document.getElementById("account-modal").style.display = "flex";
}
function closeAccountModal() { document.getElementById("account-modal").style.display = "none"; }

function openSecurityModal() {
    fetchFirewallLogs();
    document.getElementById("security-modal").style.display = "flex";
}
function closeSecurityModal() { document.getElementById("security-modal").style.display = "none"; }

function openHistoryModal() {
    fetchHistory();
    document.getElementById("history-modal").style.display = "flex";
}
function closeHistoryModal() { document.getElementById("history-modal").style.display = "none"; }

// ==========================================
// 3. BACKEND API INTEGRATIONS
// ==========================================
async function fetchAccountInfo() {
    try {
        let res = await fetch('/get_account_info');
        let data = await res.json();
        document.getElementById('user-email').innerText = data.email;
        document.getElementById('last-login').innerText = data.last_login;
        const webhookInput = document.getElementById('n8n-webhook-input');
        if (webhookInput && data.n8n_webhook_url !== undefined) {
            webhookInput.value = data.n8n_webhook_url || "";
        }
    } catch (e) { console.error("Error fetching account", e); }
}

async function fetchStartupStatus() {
    try {
        const res = await fetch('/startup_status');
        const data = await res.json();
        const indicator = document.getElementById('startup-indicator');
        const btn = document.getElementById('startup-toggle-btn');
        if (indicator && btn) {
            indicator.classList.toggle('active', Boolean(data.enabled));
            btn.innerText = data.enabled ? 'Disable' : 'Enable';
        }
    } catch (e) { console.error("Error checking startup status", e); }
}

async function toggleStartup() {
    try {
        const res = await fetch('/toggle_startup', { method: 'POST' });
        const data = await res.json();
        if (data.status === 'success') {
            fetchStartupStatus();
        } else {
            alert(data.message || 'Failed to update startup setting.');
        }
    } catch (e) { alert('Failed to update startup setting.'); }
}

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

async function updateWebhookUrl() {
    const webhookUrl = document.getElementById('n8n-webhook-input').value.trim();
    try {
        const res = await fetch('/update_webhook_url', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ webhook_url: webhookUrl })
        });
        const data = await res.json();
        alert(data.message || "n8n Webhook URL updated!");
    } catch (e) {
        alert("Failed to update n8n Webhook URL.");
    }
}

async function fetchSystemStats() {
    try {
        let res = await fetch('/system_stats');
        let stats = await res.json();
        document.getElementById('cpu-stat').innerText = `${stats.cpu}%`;
        document.getElementById('ram-stat').innerText = `${stats.ram}%`;
        document.getElementById('app-status').innerText = stats.status.toUpperCase();
    } catch (e) {}
}
setInterval(fetchSystemStats, 3000);

// Text Command Submission
function handleCommandKey(event) {
    if (event.key === "Enter") {
        sendTextCommand();
    }
}

async function sendTextCommand() {
    const inputEl = document.getElementById("command-input");
    const cmd = inputEl.value.trim();
    if (!cmd) return;

    inputEl.value = "";
    setOrbState("thinking", "Processing Directive...");

    try {
        const res = await fetch('/process', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: cmd, mode: 'text' })
        });
        const data = await res.json();

        setOrbState("speaking", "Directive Executed");
        setTimeout(() => setOrbState("idle"), 2800);
    } catch (e) {
        setOrbState("idle", "Connection Error");
    }
}

// Macro Triggers
async function triggerMacro(mode) {
    const commandText = mode === 'coding' 
        ? "Activate coding deep work mode" 
        : "Activate study deep work mode";

    setOrbState("thinking", `Initiating ${mode.toUpperCase()} Sequence...`);

    try {
        await fetch('/process', {
            method: 'POST',
            headers: { 'Content-Type': 'application/json' },
            body: JSON.stringify({ command: commandText, mode: 'text' })
        });
        setOrbState("speaking", `${mode.toUpperCase()} Mode Active`);
        setTimeout(() => setOrbState("idle"), 2800);
    } catch (e) {
        setOrbState("idle", "Macro Failed");
    }
}

// Save & Start New Session
async function startNewChat() {
    try {
        await fetch('/new_chat', { method: 'POST' });
        lastChatLength = 0;
        const chatBox = document.getElementById('chat-box');
        chatBox.innerHTML = `
            <div class="msg ai">
                <span class="icon"><img src="../static/images/sparkle_icon.png" class="small-icon-img" onerror="this.style.display='none'"></span>
                <div class="text-bubble">Session archived. Ready for new directives.</div>
            </div>`;
        fetchHistory();
    } catch (e) {
        console.error("Failed to start new chat", e);
    }
}

async function fetchHistory() {
    try {
        let res = await fetch('/get_history');
        let history = await res.json();
        let logDiv = document.getElementById('history-log');
        logDiv.innerHTML = "";

        if (!history || history.length === 0) {
            logDiv.innerHTML = `<div class="sub-text">No archived sessions yet.</div>`;
            return;
        }
        
        history.slice(0, 15).forEach(session => {
            let div = document.createElement("div");
            div.className = "history-item";

            const titleSpan = document.createElement("span");
            titleSpan.textContent = `💬 ${session.title || 'Conversation'}`;

            const metaSpan = document.createElement("span");
            metaSpan.className = "history-meta";
            metaSpan.textContent = session.timestamp || '';

            div.appendChild(titleSpan);
            div.appendChild(metaSpan);
            logDiv.appendChild(div);
        });
    } catch (e) { console.error("History fetch failed"); }
}

// Live Chat Polling Logic (Syncs both Voice & Text messages)
let lastChatLength = 0;

setInterval(async () => {
    try {
        let res = await fetch('/get_live_chat');
        let chatLog = await res.json();

        if (chatLog.length < lastChatLength) {
            lastChatLength = 0;
            if (chatLog.length === 0) {
                document.getElementById('chat-box').innerHTML = `
                    <div class="msg ai">
                        <span class="icon"><img src="../static/images/sparkle_icon.png" class="small-icon-img" onerror="this.style.display='none'"></span>
                        <div class="text-bubble">Session archived. Ready for new directives.</div>
                    </div>`;
                return;
            }
        }
        
        if (chatLog.length > lastChatLength) {
            let chatBox = document.getElementById('chat-box');
            chatBox.innerHTML = "";
            
            chatLog.forEach(msg => {
                let msgDiv = document.createElement("div");
                msgDiv.className = `msg ${msg.sender}`;

                if (msg.sender !== 'user') {
                    const iconSpan = document.createElement("span");
                    iconSpan.className = "icon";
                    const img = document.createElement("img");
                    img.src = "../static/images/sparkle_icon.png";
                    img.className = "small-icon-img";
                    img.onerror = function() { this.style.display = 'none'; };
                    iconSpan.appendChild(img);
                    msgDiv.appendChild(iconSpan);
                }

                const bubble = document.createElement("div");
                bubble.className = "text-bubble";
                bubble.textContent = msg.text || '';
                msgDiv.appendChild(bubble);

                chatBox.appendChild(msgDiv);
            });
            
            chatBox.scrollTop = chatBox.scrollHeight;

            // Animate Orb when a new message arrives
            const latestMsg = chatLog[chatLog.length - 1];
            if (latestMsg && latestMsg.sender === 'ai') {
                setOrbState("speaking", "Response Delivered");
                setTimeout(() => setOrbState("idle"), 3000);
            } else if (latestMsg && latestMsg.sender === 'user') {
                setOrbState("thinking", "Processing Voice Directive...");
            }

            lastChatLength = chatLog.length;
        }
    } catch (e) {}
}, 1200);

async function fetchFirewallLogs() {
    const logDiv = document.getElementById('firewall-log');
    if (!logDiv) return;
    try {
        const res = await fetch('/get_firewall_logs');
        const logs = await res.json();
        logDiv.innerHTML = "";

        if (!logs || logs.length === 0) {
            logDiv.innerHTML = `<div class="sub-text">No firewall events recorded yet.</div>`;
            return;
        }

        logs.forEach(entry => {
            const row = document.createElement("div");
            row.className = "log-entry";

            const timeSpan = document.createElement("span");
            timeSpan.className = "log-time";
            timeSpan.textContent = entry.time || entry.timestamp || "";

            const action = (entry.action || "CLEARED").toUpperCase();
            const actionSpan = document.createElement("span");
            actionSpan.className = `log-action ${action === "BLOCKED" ? "blocked" : "safe"}`;
            actionSpan.textContent = `[${action}]`;

            const detailSpan = document.createElement("span");
            detailSpan.className = "log-detail";
            detailSpan.textContent = entry.detail || "";

            row.appendChild(timeSpan);
            row.appendChild(actionSpan);
            row.appendChild(detailSpan);
            logDiv.appendChild(row);
        });
    } catch (e) {
        logDiv.innerHTML = `<div class="sub-text">Failed to load firewall logs.</div>`;
    }
}

async function exportLogs() {
    try {
        const res = await fetch('/export_firewall_logs', { method: 'POST' });
        const data = await res.json();
        if (data.status === 'success') {
            alert(`Exported ${data.count} firewall log(s) to:\n${data.path}`);
        } else {
            alert(data.message || "Failed to export firewall logs.");
        }
    } catch (e) {
        alert("Failed to export firewall logs.");
    }
}

async function logoutApp() {
    if (confirm("Shut down IntelliSpeak+?")) {
        await fetch('/logout');
        document.body.innerHTML = "<h1 style='color:#00f5d4; font-family:monospace; text-align:center; margin-top:42vh; letter-spacing:3px;'>SYSTEM OFFLINE</h1>";
    }
}