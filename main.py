import threading
import os
import sys
import json ### NEW: Needed for saving config
import pystray
import psutil
from PIL import Image
from flask import Flask, request, jsonify, render_template
import webview
import datetime
import socket 
from dotenv import load_dotenv 

load_dotenv() 

# Import your modules
from src.backend import core_engine
from src.backend import audio_io
from src.backend import tools

# Redirect print to nothing if running as EXE to prevent crashes
if getattr(sys, 'frozen', False):
    sys.stdout = open(os.devnull, 'w')
    sys.stderr = open(os.devnull, 'w')

def resource_path(relative_path):
    """ Get absolute path to resource, works for dev and for PyInstaller """
    try:
        # PyInstaller creates a temp folder and stores path in _MEIPASS
        base_path = sys._MEIPASS
    except Exception:
        base_path = os.path.abspath(".")

    return os.path.join(base_path, relative_path)

main_window = None # <--- Add this global variable

# --- CONFIGURATION PATHS ---
CONFIG_FOLDER = os.path.join(tools.BASE_DIR, "config")
ENV_FILE = os.path.join(tools.BASE_DIR, ".env")
CONTACTS_FILE = os.path.join(CONFIG_FOLDER, "contacts.json")

# --- GLOBAL VARIABLES ---
HISTORY_FILE = os.path.join(CONFIG_FOLDER, "history.json")
current_chat_log = []     # Retained for compatibility; synced with core_engine.live_chat_log
current_session_type = "text" # Tracks if it's a Voice or Text chat (Default: text)

# --- FLASK SERVER (The Brain) ---
app = Flask(__name__, 
            static_folder=resource_path("src/frontend/static"), 
            template_folder=resource_path("src/frontend/templates"))

@app.route('/')
def home():
    if core_engine.chat_session is None:
        # Only init if config exists, otherwise we might crash
        if os.path.exists(ENV_FILE): 
            core_engine.initialize_ai()
    return render_template('index.html')

# --- ROUTE 1: PROCESS COMMAND (Updated) ---
@app.route('/process', methods=['POST'])
def process():
    global current_chat_log, current_session_type
    
    data = request.json
    user_input = data.get('command')
    input_mode = data.get('mode', 'text') 
    
    if len(core_engine.live_chat_log) == 0:
        current_session_type = input_mode

    # 1. Log User Message (sync with live UI log)
    user_msg = {"sender": "user", "text": user_input}
    current_chat_log.append(user_msg)
    core_engine.live_chat_log.append(user_msg)
    
    # 2. Ask the Brain
    try:
        reply_text = core_engine.ask_brain(user_input)
    except Exception as e:
        reply_text = "I encountered an error processing that."
        print(f"Error: {e}")

    # 3. Log AI Message
    ai_msg = {"sender": "ai", "text": reply_text}
    current_chat_log.append(ai_msg)
    core_engine.live_chat_log.append(ai_msg)
    
    return jsonify({"reply": reply_text})


# --- ROUTE 2: SAVE & START NEW CHAT ---
@app.route('/new_chat', methods=['POST'])
def new_chat():
    global current_chat_log, current_session_type

    messages_to_archive = list(core_engine.live_chat_log)
    if len(messages_to_archive) > 0:
        history_data = []

        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE, 'r', encoding='utf-8') as f:
                try:
                    history_data = json.load(f)
                except Exception:
                    history_data = []

        title = "New Conversation"
        for msg in messages_to_archive:
            if msg.get('sender') == 'user' and msg.get('text'):
                raw_text = msg['text']
                title = raw_text[:20] + ("..." if len(raw_text) > 20 else "")
                break

        new_entry = {
            "title": title,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "type": current_session_type,
            "messages": messages_to_archive
        }

        history_data.append(new_entry)
        os.makedirs(os.path.dirname(HISTORY_FILE), exist_ok=True)
        with open(HISTORY_FILE, 'w', encoding='utf-8') as f:
            json.dump(history_data, f, indent=4)

    current_chat_log = []
    current_session_type = "text"
    core_engine.reset_chat()
    return jsonify({"status": "success"})


# --- ROUTE 3: GET HISTORY ---
@app.route('/get_history', methods=['GET'])
def get_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, 'r') as f:
            try:
                data = json.load(f)
                return jsonify(data[-20:][::-1]) 
            except:
                return jsonify([])
    return jsonify([])


# --- ROUTE 4: SETTINGS - GET ACCOUNT INFO ---
@app.route('/get_account_info', methods=['GET'])
def get_account_info():
    user_email = os.getenv("GMAIL_USER", "user@intellispeak.ai")
    login_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    device_name = socket.gethostname()
    webhook_url = os.getenv("N8N_WEBHOOK_URL", "")
    
    return jsonify({
        "email": user_email,
        "last_login": f"{login_time} on {device_name}",
        "n8n_webhook_url": webhook_url
    })


def _update_env_var(env_key: str, new_value: str):
    """Updates or adds an environment variable in ENV_FILE and reloads .env."""
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, 'r', encoding='utf-8') as f:
            lines = f.readlines()
    else:
        lines = []

    prefix = f"{env_key}="
    key_found = False
    new_lines = []
    for line in lines:
        if line.startswith(prefix):
            new_lines.append(f"{prefix}{new_value}\n")
            key_found = True
        else:
            new_lines.append(line)

    if not key_found:
        new_lines.append(f"{prefix}{new_value}\n")

    with open(ENV_FILE, 'w', encoding='utf-8') as f:
        f.writelines(new_lines)

    load_dotenv(ENV_FILE, override=True)


# --- ROUTE 5: SETTINGS - UPDATE API KEY ---
@app.route('/update_api_key', methods=['POST'])
def update_api_key():
    new_key = (request.json or {}).get('api_key', '').strip()
    
    if not new_key:
        return jsonify({"status": "error", "message": "Key cannot be empty"})

    _update_env_var("GEMINI_API_KEY", new_key)
    if core_engine.initialize_ai():
        return jsonify({"status": "success", "message": "API Key updated & AI Brain reloaded!"})
    else:
        return jsonify({"status": "error", "message": "Key saved, but AI failed to initialize. Check key validity."})


@app.route('/update_webhook_url', methods=['POST'])
def update_webhook_url():
    webhook_url = (request.json or {}).get('webhook_url', '').strip()
    if webhook_url and not webhook_url.startswith(('http://', 'https://')):
        return jsonify({"status": "error", "message": "Webhook URL must start with http:// or https://"})

    _update_env_var("N8N_WEBHOOK_URL", webhook_url)
    os.environ["N8N_WEBHOOK_URL"] = webhook_url
    msg = "n8n Webhook URL saved!" if webhook_url else "n8n Webhook URL cleared."
    return jsonify({"status": "success", "message": msg, "webhook_url": webhook_url})


@app.route('/get_live_chat', methods=['GET'])
def get_live_chat():
    return jsonify(core_engine.live_chat_log)


@app.route('/system_stats', methods=['GET'])
def system_stats():
    cpu = psutil.cpu_percent(interval=None)
    ram = psutil.virtual_memory().percent
    brain_state = "Brain Online" if core_engine.chat_session else "Brain Offline"
    return jsonify({"cpu": cpu, "ram": ram, "status": brain_state})


@app.route('/get_firewall_logs', methods=['GET'])
def get_firewall_logs_route():
    return jsonify(tools.get_firewall_logs())


@app.route('/export_firewall_logs', methods=['POST'])
def export_firewall_logs_route():
    try:
        export_path, count = tools.export_firewall_logs_csv()
        return jsonify({"status": "success", "path": export_path, "count": count})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


@app.route('/startup_status', methods=['GET'])
def startup_status():
    return jsonify({"enabled": is_startup_enabled()})


@app.route('/toggle_startup', methods=['POST'])
def toggle_startup_route():
    try:
        if is_startup_enabled():
            remove_from_startup()
            return jsonify({"status": "success", "enabled": False})
        add_to_startup()
        return jsonify({"status": "success", "enabled": True})
    except Exception as e:
        return jsonify({"status": "error", "message": str(e)}), 500


# --- ROUTE 6: LOGOUT ---
@app.route('/logout', methods=['GET', 'POST'])
def logout():
    threading.Timer(0.5, lambda: os._exit(0)).start()
    return jsonify({"status": "logged_out"})
def run_server():
    app.run(port=5000, use_reloader=False)

# --- GUI LOGIC ---
def on_closing():
    """Hides the window instead of closing it when X is clicked."""
    print(">> Minimizing to System Tray...")
    main_window.hide()
    return False  # returning False tells Python: "Don't actually close!"

def show_window():
    """ brings the window back from hidden mode """
    if main_window:
        main_window.show()
        main_window.restore()

def open_window():
    global main_window
    # Create the window and save it to the global variable
    main_window = webview.create_window('IntelliSpeak+', 'http://127.0.0.1:5000', width=1000, height=800)
    
    # Connect the "X" button to our new on_closing function
    main_window.events.closing += on_closing
    
    webview.start()

# --- 3. AUTO-STARTUP LOGIC ---
def get_startup_shortcut_path():
    roaming = os.getenv('APPDATA', '')
    startup_folder = os.path.join(roaming, r'Microsoft\Windows\Start Menu\Programs\Startup')
    return os.path.join(startup_folder, "IntelliSpeak.lnk")

def is_startup_enabled():
    return os.path.exists(get_startup_shortcut_path())

def add_to_startup():
    """Adds the app to Windows Startup folder."""
    from win32com.client import Dispatch

    shortcut_path = get_startup_shortcut_path()
    os.makedirs(os.path.dirname(shortcut_path), exist_ok=True)

    if not os.path.exists(shortcut_path):
        shell = Dispatch('WScript.Shell')
        shortcut = shell.CreateShortCut(shortcut_path)
        if getattr(sys, 'frozen', False):
            shortcut.Targetpath = sys.executable
            shortcut.WorkingDirectory = os.path.dirname(sys.executable)
            shortcut.IconLocation = sys.executable
        else:
            script_path = os.path.abspath(__file__)
            shortcut.Targetpath = sys.executable
            shortcut.Arguments = f'"{script_path}"'
            shortcut.WorkingDirectory = os.path.dirname(script_path)
            icon_file = os.path.join(tools.BASE_DIR, "assets", "icons", "app_icon.ico")
            if os.path.exists(icon_file):
                shortcut.IconLocation = icon_file
        shortcut.save()
        print(">> Added to Windows Startup")

def remove_from_startup():
    """Removes the app shortcut from Windows Startup folder."""
    shortcut_path = get_startup_shortcut_path()
    if os.path.exists(shortcut_path):
        os.remove(shortcut_path)
        print(">> Removed from Windows Startup")
        
# --- SYSTEM TRAY LOGIC ---
def quit_app(icon, item):
    icon.stop()
    os._exit(0)

def setup_tray():
    icon_path = resource_path(os.path.join("assets", "icons", "app_icon.ico"))
    if os.path.exists(icon_path):
        image = Image.open(icon_path)
    else:
        # Emergency Red Square if icon missing
        image = Image.new('RGB', (64, 64), color=(255, 0, 0))

    menu = pystray.Menu(
        # NEW (Calls our new show_window function)
        pystray.MenuItem("Open Interface", lambda: show_window()),
        pystray.MenuItem("Exit", quit_app)
    )

    icon = pystray.Icon("IntelliSpeak", image, "IntelliSpeak+", menu)
    icon.run()

if __name__ == "__main__":
    print("--- INTELLISPEAK+ STARTING ---")
    
    # 1. Start Flask (Server) - MOVED UP so setup page can load
    t1 = threading.Thread(target=run_server)
    t1.daemon = True
    t1.start()

    # Check if .env Exists
    if not os.path.exists(ENV_FILE):
        print(">> CRITICAL ERROR: .env file missing! Please run the Inno Setup installer.")
        os._exit(0)
    else:
        print(">> Environment found. Initializing AI...")

    # 1. FORCE THE BRAIN TO WAKE UP
    print(">> Initializing Gemini Brain...")
    success = core_engine.initialize_ai()
    
    if success:
        print(" Brain Initialized Successfully!")
    else:
        print(" WARNING: Brain failed to start. Check GEMINI_API_KEY in .env")

    # 3. Start Microphone Listener (Ears)
    t2 = threading.Thread(target=audio_io.listen_for_wake_word)
    t2.daemon = True
    t2.start()

    # 4. Start System Tray (in background now to avoid blocking)
    tray_thread = threading.Thread(target=setup_tray)
    tray_thread.daemon = True
    tray_thread.start()
    
    # Launch Main Window
    open_window()