import speech_recognition as sr
import os
import io
import re
import time
import queue
import threading
import asyncio
import pygame
import edge_tts
from src.backend import core_engine

_SENTENCE_SPLIT_RE = re.compile(r'(?<=[.!?।])\s+')
_MARKDOWN_STRIP_RE = re.compile(r'[*#`]+')
_tts_state_lock = threading.Lock()
_active_stop_event = None
is_speaking = False


def stop_speaking():
    """Interrupts any active TTS synthesis and playback cleanly."""
    global is_speaking
    with _tts_state_lock:
        if _active_stop_event is not None:
            _active_stop_event.set()
        is_speaking = False
    try:
        if pygame.mixer.get_init():
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
    except Exception:
        pass


def _split_sentences(text: str):
    """Strips markdown symbols and splits text into speakable sentences."""
    cleaned = _MARKDOWN_STRIP_RE.sub("", text or "")
    cleaned = re.sub(r"\s+", " ", cleaned).strip()
    if not cleaned:
        return []
    return [s.strip() for s in _SENTENCE_SPLIT_RE.split(cleaned) if s.strip()]


async def _stream_to_bytesio(sentence: str, voice: str, rate: str, pitch: str, stop_event: threading.Event):
    """Streams edge-tts MP3 chunks for one sentence into an in-memory BytesIO buffer."""
    communicate = edge_tts.Communicate(sentence, voice, rate=rate, pitch=pitch)
    buf = io.BytesIO()
    async for chunk in communicate.stream():
        if stop_event.is_set():
            return None
        if chunk.get("type") == "audio" and chunk.get("data"):
            buf.write(chunk["data"])
    if buf.tell() == 0:
        raise RuntimeError("Empty audio stream returned by edge-tts")
    buf.seek(0)
    return buf


def _play_audio_buffer(buf: io.BytesIO, stop_event: threading.Event):
    """Plays an in-memory MP3 BytesIO buffer via pygame.mixer and cleans up."""
    try:
        if not pygame.mixer.get_init() or stop_event.is_set():
            return
        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        except Exception:
            pass
        pygame.mixer.music.load(buf, "mp3")
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            if stop_event.is_set():
                pygame.mixer.music.stop()
                break
            time.sleep(0.04)
    finally:
        try:
            if pygame.mixer.get_init():
                pygame.mixer.music.unload()
        except Exception:
            pass
        try:
            buf.close()
        except Exception:
            pass


# --- VOICE ENGINE (PIPELINED IN-MEMORY EDGE TTS) ---
def speak(text):
    global _active_stop_event, is_speaking
    print(f"AI: {text}")
    sentences = _split_sentences(text)
    if not sentences:
        is_speaking = False
        return

    stop_event = threading.Event()
    with _tts_state_lock:
        if _active_stop_event is not None:
            _active_stop_event.set()
        _active_stop_event = stop_event
        is_speaking = True

    voice = (os.getenv("TTS_VOICE") or "en-IN-PrabhatNeural").strip()
    rate = (os.getenv("TTS_RATE") or "+0%").strip()
    pitch = (os.getenv("TTS_PITCH") or "+0Hz").strip()

    audio_queue = queue.Queue()

    def _producer():
        loop = asyncio.new_event_loop()
        asyncio.set_event_loop(loop)
        try:
            for sentence in sentences:
                if stop_event.is_set():
                    break
                buf = None
                try:
                    buf = loop.run_until_complete(
                        _stream_to_bytesio(sentence, voice, rate, pitch, stop_event)
                    )
                except Exception as err:
                    print(f"[TTS Warning] Synthesis failed for sentence ({err}), retrying default voice")
                    try:
                        buf = loop.run_until_complete(
                            _stream_to_bytesio(sentence, "en-IN-PrabhatNeural", "+0%", "+0Hz", stop_event)
                        )
                    except Exception as fallback_err:
                        print(f"VOICE ERROR: {fallback_err}")
                        buf = None

                if buf is not None and not stop_event.is_set():
                    audio_queue.put(buf)
        finally:
            try:
                loop.close()
            except Exception:
                pass
            audio_queue.put(None)

    worker = threading.Thread(target=_producer, daemon=True)
    worker.start()

    try:
        if not pygame.mixer.get_init():
            pygame.mixer.init()

        while True:
            buf = audio_queue.get()
            if buf is None:
                break
            if stop_event.is_set():
                try:
                    buf.close()
                except Exception:
                    pass
                continue
            _play_audio_buffer(buf, stop_event)
    except Exception as e:
        stop_event.set()
        print(f"VOICE ERROR: {e}")
        print("Fallback: Speech failed.")
    finally:
        stop_event.set()
        worker.join(timeout=1.0)
        with _tts_state_lock:
            if _active_stop_event is stop_event:
                _active_stop_event = None
                is_speaking = False

# --- WAKE WORD LISTENER ---
def listen_for_wake_word():
    recognizer = sr.Recognizer()
    
    # Setup Microphone
    try:
        mic = sr.Microphone()
    except Exception:
        print("CRITICAL ERROR: No Microphone Found!")
        return

    # Calibrate ambient noise (runs only once at startup)
    print("\n------------------------------------------------")
    print("CALIBRATING SILENCE... (Please stay quiet)")
    with mic as source:
        recognizer.adjust_for_ambient_noise(source, duration=3)
        recognizer.energy_threshold += 400
        recognizer.dynamic_energy_threshold = True 
    print("CALIBRATION COMPLETE.")
    print("WAITING FOR: 'Hey SYSTEM'...")
    print("------------------------------------------------")
    print("[Audio Debug] Wake-word listener active")

    while True:
        try:
            while is_speaking:
                time.sleep(0.05)

            with mic as source:
                try:
                    print("Waiting for wake word...", end="\r")
                    audio = recognizer.listen(source, timeout=1, phrase_time_limit=4)
                except sr.WaitTimeoutError:
                    continue 

            # Process Wake Word
            try:
                text = recognizer.recognize_google(audio).lower()
                
                if "hey system" in text or "system" in text:
                    print(f"\nWAKE WORD HEARD: '{text}'")
                    speak("Yes?")
                    
                    # Enter continuous conversation loop
                    in_conversation = True
                    while in_conversation:
                        in_conversation = listen_for_command(recognizer, mic)
                    
                    print("\n------------------------------------------------")
                    print("Back to Wake Word Loop...")
                
            except sr.UnknownValueError:
                pass
            except sr.RequestError:
                print("\nInternet Error during Wake Word check.")

        except KeyboardInterrupt:
            break
        except Exception as e:
            print(f"\nLOOP ERROR: {e}")

# --- COMMAND LISTENER ---
def listen_for_command(recognizer, mic):
    while is_speaking:
        time.sleep(0.05)

    print(">> LISTENING FOR COMMAND (Continuous Mode)...")
    
    try:
        with mic as source:
            # Listen for user command
            audio = recognizer.listen(source, timeout=5, phrase_time_limit=10)
        
        print(">> PROCESSING...")
        try:
            user_text = recognizer.recognize_google(audio).lower()
            print(f"YOU SAID: {user_text}")
            core_engine.live_chat_log.append({"sender": "user", "text": user_text}) 
            # Check for exit commands to break the loop
            if "exit" in user_text or "bye" in user_text or "go to sleep" in user_text:
                speak("Goodbye.")
                return False 
            
            # Process normal command through the AI Brain
            if core_engine.chat_session:
                reply = core_engine.ask_brain(user_text)
                if hasattr(core_engine, 'live_chat_log'):
                    core_engine.live_chat_log.append({"sender": "ai", "text": reply})
                    speak(reply)
            else:
                speak("Brain not connected.")
            
            # Return True to keep the loop going
            return True 

        except sr.UnknownValueError:
            speak("I didn't catch that.")
            return True 
            
    except sr.WaitTimeoutError:
        # Handle silence gracefully
        print(">> (Silence)... Listening again.")
        return True 
        
    except Exception as e:
        print(f"COMMAND ERROR: {e}")
        return False