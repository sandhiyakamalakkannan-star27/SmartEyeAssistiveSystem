import tkinter as tk
from reader import start_reader_loop
from mouse import start_mouse_loop
from tts import safe_speak

def launch_gui():
    root=tk.Tk(); root.title("Smart Eye-Blink Assistive System")
    root.geometry("400x200")
    tk.Label(root,text="Assistive System Control",font=("Arial",14)).pack(pady=10)
    tk.Button(root,text="Start Reader",command=lambda: safe_speak("Starting reader") or start_reader_loop()).pack(pady=5)
    tk.Button(root,text="Start Mouse",command=lambda: safe_speak("Starting mouse") or start_mouse_loop()).pack(pady=5)
    tk.Button(root,text="Exit",command=root.destroy).pack(pady=20)
    root.mainloop()
