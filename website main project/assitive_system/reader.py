import cv2, time
from vision import detector, predictor, eye_aspect_ratio
from ocr import read_text_from_frame, detect_barcode
from tts import speak_dual
from config import EAR_THRESHOLD, BLINK_FRAMES, mode_lock, current_mode

def start_reader_loop():
    global current_mode
    with mode_lock: current_mode = "reader"
    speak_dual("Assistive reader started. Blink twice to read text.","வாசிப்பான் தொடங்கியது. இரண்டு முறை கண்களுக்கு சிமிட்டவும்.")

    cap = cv2.VideoCapture(0)
    if not cap.isOpened():
        speak_dual("Camera not found.","கேமரா கண்டுபிடிக்கப்படவில்லை."); current_mode="idle"; return

    blink_count=0; frame_counter=0; last_blink_time=time.time()
    while current_mode=="reader":
        ret, frame = cap.read()
        if not ret: break
        gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
        rects = detector(gray)
        for rect in rects:
            shape = predictor(gray, rect)
            shape = face_utils.shape_to_np(shape)
            left_eye = shape[36:42]; right_eye = shape[42:48]
            ear = (eye_aspect_ratio(left_eye)+eye_aspect_ratio(right_eye))/2.0
            if ear < EAR_THRESHOLD: frame_counter+=1
            else:
                if frame_counter>=BLINK_FRAMES:
                    if time.time()-last_blink_time<=2.0:
                        blink_count+=1
                        if blink_count==2:
                            text = read_text_from_frame(frame)
                            codes = detect_barcode(frame)
                            if text: speak_dual(text,text)
                            elif codes: speak_dual(f"Barcode: {codes[0]}",f"குறியீடு: {codes[0]}")
                            blink_count=0
                    else: blink_count=1
                    last_blink_time=time.time()
                frame_counter=0
        cv2.imshow("Reader", frame)
        if cv2.waitKey(1)&0xFF==ord('q'): break
    cap.release(); cv2.destroyAllWindows(); current_mode="idle"
