import os
import shutil
import datetime
import smtplib
import time
import webbrowser
import psutil
import pyautogui
import pygetwindow as gw
import pyperclip
import sys
import json
import csv
import threading
from email.message import EmailMessage
import PIL.ImageGrab  # For Screen Vision

# --- CONFIG & HELPERS ---
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

CONFIG_FILE = os.path.join(BASE_DIR, "config", "config.json")
CONTACTS_FILE = os.path.join(BASE_DIR, "config", "contacts.json")
FIREWALL_LOG_FILE = os.path.join(BASE_DIR, "config", "firewall_logs.json")
_firewall_lock = threading.Lock()

def load_config():
    if os.path.exists(CONFIG_FILE):
        try:
            with open(CONFIG_FILE, "r") as f:
                return json.load(f)
        except:
            return {}
    return {}

def load_contacts():
    if os.path.exists(CONTACTS_FILE):
        try:
            with open(CONTACTS_FILE, "r") as f:
                return json.load(f)
        except:
            return {}
    return {}

def log_firewall_event(action: str, detail: str):
    """Appends a security/audit event to config/firewall_logs.json."""
    now = datetime.datetime.now()
    entry = {
        "timestamp": now.strftime("%Y-%m-%d %H:%M:%S"),
        "time": now.strftime("%I:%M %p"),
        "action": action.upper(),
        "detail": detail,
    }
    with _firewall_lock:
        os.makedirs(os.path.dirname(FIREWALL_LOG_FILE), exist_ok=True)
        logs = []
        if os.path.exists(FIREWALL_LOG_FILE):
            try:
                with open(FIREWALL_LOG_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        logs = data
            except Exception:
                logs = []
        logs.append(entry)
        logs = logs[-200:]
        with open(FIREWALL_LOG_FILE, "w", encoding="utf-8") as f:
            json.dump(logs, f, indent=4)

def get_firewall_logs(limit: int = 50):
    """Returns recent firewall audit log entries, newest first."""
    with _firewall_lock:
        if not os.path.exists(FIREWALL_LOG_FILE):
            return []
        try:
            with open(FIREWALL_LOG_FILE, "r", encoding="utf-8") as f:
                logs = json.load(f)
            if not isinstance(logs, list):
                return []
            return logs[-limit:][::-1]
        except Exception:
            return []

def export_firewall_logs_csv(output_dir: str = None):
    """Exports firewall audit logs to a CSV file on the Desktop (or output_dir)."""
    target_dir = output_dir or os.path.join(os.path.expanduser("~"), "Desktop")
    os.makedirs(target_dir, exist_ok=True)
    export_path = os.path.join(target_dir, "firewall_audit_logs.csv")
    logs = get_firewall_logs(limit=200)
    with open(export_path, "w", newline="", encoding="utf-8") as f:
        writer = csv.writer(f)
        writer.writerow(["Timestamp", "Action", "Detail"])
        for entry in logs:
            writer.writerow([
                entry.get("timestamp", ""),
                entry.get("action", ""),
                entry.get("detail", ""),
            ])
    return export_path, len(logs)

# --- YOUR TOOLS START HERE ---

def analyze_screen(question: str):
    """Takes a screenshot and answers a question about it."""
    print(f"Analyzing Screen for: {question}...")
    time.sleep(0.5) 
    try:
        screenshot = pyautogui.screenshot()
        screenshot = screenshot.convert('RGB')
        # Note: We return the image object for Gemini to process in core_engine
        return screenshot
    except Exception as e:
        print(f"VISION CRASH: {e}") 
        return None

def media_control(command: str):
    """Controls media playback."""
    cmd = command.lower()
    if 'play' in cmd or 'pause' in cmd:
        pyautogui.press('playpause')
        return "Toggled Play/Pause"
    elif 'next' in cmd:
        pyautogui.press('nexttrack')
        return "Skipped to next song"
    elif 'prev' in cmd:
        pyautogui.press('prevtrack')
        return "Back to previous song"
    elif 'volume_up' in cmd:
        pyautogui.press('volumeup', presses=5)
        return "Volume increased"
    elif 'volume_down' in cmd:
        pyautogui.press('volumedown', presses=5)
        return "Volume decreased"
    elif 'mute' in cmd:
        pyautogui.press('volumemute')
        return "Muted/Unmuted"
    return "Unknown media command"

def file_manager(action: str, name: str):
    """Manages files on the Desktop."""
    desktop = os.path.join(os.path.expanduser("~"), "Desktop")
    path = os.path.join(desktop, name)
    target_lower = name.lower()
    
    # SECURITY OVERRIDE: Prevent critical system file operations 
    if action == "delete_file" or action == "delete_folder":
        # System-critical paths
        if "system32" in target_lower or "c:" in target_lower or "windows" in target_lower:
            print(f" SECURITY OVERRIDE: Prevented deletion of {name}")
            log_firewall_event("BLOCKED", f'Protected Path Override ({action}): "{name}"')
            return f"Action blocked: Deleting critical system paths ({name}) is prohibited."
        
    try:
        if action == "create_folder":
            os.makedirs(path, exist_ok=True)
            log_firewall_event("CLEARED", f'File Manager (create_folder): "{name}"')
            return f"Created folder '{name}' on Desktop."
        elif action == "delete_file" or action == "delete_folder":
            if os.path.exists(path):
                if os.path.isdir(path):
                    shutil.rmtree(path)
                else:
                    os.remove(path)
                log_firewall_event("CLEARED", f'File Manager ({action}): "{name}"')
                return f"Deleted '{name}' from Desktop."
            else:
                return f"File '{name}' not found on Desktop."
    except Exception as e:
        return f"File Error: {e}"
    return "Invalid file command"

def get_time_date():
    """Returns the current date and time."""
    now = datetime.datetime.now()
    return now.strftime("It is %A, %B %d, %Y. The time is %I:%M %p.")

def send_email_tool(recipient_name: str, subject: str, message_body: str):
    """Sends an email via Gmail SMTP using .env or config/config.json credentials."""
    config = load_config()
    contacts = load_contacts()

    GMAIL_USER = os.getenv("GMAIL_USER") or config.get("GMAIL_USER")
    GMAIL_PASS = os.getenv("GMAIL_PASS") or config.get("GMAIL_PASS")

    if not GMAIL_USER or not GMAIL_PASS:
        return "Email not configured. Set GMAIL_USER and GMAIL_PASS in .env or config/config.json."

    clean_name = recipient_name.strip()
    if "@" in clean_name:
        actual_email = clean_name
    else:
        normalized_contacts = {k.lower().strip(): v for k, v in contacts.items()}
        actual_email = normalized_contacts.get(clean_name.lower())

    if not actual_email:
        return f"Contact '{clean_name}' not found in contacts.json."

    try:
        msg = EmailMessage()
        msg["Subject"] = subject
        msg["From"] = GMAIL_USER
        msg["To"] = actual_email
        msg.set_content(message_body)

        with smtplib.SMTP("smtp.gmail.com", 587) as server:
            server.starttls()
            server.login(GMAIL_USER, GMAIL_PASS)
            server.send_message(msg)
        return f"Email sent to {actual_email}"
    except Exception as e:
        return f"Failed to send email: {e}"

def universal_message_sender(app_name: str, contact_name: str, message: str):
    """
    Opens ANY app, searches for a contact, and sends a message.
    Assumes the app supports 'Ctrl+F' or 'Ctrl+N' to search contacts.
    """
    print(f"Attempting to send message via {app_name}...")
    
    # 1. Open the App dynamically
    try:
        # This finds 'whatsapp', 'telegram', 'discord' automatically
        app_open, _ = _get_app_opener()
        app_open(app_name, match_closest=True, output=False)
    except:
        return f"I couldn't find an app named {app_name} installed on this PC."

    # 2. Wait for it to open and focus
    time.sleep(5) # Give it time to load!
    
    # Try to focus the window
    if not focus_window(app_name):
        return f"Opened {app_name}, but couldn't focus on the window."

    # 3. The Universal "Search Contact" Move
    # Most apps use Ctrl+F (Find) or Ctrl+N (New Chat)
    # We try Ctrl+F first as it's most common for desktop apps
    pyautogui.hotkey('ctrl', 'f') 
    time.sleep(2.0)

    # 4. Type Contact Name & Select
    pyautogui.write(contact_name)
    time.sleep(4.0) # Wait for search results
    pyautogui.press('down')
    pyautogui.press('enter') # Select the top result
    time.sleep(5.0) # Wait for chat to open

    # 5. Type Message & Send
    # We use pyperclip to handle emojis or special characters better
    pyperclip.copy(message)
    pyautogui.hotkey('ctrl', 'v') # Paste message
    time.sleep(0.1)
    pyautogui.press('enter') # Send

    return f"Sent message to {contact_name} on {app_name}."

def open_app(app_name: str):
    try:
        app_open, _ = _get_app_opener()
        app_open(app_name, match_closest=True, output=False)
        return "Opened successfully"
    except:
        return f"Could not find {app_name}"

def close_app(app_name: str):
    try:
        _, app_close = _get_app_opener()
        app_close(app_name, match_closest=True, output=False)
        return "Closed successfully"
    except:
        return "Could not close app"

def _get_app_opener():
    """Lazy-imports AppOpener so startup is faster and resilient to permission issues."""
    from AppOpener import open as app_open, close as app_close
    return app_open, app_close

def _get_pywhatkit():
    """Lazy-imports pywhatkit so offline startup does not fail at import time."""
    import pywhatkit
    return pywhatkit

def google_search(query: str):
    _get_pywhatkit().search(query)
    return f"Searching for {query}"

def play_youtube(video_topic: str):
    _get_pywhatkit().playonyt(video_topic)
    return f"Playing {video_topic}"

def clean_downloads(downloads_dir: str = None):
    """Organizes files in the Downloads folder into categorized subfolders."""
    target_dir = downloads_dir or os.path.join(os.path.expanduser("~"), "Downloads")
    if not os.path.isdir(target_dir):
        return f"Downloads directory not found: {target_dir}"

    categories = {
        "Images": {".jpg", ".jpeg", ".png", ".gif", ".bmp", ".webp", ".svg", ".ico"},
        "Documents": {".pdf", ".doc", ".docx", ".txt", ".rtf", ".odt", ".xls", ".xlsx", ".csv", ".ppt", ".pptx", ".md"},
        "Videos": {".mp4", ".mkv", ".avi", ".mov", ".wmv", ".flv", ".webm"},
        "Audio": {".mp3", ".wav", ".flac", ".aac", ".ogg", ".m4a"},
        "Archives": {".zip", ".rar", ".7z", ".tar", ".gz"},
        "Installers": {".exe", ".msi", ".msix", ".bat", ".ps1"},
        "Code": {".py", ".js", ".ts", ".html", ".css", ".json", ".xml", ".cpp", ".c", ".java", ".sql"},
    }
    ext_to_category = {ext: cat for cat, exts in categories.items() for ext in exts}
    skip_exts = {".crdownload", ".tmp", ".part"}

    moved_counts = {}
    for entry in os.listdir(target_dir):
        src_path = os.path.join(target_dir, entry)
        if not os.path.isfile(src_path):
            continue
        if entry.startswith(".") or entry.lower() == "desktop.ini":
            continue

        stem, ext = os.path.splitext(entry)
        ext_lower = ext.lower()
        if ext_lower in skip_exts:
            continue

        category = ext_to_category.get(ext_lower, "Others")
        dest_folder = os.path.join(target_dir, category)
        os.makedirs(dest_folder, exist_ok=True)

        dest_path = os.path.join(dest_folder, entry)
        counter = 1
        while os.path.exists(dest_path):
            dest_path = os.path.join(dest_folder, f"{stem}_{counter}{ext}")
            counter += 1

        shutil.move(src_path, dest_path)
        moved_counts[category] = moved_counts.get(category, 0) + 1

    total = sum(moved_counts.values())
    if total == 0:
        return "Downloads folder is already organized."
    summary = ", ".join(f"{cat}: {count}" for cat, count in sorted(moved_counts.items()))
    return f"Organized {total} file(s) in Downloads ({summary})."

def get_battery():
    try:
        battery = psutil.sensors_battery()
        plugged = "Charging" if battery.power_plugged else "Discharging"
        return f"{battery.percent}% ({plugged})"
    except:
        return "Unknown status"

def focus_window(app_name: str):
    print(f"Looking for window: {app_name}...")
    try:
        windows = gw.getWindowsWithTitle(app_name)
        if windows:
            win = windows[0]
            if win.isMinimized:
                win.restore()
            win.activate()
            time.sleep(0.5)
            return True
        else:
            print(f"Window '{app_name}' not found.")
            return False
    except Exception as e:
        print(f"Focus Error: {e}")
        return False

def create_new_file(app_name: str):
    if not focus_window(app_name):
        if "code" in app_name.lower():
            focus_window("Visual Studio Code")
    print("Sending Ctrl+N...")
    pyautogui.hotkey('ctrl', 'n')
    return "New file created."

def write_code(code_content: str, app_name: str = "Visual Studio Code"):
    print(f"Writing code into {app_name}...")
    clean_code = code_content.replace("```python", "").replace("```", "").strip()
    pyperclip.copy(clean_code)
    
    if not focus_window(app_name):
        return f"I couldn't find the {app_name} window to paste into."

    if sys.platform == 'darwin':
        pyautogui.hotkey('command', 'v')
    else:
        pyautogui.hotkey('ctrl', 'v')
        
    return "Code pasted successfully."

def minimize_window(target: str):
    print(f"Minimizing: {target}...")
    target_lower = target.lower()
    if "all" in target_lower or "everything" in target_lower or "desktop" in target_lower:
        pyautogui.hotkey('win', 'd')
        return "All windows minimized. Showing Desktop."

    try:
        windows = gw.getWindowsWithTitle(target)
        if windows:
            win = windows[0]
            if not win.isMinimized:
                win.minimize()
                return f"Minimized {target}."
            else:
                return f"{target} is already minimized."
        else:
            return f"I couldn't find a window named {target}."
    except Exception as e:
        return f"Error minimizing: {e}"
 
def deep_work_mode(mode_type: str):
    """Sets up the PC environment for specific tasks like coding, studying, or relaxing."""
    print(f" [MACRO TRIGGERED] Setting up environment for: {mode_type}")
    mode = mode_type.lower()
    
    try:
        if "code" in mode or "coding" in mode or "developer" in mode:
            # 1. Sab kuch minimize kar do (Clean Slate)
            pyautogui.hotkey('win', 'd')
            time.sleep(1)
            
            # 2. VS Code kholo
            app_open, _ = _get_app_opener()
            app_open("Visual Studio Code", match_closest=True, output=False)
            time.sleep(2)
            
            # 3. Background mein focus music chalao
            _get_pywhatkit().playonyt("lofi hip hop radio - beats to relax/study to")
            
            return "Coding mode activated. Distractions minimized, VS Code is open, and Lo-Fi music is playing."
            
        elif "study" in mode or "focus" in mode:
            pyautogui.hotkey('win', 'd')
            time.sleep(1)
            _get_pywhatkit().playonyt("binaural beats for deep focus")
            return "Study mode activated. Desktop cleared and focus music started."
            
        else:
            return f"I don't have a pre-configured setup for '{mode_type}' mode yet."
            
    except Exception as e:
        return f"Failed to activate deep work mode: {e}"