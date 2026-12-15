import threading
import os
import sys
import json ### NEW: Needed for saving config
import pystray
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
CONFIG_FOLDER = "config"
ENV_FILE = ".env"
CONTACTS_FILE = os.path.join(CONFIG_FOLDER, "contacts.json")

# --- GLOBAL VARIABLES ---
HISTORY_FILE = os.path.join(core_engine.BASE_DIR, 'config', 'history.json')
current_chat_log = []     # Stores the current conversation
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
    # Get the mode ('voice' or 'text') sent from JS. Default to 'text'.
    input_mode = data.get('mode', 'text') 
    
    # If this is the FIRST message of the session, set the session type
    if len(current_chat_log) == 0:
        current_session_type = input_mode

    # 1. Log User Message
    current_chat_log.append({"sender": "user", "text": user_input})
    
    # 2. Ask the Brain (Your existing logic)
    # Ensure 'core_engine' is imported at the top of main.py!
    try:
        reply_text = core_engine.ask_brain(user_input)
    except Exception as e:
        reply_text = "I encountered an error processing that."
        print(f"Error: {e}")

    # 3. Log AI Message
    current_chat_log.append({"sender": "ai", "text": reply_text})
    
    return jsonify({"reply": reply_text})


# --- ROUTE 2: SAVE & START NEW CHAT (New) ---
@app.route('/new_chat', methods=['POST'])
def new_chat():
    global current_chat_log, current_session_type
    
    # Only save if there is actually a conversation to save
    if len(current_chat_log) > 0:
        history_data = []
        
        # Load existing history file if it exists
        if os.path.exists(HISTORY_FILE):
            with open(HISTORY_FILE, 'r') as f:
                try: history_data = json.load(f)
                except: history_data = []
        
        # Generate a Title from the first user message (e.g., "Open Youtube...")
        title = "New Conversation"
        for msg in current_chat_log:
            if msg['sender'] == 'user':
                title = msg['text'][:20] + "..." # Take first 20 chars
                break
        
        # Create the Entry
        new_entry = {
            "title": title,
            "timestamp": datetime.datetime.now().strftime("%Y-%m-%d %H:%M"),
            "type": current_session_type, # <--- SAVES 'voice' or 'text'
            "messages": current_chat_log
        }
        
        history_data.append(new_entry)
        
        # Save to file
        with open(HISTORY_FILE, 'w') as f:
            json.dump(history_data, f, indent=4)
            
    # RESET EVERYTHING
    current_chat_log = []
    current_session_type = "text" 
    return jsonify({"status": "success"})


# --- ROUTE 3: GET HISTORY (New) ---
@app.route('/get_history', methods=['GET'])
def get_history():
    if os.path.exists(HISTORY_FILE):
        with open(HISTORY_FILE, 'r') as f:
            try:
                data = json.load(f)
                # Return the last 20 chats, reversed (newest first)
                return jsonify(data[-20:][::-1]) 
            except:
                return jsonify([])
    return jsonify([])

# --- ROUTE 4: SETTINGS - GET ACCOUNT INFO ---
@app.route('/get_account_info', methods=['GET'])
def get_account_info():
    # 1. Fetch Email from Environment Variable
    user_email = os.getenv("GMAIL_USER", "user@intellispeak.ai")
            
    # 2. Get Login Activity
    login_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    device_name = socket.gethostname()
    
    return jsonify({
        "email": user_email,
        "last_login": f"{login_time} on {device_name}"
    })
    # 2. Get Login Activity (Simulated)
    login_time = datetime.datetime.now().strftime("%Y-%m-%d %H:%M:%S")
    device_name = socket.gethostname()
    
    return jsonify({
        "email": user_email,
        "last_login": f"{login_time} on {device_name}"
    })

# --- ROUTE 5: SETTINGS - UPDATE API KEY ---
@app.route('/update_api_key', methods=['POST'])
def update_api_key():
    new_key = request.json.get('api_key')
    
    if not new_key:
        return jsonify({"status": "error", "message": "Key cannot be empty"})

    # Read all lines from .env
    if os.path.exists(ENV_FILE):
        with open(ENV_FILE, 'r') as f:
            lines = f.readlines()
    else:
        lines = []

    # Update or Add the Key
    key_found = False
    new_lines = []
    for line in lines:
        if line.startswith("GEMINI_API_KEY="):
            new_lines.append(f"GEMINI_API_KEY={new_key}\n")
            key_found = True
        else:
            new_lines.append(line)
    
    if not key_found:
        new_lines.append(f"GEMINI_API_KEY={new_key}\n")

    # Write back
    with open(ENV_FILE, 'w') as f:
        f.writelines(new_lines)
    
    # Reload environment immediately so Python knows the new key
    load_dotenv(override=True)
        
    return jsonify({"status": "success"})

@app.route('/get_live_chat', methods=['GET'])
def get_live_chat():
    # UI ko latest chat bhejega
    return jsonify(core_engine.live_chat_log)

# --- ROUTE 6: LOGOUT ---
@app.route('/logout')
def logout():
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
def add_to_startup():
    """Adds the app to Windows Startup folder."""
    import winshell
    from win32com.client import Dispatch
    
    roaming = os.getenv('APPDATA')
    startup_folder = os.path.join(roaming, r'Microsoft\Windows\Start Menu\Programs\Startup')
    shortcut_path = os.path.join(startup_folder, "IntelliSpeak.lnk")
    
    if not os.path.exists(shortcut_path):
        target_path = sys.executable if getattr(sys, 'frozen', False) else os.path.abspath(__file__)
        shell = Dispatch('WScript.Shell')
        shortcut = shell.CreateShortCut(shortcut_path)
        shortcut.Targetpath = target_path
        shortcut.WorkingDirectory = os.path.dirname(target_path)
        shortcut.IconLocation = target_path
        shortcut.save()
        print(">> Added to Windows Startup")
        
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
        print(" WARNING: Brain failed to start. Check API Key in config/config.json")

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