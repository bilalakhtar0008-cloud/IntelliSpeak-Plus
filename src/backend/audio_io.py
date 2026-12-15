import speech_recognition as sr
import os
import asyncio
import pygame
import edge_tts
from src.backend import core_engine

# Initialize Pygame mixer for audio playback
pygame.mixer.init()

# --- VOICE ENGINE (EDGE TTS) ---
def speak(text):
    print(f"AI: {text}") 
    try:
        # Define voice model and temporary file name
        VOICE = 'en-IN-PrabhatNeural' 
        OUTPUT_FILE = "temp_audio.mp3"

        # Async function to generate and save audio from cloud
        async def _generate_audio():
            communicate = edge_tts.Communicate(text, VOICE)
            await communicate.save(OUTPUT_FILE)

        # Execute async generation synchronously
        asyncio.run(_generate_audio())

        # Load and play the generated audio
        pygame.mixer.music.load(OUTPUT_FILE)
        pygame.mixer.music.play()

        # Wait until audio finishes playing before proceeding
        while pygame.mixer.music.get_busy():
             pygame.time.Clock().tick(10)
                        
        # Cleanup audio file to save space and prevent permission errors
        pygame.mixer.music.unload()
        try:
             os.remove(OUTPUT_FILE)
        except OSError:
             pass

    except Exception as e:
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