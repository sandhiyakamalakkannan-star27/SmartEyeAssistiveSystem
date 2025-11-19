import threading

current_mode = "idle"
mode_lock = threading.Lock()

DB_PATH = "assistive_data.db"
VOSK_MODEL_PATH = "models/vosk-model-small-en-us-0.15"
TESSERACT_PATH = "models/tesseract.exe"
DLIB_PREDICTOR_PATH = "models/shape_predictor_68_face_landmarks.dat"

EAR_THRESHOLD = 0.2
BLINK_FRAMES = 3
instructions_active = True
