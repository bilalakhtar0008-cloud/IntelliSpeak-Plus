import speech_recognition as sr
import os
import asyncio
import tempfile
import pygame
import edge_tts
from src.backend import core_engine

# Initialize Pygame mixer for audio playback
pygame.mixer.init()


def _play_audio_file(file_path: str):
    """Unloads prior audio, plays file_path completely via pygame.mixer, and deletes it."""
    try:
        try:
            pygame.mixer.music.stop()
            pygame.mixer.music.unload()
        except Exception:
            pass
        pygame.mixer.music.load(file_path)
        pygame.mixer.music.play()
        while pygame.mixer.music.get_busy():
            pygame.time.Clock().tick(10)
    finally:
        try:
            pygame.mixer.music.unload()
        except Exception:
            pass
        try:
            os.remove(file_path)
        except OSError:
            pass


# --- VOICE ENGINE (EDGE TTS) ---
def speak(text):
    print(f"AI: {text}")
    temp_path = None
    try:
        voice = (os.getenv("TTS_VOICE") or "en-IN-PrabhatNeural").strip()
        rate = (os.getenv("TTS_RATE") or "+0%").strip()
        pitch = (os.getenv("TTS_PITCH") or "+0Hz").strip()

        fd, temp_path = tempfile.mkstemp(prefix="tts_", suffix=".mp3")
        os.close(fd)

        async def _generate_audio():
            communicate = edge_tts.Communicate(text, voice, rate=rate, pitch=pitch)
            await communicate.save(temp_path)

        asyncio.run(_generate_audio())
        _play_audio_file(temp_path)
        temp_path = None

    except Exception as e:
        if temp_path and os.path.exists(temp_path):
            try:
                os.remove(temp_path)
            except OSError:
                pass
        print(f"VOICE ERROR: {e}")
        print("Fallback: Speech failed.")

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

    while True:
        try:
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