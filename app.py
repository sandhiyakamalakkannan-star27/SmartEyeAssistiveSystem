from flask import Flask, request, jsonify, render_template, session, redirect, url_for, flash 
from flask_cors import CORS
import sqlite3, pytesseract, io, base64, time, threading, cv2, dlib, numpy as np
from PIL import Image
from flask_socketio import SocketIO
from flask_socketio import emit
# When starting the mouse/detection
from flask import session
import pyautogui
import cv2, base64, threading
from flask_socketio import SocketIO
from flask import Flask, send_from_directory

app = Flask(__name__, static_folder='assets')
app.secret_key = "your_secret_key_here"

# Route to download your dummy app
@app.route('/download-app')
def download_app():
    return send_from_directory('assets', 'SmartEyeApp.zip', as_attachment=True)

CORS(app)
socketio = SocketIO(app)

cap = None  # global, but not opened here

mouse_thread = None
mouse_active = False
mode_lock = threading.Lock()
current_mode = "idle"

@socketio.on('start_mouse')
def handle_start_mouse(data):
    global mouse_thread, mouse_active
    if mouse_active:
        return
    mouse_active = True
    mode = data.get('mode', 'real')
    user_id = session.get('user_id')
    if not mouse_thread or not mouse_thread.is_alive():
        mouse_thread = threading.Thread(target=start_mouse_loop, args=(mode, user_id), daemon=True)
        mouse_thread.start()
    print(f"Mouse started in {mode} mode for user {user_id}")


@socketio.on('stop_mouse')
def handle_stop_mouse():
    global mouse_active
    mouse_active = False
    print("Mouse stopped")

def start_mouse_loop(mode, user_id):
    global mouse_active, current_mode
    with mode_lock:
        current_mode = mode

    cap = cv2.VideoCapture(0, cv2.CAP_DSHOW)
    if not cap.isOpened():
        print("Camera not found")
        with mode_lock:
            current_mode = "idle"
        mouse_active = False
        return

    LEFT_EYE_IDX = list(range(36, 42))
    RIGHT_EYE_IDX = list(range(42, 48))
    NOSE_POINT = 30
    blink_thresh = 0.25
    drawing = False
    prev_x, prev_y = 0, 0
    alpha = 0.5

    left_blink_frames = 0
    right_blink_frames = 0

    try:
        while mouse_active:
            ret, frame = cap.read()
            if not ret:
                break
            frame = cv2.flip(frame, 1)
            gray = cv2.cvtColor(frame, cv2.COLOR_BGR2GRAY)
            faces = detector(gray)

            for face in faces:
                landmarks = predictor(gray, face)
                left_eye = np.array([(landmarks.part(i).x, landmarks.part(i).y) for i in LEFT_EYE_IDX])
                right_eye = np.array([(landmarks.part(i).x, landmarks.part(i).y) for i in RIGHT_EYE_IDX])

                left_ear = eye_aspect_ratio(left_eye)
                right_ear = eye_aspect_ratio(right_eye)
                min_frames = 3

                # LEFT blink
                if left_ear < blink_thresh:
                    left_blink_frames += 1
                else:
                    if left_blink_frames >= min_frames:
                        socketio.emit('blink', {'type': 'left'})
                        if user_id:
                            
                            element = 'real mouse' if mode == "real" else 'demo mouse'
                            log_mouse_event('left_click', element, user_id)
                        if mode == "real":
                            pyautogui.click(button='left')

                    left_blink_frames = 0

                # RIGHT blink
                if right_ear < blink_thresh:
                    right_blink_frames += 1
                else:
                    if right_blink_frames >= min_frames:
                        socketio.emit('blink', {'type': 'right'})
                        if user_id:
                            element = 'real mouse' if mode == "real" else 'demo mouse'
                            log_mouse_event('right_click', element, user_id)
                        if mode == "real":
                            pyautogui.click(button='right')
                    right_blink_frames = 0

                # Nose movement
                fh, fw = gray.shape[:2]
                nose_x = landmarks.part(NOSE_POINT).x
                nose_y = landmarks.part(NOSE_POINT).y
                sw, sh = pyautogui.size()
                screen_x = int(nose_x / fw * sw)
                screen_y = int(nose_y / fh * sh)
                smoothed_x = int(prev_x + alpha * (screen_x - prev_x))
                smoothed_y = int(prev_y + alpha * (screen_y - prev_y))
                prev_x, prev_y = smoothed_x, smoothed_y

                if mode == "real":
                     pyautogui.moveTo(smoothed_x, smoothed_y)
                     
                else:
                    rect_width, rect_height = 640, 480
                    demo_x = smoothed_x / sw * rect_width
                    demo_y = smoothed_y / sh * rect_height
                    socketio.emit('nose', {'x': demo_x, 'y': demo_y})
                    

            _, buffer = cv2.imencode('.jpg', frame)
            frame_b64 = base64.b64encode(buffer).decode('utf-8')
            socketio.emit('camera_frame', {'frame': frame_b64})

            time.sleep(0.03)
    finally:
        cap.release()
        cv2.destroyAllWindows()
        with mode_lock:
            current_mode = "idle"
        mouse_active = False
        print("Mouse loop ended for user", user_id)

@socketio.on('log_mouse_event')
def handle_log_mouse_event(data):
    user_id = session.get('user_id')
    event_type = data.get('event_type')
    element = data.get('element')
    log_mouse_event(event_type, element, user_id)

@socketio.on('move_real_mouse')
def handle_real_mouse_move(data):
    user_id = session.get('user_id')
    if not user_id:
        print("No logged-in user; skipping DB log")
        return

    x = data.get('x')
    y = data.get('y')
    if x is not None and y is not None:
        pyautogui.moveTo(x, y)
        # Save to DB with coordinates as element
        log_mouse_event('move', f"{x},{y}", user_id)


# --- Database Setup ---
def init_db():
    with sqlite3.connect("database.db") as conn:
        cursor = conn.cursor()

        # Users table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS users (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                username TEXT UNIQUE,
                email TEXT,
                password TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # DB Logs (system activities)
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS db_logs (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                action TEXT,
                user TEXT,
                user_id INTEGER,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Reader events
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS reader_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT,
                reader_id TEXT,
                user_id INTEGER,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Mouse events
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS mouse_events (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                event_type TEXT,
                element TEXT,
                user_id INTEGER,
                timestamp TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        # Contact messages table
        cursor.execute("""
            CREATE TABLE IF NOT EXISTS contact_messages (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                email TEXT NOT NULL,
                message TEXT NOT NULL,
                user_id INTEGER,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)

        conn.commit()

init_db()

# --- HTML Routes ---
@app.route('/')
def home():
    return render_template('index.html')

@app.route('/login')
def login():
    return render_template('login.html')

@app.route('/reader')
def reader():
    return render_template('reader.html')

@app.route('/mouse')
def mouse():
    return render_template('mouse.html')

@app.route('/database')
def database_page():
    return render_template('database.html')

@app.route('/contact')
def contact():
    return render_template('contact.html')

@app.route('/about')
def about():
    return render_template('about.html')

# --- Helper to log actions ---
def log_action(action, user="system"):
    uid = session.get('user_id')
    with sqlite3.connect("database.db", timeout=5) as conn:
        cursor = conn.cursor()
        cursor.execute("INSERT INTO db_logs (action, user, user_id) VALUES (?, ?, ?)", (action, user, uid))
        conn.commit()

# --- Signup Route ---
@app.route("/signup", methods=["POST"])
def signup():
    data = request.json
    username = data.get("username")
    email = data.get("email")
    password = data.get("password")

    if not username or not email or not password:
        return jsonify({"error": "All fields are required"}), 400

    try:
        with sqlite3.connect("database.db", timeout=10, check_same_thread=False) as conn:
            cursor = conn.cursor()
            cursor.execute(
                "INSERT INTO users (username, email, password) VALUES (?, ?, ?)",
                (username, email, password)
            )
            conn.commit()
        log_action("User Signup", username)
        return jsonify({"message": "Signup successful!"}), 200
    except sqlite3.IntegrityError:
        return jsonify({"error": "Username already exists"}), 400
    except sqlite3.OperationalError as e:
        return jsonify({"error": "Server busy, please try again."}), 500
    except Exception as e:
        return jsonify({"error": "Something went wrong. Please try again."}), 500

@app.route("/login", methods=["POST"])
def do_login():
    data = request.get_json()
    username = data.get("username")
    password = data.get("password")

    with sqlite3.connect("database.db", timeout=5) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, username, email FROM users WHERE username=? AND password=?", 
            (username, password)
        )
        user = cursor.fetchone()

    if user:
        session['user_logged_in'] = True
        session['username'] = user[1]
        session['user_id'] = user[0]
        log_action("User Login", user[1])

        # If admin, redirect to logs page
        if user[1] == 'admin':
            return jsonify({
                "message": "Login successful!",
                "is_admin": True,
                "redirect": url_for("database_page")
            }), 200
        else:
            return jsonify({
                "message": "Login successful!",
                "is_admin": False,
                "redirect": url_for("reader")
            }), 200
    else:
        return jsonify({"error": "Invalid credentials"}), 401

@app.route('/logout')
def logout():
    session.pop('user_logged_in', None)
    session.pop('username', None)
    session.pop('user_id', None)
    return redirect(url_for('home'))

# --- OCR Base64 ---
@app.route("/extract-text", methods=["POST"])
def extract_text():
    try:
        data = request.json
        image_data = data["image"]
        image_bytes = base64.b64decode(image_data.split(",")[1])
        image = Image.open(io.BytesIO(image_bytes))
        bw = image.convert("L")
        text = pytesseract.image_to_string(bw, lang="eng+tam", config='--psm 6')

        with sqlite3.connect("database.db", timeout=5) as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO logs (filename, text, user_id) VALUES (?, ?, ?)", 
                           ("uploaded_image.png", text, session.get('user_id')))
            conn.commit()
        log_action("OCR Extracted", "system")
        return jsonify({"success": True, "text": text})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)})

# --- OCR File Upload ---
@app.route("/ocr", methods=["POST"])
def ocr_file():
    try:
        if "file" not in request.files:
            return jsonify({"success": False, "error": "No file uploaded"}), 400
        file = request.files["file"]
        image = Image.open(file.stream)
        text = pytesseract.image_to_string(image)
        with sqlite3.connect("database.db", timeout=5) as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO logs (filename, text, user_id) VALUES (?, ?, ?)", 
                           (file.filename, text, session.get('user_id')))
            conn.commit()
        log_action("OCR File Upload", "system")
        return jsonify({"success": True, "text": text})
    except Exception as e:
        return jsonify({"success": False, "error": str(e)}), 500

@app.route('/database')
def database_new():
    if 'username' not in session:
        return redirect(url_for('login'))
    is_admin = session.get('username') == 'admin'
    return render_template('database.html', is_admin=is_admin)


# --- API Endpoints ---
@app.route("/api/users", methods=["GET"])
def api_users():
    with sqlite3.connect("database.db") as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT id, username, email, created_at FROM users")
        rows = cursor.fetchall()
    users = [{"id": r[0], "username": r[1], "email": r[2], "created_at": r[3]} for r in rows]
    return jsonify(users)

@app.route("/api/dbLogs", methods=["GET"])
def api_db_logs():
    uid = session.get('user_id')
    if session.get('username') == 'admin':
        query = "SELECT id, action, user, timestamp FROM db_logs ORDER BY id DESC"
        params = ()
    else:
        query = "SELECT id, action, user, timestamp FROM db_logs WHERE user_id=? ORDER BY id DESC"
        params = (uid,)
    with sqlite3.connect("database.db") as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
    return jsonify([{"id": r[0], "action": r[1], "user": r[2], "timestamp": r[3]} for r in rows])


@app.route("/api/readerEvents", methods=["GET"])
def api_reader_events():
    uid = session.get('user_id')
    if session.get('username') == 'admin':
        query = "SELECT id, event_type, reader_id, timestamp FROM reader_events ORDER BY id DESC"
        params = ()
    else:
        query = "SELECT id, event_type, reader_id, timestamp FROM reader_events WHERE user_id=? ORDER BY id DESC"
        params = (uid,)
    with sqlite3.connect("database.db") as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
    return jsonify([{"id": r[0], "event_type": r[1], "reader_id": r[2], "timestamp": r[3]} for r in rows])

@app.route("/api/mouseEvents", methods=["GET"])
def api_mouse_events():
    uid = session.get('user_id')
    if session.get('username') == 'admin':
        query = "SELECT id, event_type, element, timestamp FROM mouse_events ORDER BY id DESC"
        params = ()
    else:
        query = "SELECT id, event_type, element, timestamp FROM mouse_events WHERE user_id=? ORDER BY id DESC"
        params = (uid,)
    with sqlite3.connect("database.db") as conn:
        cursor = conn.cursor()
        cursor.execute(query, params)
        rows = cursor.fetchall()
    return jsonify([{"id": r[0], "event_type": r[1], "element": r[2], "timestamp": r[3]} for r in rows])

def log_mouse_event(event_type, element=None, user_id=None):
    """Store every mouse gesture into DB"""
    with sqlite3.connect("database.db", timeout=5) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO mouse_events (event_type, element, user_id) VALUES (?, ?, ?)",
            (event_type, element, user_id)
        )
        conn.commit()

@app.route("/api/readerEvents", methods=["POST"])
def save_reader_event():
    data = request.get_json()
    event_type = data.get("event_type")
    reader_id = data.get("reader_id")
    user_id = session.get('user_id')
    with sqlite3.connect("database.db", timeout=5) as conn:
        cursor = conn.cursor()
        cursor.execute(
            "INSERT INTO reader_events (event_type, reader_id, user_id) VALUES (?, ?, ?)",
            (event_type, reader_id, user_id)
        )
        conn.commit()
    return jsonify({"status": "ok"}), 200

@app.route('/contact', methods=["GET", "POST"])
def contact_msg():
    if request.method == "POST":
        name = request.form.get("name")
        email = request.form.get("email")
        message = request.form.get("message")
        if not name or not email or not message:
            flash("⚠️ All fields are required.", "error")
            return redirect(url_for("contact"))
        with sqlite3.connect("database.db", timeout=5) as conn:
            cursor = conn.cursor()
            cursor.execute("INSERT INTO contact_messages (name, email, message, user_id) VALUES (?, ?, ?, ?)",
                           (name, email, message, session.get('user_id')))
            conn.commit()
        flash("✅ Thank you! Your message has been sent.", "success")
        return redirect(url_for("contact"))
    return render_template("contact.html")

@app.route("/api/contactMessages")
def api_contact_messages():
    if session.get('username') != 'admin':
        return jsonify([])  # regular users see nothing
    with sqlite3.connect("database.db") as conn:
        cursor = conn.cursor()
        cursor.execute(
            "SELECT id, name, email, message, created_at FROM contact_messages ORDER BY id DESC"
        )
        rows = cursor.fetchall()
    return jsonify([{
        "id": r[0],
        "name": r[1],
        "email": r[2],
        "message": r[3],
        "created_at": r[4]
    } for r in rows])

# --- Camera / Eye Blink Detection ---
predictor_path = "shape_predictor_68_face_landmarks.dat"
detector = dlib.get_frontal_face_detector()
predictor = dlib.shape_predictor(predictor_path)

def eye_aspect_ratio(eye):
    A = np.linalg.norm(eye[1] - eye[5])
    B = np.linalg.norm(eye[2] - eye[4])
    C = np.linalg.norm(eye[0] - eye[3])
    return (A + B) / (2.0 * C)


NOSE_POINT = 30  # whichever index you’re using for the nose tip

if __name__ == "__main__":
    socketio.run(app, debug=True)
