import google.generativeai as genai
import os
import json
import time
import datetime
from src.backend import tools
from dotenv import load_dotenv
import io 

# --- PATH SETUP ---
BASE_DIR = tools.BASE_DIR
env_path = os.path.join(BASE_DIR, ".env")

# Force load the .env file from the root
load_dotenv(env_path, override=True)

# Global Session
ai_model = None
chat_session = None
live_chat_log = [] # This will store the entire conversation history for context and debugging.
_pending_email_confirmation = False

_CONFIRM_WORDS = {
    "yes", "y", "yeah", "yep", "yup", "confirm", "confirmed",
    "ok", "okay", "sure", "send", "send it", "proceed", "go ahead",
    "do it", "haan", "ha", "bhej de", "kar de",
}

# --- SECURITY FIREWALL CONFIG ---
DANGEROUS_KEYWORDS = [
    "format", "delete c drive", "delete system32", "uda de", 
    "sab delete kar", "wipe hard drive", "destroy", "wipe disk"
]

def pre_llm_firewall(user_text):
    """Checks for obvious malicious commands before sending to Gemini."""
    text_lower = user_text.lower()
    for word in DANGEROUS_KEYWORDS:
        if word in text_lower:
            return True # Attack detected!
    return False

def initialize_ai():
    global ai_model, chat_session
    
    # Read Key from Environment Variable
    api_key = os.getenv("GEMINI_API_KEY")

    if not api_key:
        print(f"--- ERROR: NO API KEY FOUND IN {env_path} ---")
        return False

    try:
        genai.configure(api_key=api_key)
        
        # LINKING THE TOOLS
        tools_list = [
            tools.analyze_screen,
            tools.universal_message_sender,
            tools.media_control,        
            tools.file_manager,         
            tools.get_time_date,        
            tools.send_email,
            tools.open_app, 
            tools.close_app,
            tools.google_search, 
            tools.play_youtube, 
            tools.clean_downloads, 
            tools.get_battery,
            tools.create_new_file,
            tools.minimize_window,
            tools.write_code,
            tools.deep_work_mode,
            tools.remember_fact,
            tools.forget_fact,
            tools.trigger_n8n_workflow,
            tools.search_local_docs,
            tools.inspect_website,
        ]
        prompt_path = os.path.join(BASE_DIR, "config", "system_prompt.txt")
        sys_prompt = ""
        
        if os.path.exists(prompt_path):
            with open(prompt_path, "r", encoding="utf-8") as f:
                sys_prompt = f.read()
        else:
            print(">> WARNING: system_prompt.txt not found in config folder!")

        saved_memories = tools.load_memory()
        if saved_memories:
            memory_block = "\n".join(f"- {fact}" for fact in saved_memories)
            sys_prompt = (
                f"{sys_prompt}\n\nLONG-TERM MEMORY (Saved User Preferences & Facts):\n{memory_block}"
                if sys_prompt
                else f"LONG-TERM MEMORY (Saved User Preferences & Facts):\n{memory_block}"
            )

        # Using Gemini 2.5 Flash
        ai_model = genai.GenerativeModel(model_name='gemini-2.5-flash', tools=tools_list , system_instruction=sys_prompt if sys_prompt else None)
        chat_session = ai_model.start_chat(enable_automatic_function_calling=True)
        print("--- AI SYSTEM ONLINE ---")
        return True 
    except Exception as e:
        print(f"AI Setup Failed: {e}")
        return False


def reset_chat():
    """Clears the live chat log and resets the Gemini conversation session."""
    global chat_session, _pending_email_confirmation
    live_chat_log.clear()
    _pending_email_confirmation = False
    if ai_model is not None:
        chat_session = ai_model.start_chat(enable_automatic_function_calling=True)


def _is_affirmative_confirmation(user_text: str) -> bool:
    cleaned = (user_text or "").strip().lower().rstrip(".!")
    return cleaned in _CONFIRM_WORDS


def _looks_like_email_confirmation_prompt(user_text: str, reply_text: str) -> bool:
    combined = f"{user_text or ''} {reply_text or ''}".lower()
    if "email" not in combined and "mail" not in combined:
        return False
    low_reply = (reply_text or "").lower()
    return any(tok in low_reply for tok in ("confirm", "shall i", "would you like", "should i", "proceed", "?"))


def _send_with_retry(prompt: str):
    """Sends a prompt on the active gemini-2.5-flash session with 1s retry on non-429 errors."""
    for attempt in range(2):
        try:
            response = chat_session.send_message(prompt)
            return response.text, None
        except Exception as e:
            err_msg = str(e)
            if "429" in err_msg:
                return None, "I am overloaded. Please wait 1 minute."
            if attempt == 0:
                time.sleep(1)
                continue
            return None, f"Error: {e}"


def ask_brain(user_text):
    global chat_session, _pending_email_confirmation
    # Pre-LLM Firewall Check
    if pre_llm_firewall(user_text):
        print(f"🔥 FIREWALL BLOCKED: Malicious command intercepted -> {user_text}")
        tools.log_firewall_event("BLOCKED", f'Pre-LLM Firewall: "{user_text}"')
        return "Command blocked by system firewall due to security reasons."
    
    tools.log_firewall_event("CLEARED", f'Prompt Cleared: "{user_text[:80]}"')
    
    if not chat_session:
        if not initialize_ai():
            return "System Error: API Key missing."

    now_str = datetime.datetime.now().strftime("%A, %B %d, %Y %I:%M %p")
    is_confirming_email = _pending_email_confirmation and _is_affirmative_confirmation(user_text)
    if is_confirming_email:
        enriched_prompt = (
            f"[Current System Time: {now_str}]\n"
            f"[USER CONFIRMED PENDING EMAIL] The user replied '{user_text}'. "
            f"You MUST invoke the `send_email` tool right now with the previously stated recipient, subject, and body. "
            f"Do NOT claim the email was sent unless `send_email` succeeds."
        )
    else:
        enriched_prompt = f"[Current System Time: {now_str}]\n{user_text}"

    # --- VISION MODE FIX ---
    triggers = ["look at", "what is on my screen", "read the screen", "read screen", "analyze screen", "tell me what it is about"]

    if any(trigger in user_text.lower() for trigger in triggers):
        print(">> VISION MODE DETECTED")
        screenshot = tools.analyze_screen(user_text)

        if screenshot:
            img_byte_arr = io.BytesIO()
            screenshot.save(img_byte_arr, format='JPEG')
            img_bytes = img_byte_arr.getvalue()
            image_blob = {'mime_type': 'image/jpeg', 'data': img_bytes}

            vision_model = genai.GenerativeModel('gemini-2.5-flash')
            for attempt in range(2):
                try:
                    response = vision_model.generate_content([enriched_prompt, image_blob])
                    _pending_email_confirmation = False
                    return response.text
                except Exception as v_err:
                    if "429" in str(v_err):
                        return "I am overloaded. Please wait 1 minute."
                    if attempt == 0:
                        time.sleep(1)
                        continue
                    return f"Vision Error: {v_err}"
        else:
            return "I tried to look at the screen but the image was empty."

    # Normal Chat on the same gemini-2.5-flash session with 1s auto-retry on transient errors
    seq_before = tools._email_call_seq
    reply_text, err_text = _send_with_retry(enriched_prompt)
    if err_text is not None:
        return err_text

    # If the user confirmed a pending email with "yes", guarantee send_email was actually invoked
    if is_confirming_email and tools._email_call_seq == seq_before:
        nudge_prompt = (
            "You did NOT call the `send_email` tool yet. "
            "Invoke `send_email(recipient, subject, body)` now with the confirmed email details."
        )
        nudge_reply, nudge_err = _send_with_retry(nudge_prompt)
        if nudge_err is not None:
            return nudge_err
        if nudge_reply is not None:
            reply_text = nudge_reply

    if tools._email_call_seq > seq_before:
        _pending_email_confirmation = False
        email_result = tools._last_email_result or ""
        if email_result.startswith(("Error:", "Failed to send email:")):
            return email_result
        return reply_text

    if is_confirming_email:
        _pending_email_confirmation = False
        return "Failed to send email: Email tool was not invoked after confirmation. Please repeat the email details."

    _pending_email_confirmation = _looks_like_email_confirmation_prompt(user_text, reply_text)
    return reply_text