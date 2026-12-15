import os
import shutil
import datetime
import smtplib
import ssl
import time
import webbrowser
import psutil
import pyautogui
import pygetwindow as gw
import pyperclip
import sys
import json
import csv
import re
import threading
import urllib.request
import urllib.error
from email.message import EmailMessage
from html.parser import HTMLParser
import PIL.ImageGrab  # For Screen Vision

# --- CONFIG & HELPERS ---
if getattr(sys, 'frozen', False):
    BASE_DIR = os.path.dirname(sys.executable)
else:
    BASE_DIR = os.path.abspath(os.path.join(os.path.dirname(__file__), '..', '..'))

CONFIG_FILE = os.path.join(BASE_DIR, "config", "config.json")
CONTACTS_FILE = os.path.join(BASE_DIR, "config", "contacts.json")
FIREWALL_LOG_FILE = os.path.join(BASE_DIR, "config", "firewall_logs.json")
MEMORY_FILE = os.path.join(BASE_DIR, "config", "memory.json")
_firewall_lock = threading.Lock()
_memory_lock = threading.Lock()
_email_call_seq = 0
_last_email_result = None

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


def load_memory():
    """Loads saved long-term memory facts from config/memory.json."""
    with _memory_lock:
        if not os.path.exists(MEMORY_FILE):
            return []
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            if isinstance(data, list):
                return [str(item).strip() for item in data if str(item).strip()]
            return []
        except Exception:
            return []


def remember_fact(fact: str):
    """Saves a lasting user preference or fact into long-term memory (config/memory.json)."""
    clean_fact = (fact or "").strip()
    if not clean_fact:
        return "Cannot remember an empty fact."

    with _memory_lock:
        os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
        facts = []
        if os.path.exists(MEMORY_FILE):
            try:
                with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                    data = json.load(f)
                    if isinstance(data, list):
                        facts = [str(item).strip() for item in data if str(item).strip()]
            except Exception:
                facts = []

        if any(existing.lower() == clean_fact.lower() for existing in facts):
            return f"Already remembered: {clean_fact}"

        facts.append(clean_fact)
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(facts, f, indent=4)

    return f"Remembered: {clean_fact}"


def forget_fact(keyword: str):
    """Removes any saved long-term memory facts matching the given keyword."""
    clean_kw = (keyword or "").strip().lower()
    if not clean_kw:
        return "Please provide a keyword to forget."

    with _memory_lock:
        if not os.path.exists(MEMORY_FILE):
            return "No saved memories found."
        try:
            with open(MEMORY_FILE, "r", encoding="utf-8") as f:
                data = json.load(f)
            facts = [str(item).strip() for item in data if str(item).strip()] if isinstance(data, list) else []
        except Exception:
            facts = []

        kept = [item for item in facts if clean_kw not in item.lower()]
        removed_count = len(facts) - len(kept)
        if removed_count == 0:
            return f"No saved facts matched '{keyword}'."

        os.makedirs(os.path.dirname(MEMORY_FILE), exist_ok=True)
        with open(MEMORY_FILE, "w", encoding="utf-8") as f:
            json.dump(kept, f, indent=4)

    return f"Forgot {removed_count} memory item(s) matching '{keyword}'."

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


def send_email(recipient: str, subject: str, body: str):
    """Sends a real email via Gmail STARTTLS (port 587) using GMAIL_USER and GMAIL_PASS from .env."""
    global _email_call_seq, _last_email_result
    _email_call_seq += 1

    sender = (os.getenv("GMAIL_USER") or "").strip()
    password = (os.getenv("GMAIL_PASS") or "").replace(" ", "").strip()
    if not sender or not password:
        result = "Error: GMAIL_USER or GMAIL_PASS is not configured in .env."
        _last_email_result = result
        return result

    clean_recipient = (recipient or "").strip()
    if "@" in clean_recipient:
        to_email = clean_recipient
    else:
        contacts = load_contacts()
        normalized_contacts = {k.lower().strip(): v for k, v in contacts.items()}
        to_email = normalized_contacts.get(clean_recipient.lower(), "")

    if not to_email:
        result = f"Failed to send email: Contact '{clean_recipient}' not found in contacts.json."
        print(f"[Email Error] {result}")
        _last_email_result = result
        return result

    msg = EmailMessage()
    msg["From"] = sender
    msg["To"] = to_email
    msg["Subject"] = subject
    msg.set_content(body)

    context = ssl.create_default_context()
    try:
        with smtplib.SMTP("smtp.gmail.com", 587, timeout=15) as server:
            server.ehlo()
            server.starttls(context=context)
            server.ehlo()
            server.login(sender, password)
            server.send_message(msg)
        result = f"Email successfully sent to {to_email}."
        _last_email_result = result
        return result
    except smtplib.SMTPAuthenticationError as e:
        print(f"[Email Auth Error] {e}")
        result = f"Failed to send email: {e}"
        _last_email_result = result
        return result
    except Exception as e:
        print(f"[Email Error] {e}")
        result = f"Failed to send email: {e}"
        _last_email_result = result
        return result

def universal_message_sender(app_name: str, contact_name: str, message: str):
    """
    Automates personal WhatsApp or Instagram Web/Desktop messaging.
    Other platforms (Telegram, Slack, Discord, Email) must use trigger_n8n_workflow.
    """
    app_lower = (app_name or "").lower().strip()
    is_whatsapp = "whatsapp" in app_lower
    is_instagram = "instagram" in app_lower
    if not (is_whatsapp or is_instagram):
        return (
            f"universal_message_sender only supports personal WhatsApp and Instagram messaging, "
            f"not '{app_name}'. Use trigger_n8n_workflow instead."
        )

    print(f"Attempting to send message via {app_name}...")

    # 1. Open WhatsApp desktop app or Instagram (desktop app / web fallback)
    opened_via_browser = False
    if is_instagram and "web" in app_lower:
        webbrowser.open("https://www.instagram.com/direct/inbox/")
        opened_via_browser = True
    else:
        try:
            app_open, _ = _get_app_opener()
            app_open(app_name, match_closest=True, output=False)
        except Exception:
            if is_instagram:
                webbrowser.open("https://www.instagram.com/direct/inbox/")
                opened_via_browser = True
            else:
                return f"I couldn't find an app named {app_name} installed on this PC."

    # 2. Wait for it to open and focus
    time.sleep(5)
    focus_target = "Instagram" if opened_via_browser else app_name
    if not focus_window(focus_target):
        return f"Opened {app_name}, but couldn't focus on the window."

    # 3. Search contact
    pyautogui.hotkey('ctrl', 'f')
    time.sleep(2.0)

    # 4. Type Contact Name & Select
    pyautogui.write(contact_name)
    time.sleep(4.0)
    pyautogui.press('down')
    pyautogui.press('enter')
    time.sleep(5.0)

    # 5. Type Message & Send
    pyperclip.copy(message)
    pyautogui.hotkey('ctrl', 'v')
    time.sleep(0.1)
    pyautogui.press('enter')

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


def _http_post_json(url: str, payload: dict, timeout: int = 15):
    """Sends an HTTP POST with JSON payload using requests or urllib fallback."""
    try:
        import requests
        resp = requests.post(url, json=payload, timeout=timeout)
        return resp.status_code, resp.text
    except ImportError:
        body = json.dumps(payload).encode("utf-8")
        req = urllib.request.Request(
            url,
            data=body,
            headers={"Content-Type": "application/json", "User-Agent": "IntelliSpeak+/2.0"},
            method="POST",
        )
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            return resp.status, resp.read().decode("utf-8", errors="replace")


def _http_get_text(url: str, timeout: int = 10):
    """Fetches URL HTML text using requests or urllib fallback."""
    headers = {"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) IntelliSpeak+/2.0"}
    try:
        import requests
        resp = requests.get(url, headers=headers, timeout=timeout)
        resp.raise_for_status()
        return resp.text
    except ImportError:
        req = urllib.request.Request(url, headers=headers, method="GET")
        with urllib.request.urlopen(req, timeout=timeout) as resp:
            charset = resp.headers.get_content_charset() or "utf-8"
            return resp.read().decode(charset, errors="replace")


def trigger_n8n_workflow(
    action: str,
    recipient: str = "",
    subject: str = "",
    content: str = "",
    extra_json: str = "{}",
):
    """Triggers a cloud/workspace automation in n8n via HTTP POST to N8N_WEBHOOK_URL."""
    webhook_url = os.getenv("N8N_WEBHOOK_URL", "").strip()
    if not webhook_url:
        return "N8N_WEBHOOK_URL is not configured. Add it in System Settings or .env."

    try:
        parsed_extra = json.loads(extra_json) if extra_json else {}
    except Exception:
        parsed_extra = {"raw_extra": extra_json}

    body = {
        "action": action,
        "recipient": recipient,
        "subject": subject,
        "content": content,
        "extra": parsed_extra,
    }

    try:
        status_code, resp_text = _http_post_json(webhook_url, body, timeout=15)
        snippet = (resp_text or "").strip()[:500]
        if 200 <= status_code < 300:
            return f"n8n workflow '{action}' triggered (HTTP {status_code}). Response: {snippet or 'OK'}"
        return f"n8n webhook returned HTTP {status_code}: {snippet}"
    except Exception as e:
        return f"Failed to trigger n8n workflow: {e}"


def _extract_pdf_text(file_path: str):
    """Extracts text from a PDF using pypdf if installed, otherwise plain-text decode."""
    try:
        from pypdf import PdfReader
        reader = PdfReader(file_path)
        pages = [page.extract_text() or "" for page in reader.pages[:25]]
        return "\n".join(pages)
    except ImportError:
        with open(file_path, "rb") as f:
            raw = f.read(512_000)
        return raw.decode("utf-8", errors="ignore")
    except Exception:
        return ""


def _search_local_docs_in(query: str, docs_dir: str):
    """Searches .txt, .md, .py, and .pdf files inside docs_dir for matching keywords."""
    clean_query = (query or "").strip()
    if not clean_query:
        return "Please provide a search query."
    if not os.path.isdir(docs_dir):
        return f"Documents directory not found: {docs_dir}"

    keywords = [kw for kw in re.split(r"\s+", clean_query.lower()) if kw]
    allowed_exts = {".txt", ".md", ".py", ".pdf"}
    skip_dirs = {".git", "__pycache__", "node_modules", "venv", ".venv"}
    matches = []
    scanned = 0
    max_files = 400

    for root, dirs, files in os.walk(docs_dir):
        dirs[:] = [d for d in dirs if not d.startswith(".") and d not in skip_dirs]
        for fname in files:
            if scanned >= max_files:
                break
            ext = os.path.splitext(fname)[1].lower()
            if ext not in allowed_exts:
                continue
            fpath = os.path.join(root, fname)
            scanned += 1
            try:
                if os.path.getsize(fpath) > 2_000_000:
                    continue
                if ext == ".pdf":
                    text = _extract_pdf_text(fpath)
                else:
                    with open(fpath, "r", encoding="utf-8", errors="ignore") as f:
                        text = f.read(200_000)
            except Exception:
                continue

            if not text:
                continue
            text_lower = text.lower()
            hit_pos = -1
            score = 0
            for kw in keywords:
                idx = text_lower.find(kw)
                if idx != -1:
                    score += 1
                    if hit_pos == -1 or idx < hit_pos:
                        hit_pos = idx

            if score > 0:
                start = max(0, hit_pos - 60)
                end = min(len(text), hit_pos + 160)
                snippet = re.sub(r"\s+", " ", text[start:end]).strip()
                rel_path = os.path.relpath(fpath, docs_dir)
                matches.append((score, rel_path, snippet))

        if scanned >= max_files:
            break

    if not matches:
        return f"No matching documents found in {docs_dir} for '{clean_query}'."

    matches.sort(key=lambda item: (-item[0], item[1]))
    lines = [f"Found {len(matches)} matching document(s) for '{clean_query}':"]
    for _, rel_path, snippet in matches[:5]:
        lines.append(f"- {rel_path}: ...{snippet}...")
    return "\n".join(lines)


def search_local_docs(query: str):
    """Searches .txt, .md, .py, and .pdf files in the user's Documents folder for keywords."""
    docs_dir = os.path.join(os.path.expanduser("~"), "Documents")
    return _search_local_docs_in(query, docs_dir)


class _WebsiteInspectorParser(HTMLParser):
    """Lightweight HTML parser extracting title, meta description, and script/link references."""

    def __init__(self):
        super().__init__()
        self._in_title = False
        self.title_parts = []
        self.meta_description = ""
        self.script_srcs = []
        self.link_hrefs = []
        self.generator = ""

    def handle_starttag(self, tag, attrs):
        tag_lower = tag.lower()
        attr_map = {k.lower(): (v or "") for k, v in attrs}
        if tag_lower == "title":
            self._in_title = True
        elif tag_lower == "meta":
            name = attr_map.get("name", "").lower()
            prop = attr_map.get("property", "").lower()
            content = attr_map.get("content", "").strip()
            if name == "description" and content and not self.meta_description:
                self.meta_description = content
            elif prop == "og:description" and content and not self.meta_description:
                self.meta_description = content
            elif name == "generator" and content and not self.generator:
                self.generator = content
        elif tag_lower == "script":
            src = attr_map.get("src", "").strip()
            if src:
                self.script_srcs.append(src)
        elif tag_lower == "link":
            href = attr_map.get("href", "").strip()
            if href:
                self.link_hrefs.append(href)

    def handle_endtag(self, tag):
        if tag.lower() == "title":
            self._in_title = False

    def handle_data(self, data):
        if self._in_title:
            self.title_parts.append(data)


def inspect_website(url: str):
    """Fetches a webpage's HTML and returns its title, meta description, and detected frontend stack."""
    target_url = (url or "").strip()
    if not target_url:
        return "Please provide a website URL."
    if not target_url.startswith(("http://", "https://")):
        target_url = f"https://{target_url}"

    try:
        html = _http_get_text(target_url, timeout=10)
    except Exception as e:
        return f"Failed to fetch {target_url}: {e}"

    parser = _WebsiteInspectorParser()
    try:
        parser.feed(html)
    except Exception:
        pass

    title = re.sub(r"\s+", " ", "".join(parser.title_parts)).strip() or "N/A"
    description = parser.meta_description or "N/A"

    html_lower = html.lower()
    asset_blob = " ".join(parser.script_srcs + parser.link_hrefs).lower()
    signatures = [
        ("Next.js", ["__next_data__", "/_next/static", "next.js"]),
        ("Nuxt", ["__nuxt__", "/_nuxt/", "nuxt"]),
        ("React", ["data-reactroot", "react-dom", "react.production", "/react@"]),
        ("Vue.js", ["data-v-", "vue.global", "vue.runtime", "/vue@"]),
        ("Angular", ["ng-version", "angular.min.js", "@angular/"]),
        ("Svelte", ["__svelte", "svelte"]),
        ("Tailwind CSS", ["tailwindcss", "cdn.tailwindcss.com"]),
        ("Bootstrap", ["bootstrap.min.css", "bootstrap.bundle", "bootstrap.min.js"]),
        ("jQuery", ["jquery.min.js", "jquery-"]),
        ("Vite", ["/@vite/client", "vite"]),
        ("WordPress", ["wp-content/", "wp-includes/", "wordpress"]),
        ("GSAP", ["gsap.min.js", "gsap"]),
        ("Three.js", ["three.min.js", "three.module.js"]),
    ]

    detected = []
    for label, markers in signatures:
        if any(m in html_lower or m in asset_blob for m in markers):
            detected.append(label)
    if parser.generator and parser.generator not in detected:
        detected.append(f"Generator: {parser.generator}")

    scripts_preview = ", ".join(parser.script_srcs[:8]) if parser.script_srcs else "None detected"
    frameworks_str = ", ".join(detected) if detected else "None clearly detected"

    return (
        f"URL: {target_url}\n"
        f"Title: {title}\n"
        f"Meta Description: {description}\n"
        f"Detected Frameworks/Tech: {frameworks_str}\n"
        f"Scripts ({len(parser.script_srcs)}): {scripts_preview}"
    )