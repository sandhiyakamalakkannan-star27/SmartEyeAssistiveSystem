import threading
from gui import launch_gui
from voice import start_voice_listener
from config import current_mode, mode_lock
from tts import safe_speak
from db import insert_log

def main():
    insert_log("System", "Assistive System Started")
    safe_speak("Welcome to the Smart Eye-Blink Assistive System")

    voice_thread = threading.Thread(target=start_voice_listener, daemon=True)
    voice_thread.start()

    launch_gui()

    safe_speak("System shutting down")
    insert_log("System", "Assistive System Stopped")

if __name__ == "__main__":
    main()
