import cv2, pyautogui
from vision import detector, predictor, eye_aspect_ratio
from config import mode_lock, current_mode
from tts import speak_dual

def start_mouse_loop():
    global current_mode
    with mode_lock: current_mode="mouse"
    speak_dual("Hands-free mouse started.","கைகள் இல்லாத மவுஸ் தொடங்கியது.")
    cap=cv2.VideoCapture(0)
    if not cap.isOpened():
        speak_dual("Camera not found.","கேமரா கிடைக்கவில்லை."); current_mode="idle"; return

    prev_x=prev_y=0; alpha=0.2; blink_count=0; frame_count=0
    while current_mode=="mouse":
        ret, frame=cap.read(); frame=cv2.flip(frame,1)
        gray=cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        faces=detector(gray)
        for face in faces:
            lm=predictor(gray,face)
            le=[(lm.part(i).x,lm.part(i).y) for i in range(36,42)]
            re=[(lm.part(i).x,lm.part(i).y) for i in range(42,48)]
            ear=(eye_aspect_ratio(le)+eye_aspect_ratio(re))/2.0
            if ear<0.25: frame_count+=1
            else:
                if frame_count>=3:
                    blink_count+=1
                    if blink_count==2: pyautogui.click(); blink_count=0
                frame_count=0
            nose=(lm.part(30).x,lm.part(30).y)
            sx,sy=pyautogui.size()
            screen_x=sx*nose[0]/frame.shape[1]; screen_y=sy*nose[1]/frame.shape[0]
            curr_x=int(prev_x*(1-alpha)+screen_x*alpha); curr_y=int(prev_y*(1-alpha)+screen_y*alpha)
            pyautogui.moveTo(curr_x,curr_y); prev_x,prev_y=curr_x,curr_y
        cv2.imshow("Mouse",frame)
        if cv2.waitKey(1)&0xFF==ord('q'): break
    cap.release(); cv2.destroyAllWindows(); current_mode="idle"
