import cv2, pytesseract
from pyzbar.pyzbar import decode
from config import TESSERACT_PATH

pytesseract.pytesseract.tesseract_cmd = TESSERACT_PATH

def read_text_from_frame(frame):
    rgb = cv2.cvtColor(frame, cv2.COLOR_BGR2RGB)
    try: return pytesseract.image_to_string(rgb, lang='eng+tam').strip()
    except Exception as e:
        print("[OCR Error]", e); return ""

def detect_barcode(frame):
    b = decode(frame)
    if b: return [x.data.decode('utf-8') for x in b]
    return []
