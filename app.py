from flask import Flask, render_template, request, redirect, url_for, session, jsonify
import mysql.connector
import cv2
import pytesseract
import face_recognition
import os
from werkzeug.utils import secure_filename

# --- CONFIGURATION ---
app = Flask(__name__)
app.secret_key = "supersecretkey"

# Database Configuration
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '1234',
    'database': 'co_rider_db',
    'port': 3309
}

# AI & Upload Configuration
UPLOAD_FOLDER = 'static/uploads'
os.makedirs(UPLOAD_FOLDER, exist_ok=True)
app.config['UPLOAD_FOLDER'] = UPLOAD_FOLDER
pytesseract.pytesseract.tesseract_cmd = r'C:\Program Files\Tesseract-OCR\tesseract.exe'

# --- WATERMARKING FUNCTION ---
def add_watermark(image_path, text="Co Rider"):
    try:
        img = cv2.imread(image_path)
        h, w = img.shape[:2]
        
        overlay = img.copy()
        
        font = cv2.FONT_HERSHEY_SIMPLEX
        font_scale = max(w, h) / 800  # Adjust scale
        if font_scale < 0.5: font_scale = 0.5
        thickness = max(1, int(font_scale * 2))
        color = (255, 255, 255)  # Light color
        
        (text_width, text_height), _ = cv2.getTextSize(text, font, font_scale, thickness)
        
        # Add text in a grid across the entire image
        step_y = int(text_height * 4)
        step_x = int(text_width * 1.5)
        
        if step_y == 0: step_y = 50
        if step_x == 0: step_x = 100
        
        for y in range(step_y, h + step_y, step_y):
            for x in range(0, w + step_x, step_x):
                # Offset every other row
                offset = int(step_x / 2) if (y // step_y) % 2 == 0 else 0
                cv2.putText(overlay, text, (x - offset, y), font, font_scale, color, thickness)
                
        # Blend the overlay with the original image (alpha = 0.3 for a light watermark)
        alpha = 0.3
        cv2.addWeighted(overlay, alpha, img, 1 - alpha, 0, img)
        
        cv2.imwrite(image_path, img)
        return True
    except Exception as e:
        print(f"Watermark error: {e}")
        return False

# --- AI HELPER FUNCTION ---
def verify_identity(cnic_path, selfie_path):
    try:
        # Before matching, add watermark (safety feature)
        add_watermark(cnic_path)
        add_watermark(selfie_path)

        # 1. OCR (Read Text)
        img = cv2.imread(cnic_path)
        text = pytesseract.image_to_string(img)
        
        # 2. Face Matching
        cnic_photo = face_recognition.load_image_file(cnic_path)
        selfie_photo = face_recognition.load_image_file(selfie_path)
        
        cnic_encodings = face_recognition.face_encodings(cnic_photo)
        selfie_encodings = face_recognition.face_encodings(selfie_photo)

        if not cnic_encodings or not selfie_encodings:
            return False, "Face not detected in one of the images."

        match = face_recognition.compare_faces([cnic_encodings[0]], selfie_encodings[0])[0]
        distance = face_recognition.face_distance([cnic_encodings[0]], selfie_encodings[0])[0]
        
        if match:
            return True, f"Verified! Match Score: {distance:.2f}"
        else:
            return False, "Faces do not match."

    except Exception as e:
        return False, str(e)

# --- 1. HOME / LANDING PAGE ---
@app.route('/')
def home():
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    # Show last 6 rides by default
    cursor.execute("SELECT * FROM rides WHERE status = 'active' ORDER BY ride_id DESC LIMIT 6")
    rides = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('index.html', rides=rides, searched=False)

# --- 1.1 SEARCH ROUTE (UPDATED) ---
@app.route('/search')
def search_rides():
    start = request.args.get('start', '')
    end = request.args.get('end', '')
    pink_ride = request.args.get('pink_ride')  # Checkbox value
    
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    # Base query
    query = """
        SELECT r.*, u.full_name, u.gender 
        FROM rides r
        JOIN users u ON r.driver_id = u.user_id
        WHERE r.status = 'active' 
        AND (r.start_location LIKE %s OR r.waypoints LIKE %s)
        AND (r.end_location LIKE %s OR r.waypoints LIKE %s)
    """
    params = [f"%{start}%", f"%{start}%", f"%{end}%", f"%{end}%"]
    
    # Filter for Pink Ride (Female Drivers Only)
    if pink_ride:
        query += " AND u.gender = 'Female'"
        
    query += " ORDER BY r.date_time ASC"
    
    cursor.execute(query, tuple(params))
    rides = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('index.html', rides=rides, searched=True, start=start, end=end)

@app.route('/register', methods=['GET', 'POST'])
def register():
    if request.method == 'GET':
        return render_template('login.html')

    try:
        # Get Form Data
        name = request.form['full_name']
        email = request.form['email']
        password = request.form['password']
        gender = request.form['gender']
        
        # --- SAVE TO DATABASE ---
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor()
        
        # Check if email exists
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        if cursor.fetchone():
            return "Email already exists! <a href='/login'>Login instead</a>"

        query = """
            INSERT INTO users (full_name, email, password, gender, is_verified) 
            VALUES (%s, %s, %s, %s, FALSE)
        """
        cursor.execute(query, (name, email, password, gender))
        
        # Get the new user ID for auto-login
        new_user_id = cursor.lastrowid
        
        conn.commit()
        cursor.close()
        conn.close()
        
        # --- AUTO LOGIN ---
        session['user_id'] = new_user_id
        session['name'] = name
        session['gender'] = gender
        session['is_verified'] = False
        return redirect(url_for('dashboard'))

    except Exception as e:
        return f"Error: {e}"

# --- 3. LOGIN LOGIC ---
@app.route('/login', methods=['GET', 'POST'])
def login():
    if request.method == 'GET':
        if 'user_id' in session:
            return redirect(url_for('dashboard'))
        return render_template('login.html')

    email = request.form['email']
    password = request.form['password']

    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    query = "SELECT * FROM users WHERE email = %s AND password = %s"
    cursor.execute(query, (email, password))
    user = cursor.fetchone()
    
    cursor.close()
    conn.close()

    if user:
        session['user_id'] = user['user_id']
        session['name'] = user['full_name']
        session['gender'] = user['gender']
        session['is_verified'] = user['is_verified']
        return redirect(url_for('dashboard'))
    else:
        return "Invalid Email or Password! <a href='/'>Try Again</a>"

# --- 3.1 FORGOT PASSWORD ROUTE (NEW) ---
@app.route('/forgot_password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        new_password = request.form.get('new_password')
        
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor(dictionary=True)
        
        cursor.execute("SELECT * FROM users WHERE email = %s", (email,))
        user = cursor.fetchone()
        
        if user:
            cursor.execute("UPDATE users SET password = %s WHERE email = %s", (new_password, email))
            conn.commit()
            cursor.close()
            conn.close()
            # Redirect to login with success message flag
            return redirect(url_for('login', reset_success='1'))
        else:
            cursor.close()
            conn.close()
            return render_template('forgot_password.html', error="Email not found.")
            
    return render_template('forgot_password.html')

# --- 3.2 VERIFY ROUTE (NEW) ---
@app.route('/verify', methods=['GET', 'POST'])
def verify():
    if 'user_id' not in session:
        return redirect(url_for('home'))
        
    if request.method == 'GET':
        return render_template('verify.html')
        
    try:
        name = session['name']
        user_id = session['user_id']
        cnic_file = request.files['cnic_image']
        selfie_file = request.files['selfie_image']
        license_file = request.files.get('license_image')
        
        if not cnic_file or not selfie_file:
            return "Missing images."
            
        cnic_filename = secure_filename(f"{name}_cnic_{cnic_file.filename}")
        selfie_filename = secure_filename(f"{name}_selfie_{selfie_file.filename}")
        cnic_path = os.path.join(app.config['UPLOAD_FOLDER'], cnic_filename)
        selfie_path = os.path.join(app.config['UPLOAD_FOLDER'], selfie_filename)
        
        cnic_file.save(cnic_path)
        selfie_file.save(selfie_path)
        
        license_path = None
        if license_file and license_file.filename != '':
            license_filename = secure_filename(f"{name}_license_{license_file.filename}")
            license_path = os.path.join(app.config['UPLOAD_FOLDER'], license_filename)
            license_file.save(license_path)
            add_watermark(license_path)

        is_verified, message = verify_identity(cnic_path, selfie_path)
        
        if is_verified:
            conn = mysql.connector.connect(**db_config)
            cursor = conn.cursor()
            query = "UPDATE users SET cnic_image=%s, selfie_image=%s, license_image=%s, is_verified=TRUE WHERE user_id=%s"
            cursor.execute(query, (cnic_path, selfie_path, license_path, user_id))
            conn.commit()
            cursor.close()
            conn.close()
            session['is_verified'] = True
            return redirect(url_for('dashboard'))
        else:
            return f"<h1>Verification Failed</h1><p>{message}</p><a href='/verify'>Try Again</a>"
            
    except Exception as e:
        return f"Error: {e}"

# --- 4. DASHBOARD (UPDATED) ---
@app.route('/dashboard')
def dashboard():
    if 'user_id' not in session:
        return redirect(url_for('home'))
    
    # Refresh verification status and role
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    cursor.execute("SELECT is_verified, role, wallet_balance FROM users WHERE user_id = %s", (session['user_id'],))
    user = cursor.fetchone()
    if user:
        session['is_verified'] = user['is_verified']
        session['role'] = user['role']
        wallet_balance = user['wallet_balance']
    else:
        wallet_balance = 0.0
    
    # Get user's booked rides to filter in-progress rides
    cursor.execute("SELECT ride_id FROM bookings WHERE passenger_id = %s", (session['user_id'],))
    booked_ride_ids = [row['ride_id'] for row in cursor.fetchall()]

    # Get all active and in-progress rides
    cursor.execute("SELECT * FROM rides WHERE status IN ('active', 'in_progress') ORDER BY ride_id DESC")
    all_rides = cursor.fetchall()
    
    rides_data = []
    user_id = session['user_id']
    role = session.get('role')
    
    for ride in all_rides:
        if ride['status'] == 'in_progress':
            if role == 'admin' or ride['driver_id'] == user_id or ride['ride_id'] in booked_ride_ids:
                rides_data.append(ride)
        else:
            rides_data.append(ride)
    
    cursor.close()
    conn.close()

    return render_template('dashboard.html', name=session['name'], rides=rides_data, verified=session.get('is_verified'), role=session.get('role'), balance=wallet_balance)

# --- 5. LOGOUT ---
@app.route('/logout')
def logout():
    session.clear()
    return redirect(url_for('home'))

# --- 6. POST RIDE LOGIC (NEW) ---
@app.route('/post_ride', methods=['GET', 'POST'])
def post_ride():
    if 'user_id' not in session:
        return redirect(url_for('home'))

    # Check verification
    if not session.get('is_verified'):
        return "<h1>⚠️ Please verify your account first.</h1><a href='/verify'>Verify Now</a>"

    if request.method == 'POST':
        start = request.form['start']
        end = request.form['end']
        waypoints = request.form.get('waypoints', '')
        time = request.form['time']
        total_cost = float(request.form['total_cost'])
        total_seats = int(request.form['total_seats'])
        vehicle_reg = request.form['vehicle_reg']
        vehicle_type = request.form['vehicle_type']
        driver_id = session['user_id']
        is_recurring = True if request.form.get('is_recurring') else False
        recurring_days = request.form.get('recurring_days', '')
        toll_cost = float(request.form.get('toll_cost', 0.0))

        # Check for Driving License
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor(dictionary=True)
        cursor.execute("SELECT license_image FROM users WHERE user_id = %s", (driver_id,))
        user = cursor.fetchone()
        
        if not user or not user['license_image']:
            cursor.close()
            conn.close()
            return "<h1>⚠️ Driving License required to post a ride.</h1><a href='/verify'>Upload License</a>"

        # Algorithm to divide cost: Every seat including driver pays equally
        # price_per_seat = total_cost / (total_seats + 1)
        price_per_seat = total_cost / (total_seats + 1)

        # Insert Ride into DB
        query = """INSERT INTO rides (driver_id, start_location, end_location, date_time, price, vehicle_reg_no, 
                   vehicle_type, seats_available, total_cost, total_seats, waypoints, is_recurring, recurring_days, toll_cost) 
                   VALUES (%s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s, %s)"""
        cursor.execute(query, (driver_id, start, end, time, price_per_seat, vehicle_reg, vehicle_type, total_seats, total_cost, total_seats, waypoints, is_recurring, recurring_days, toll_cost))
        
        conn.commit()
        cursor.close()
        conn.close()
        
        return redirect(url_for('dashboard'))

    return render_template('post_ride.html')

# --- 7. BOOK RIDE LOGIC (UPDATED) ---
@app.route('/book_ride', methods=['POST'])
def book_ride():
    if 'user_id' not in session:
        return redirect(url_for('home'))

    # Check verification
    if not session.get('is_verified'):
        return "<h1>⚠️ Please verify your account first to book a ride.</h1><a href='/verify'>Verify Now</a>"

    ride_id = request.form['ride_id']
    passenger_id = session['user_id']
    seats_booked = int(request.form.get('seats_booked', 1))

    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()

    # Create Booking
    # Check if already booked
    cursor.execute("SELECT * FROM bookings WHERE ride_id = %s AND passenger_id = %s", (ride_id, passenger_id))
    existing = cursor.fetchone()
    
    if existing:
        cursor.close()
        conn.close()
        return "<h1>⚠️ You have already requested this ride.</h1><a href='/dashboard'>Back to Dashboard</a>"

    query = "INSERT INTO bookings (ride_id, passenger_id, status, seats_booked) VALUES (%s, %s, 'pending', %s)"
    cursor.execute(query, (ride_id, passenger_id, seats_booked))
    
    conn.commit()
    cursor.close()
    conn.close()

    # Improvement: Return with success flag to show Alert on Dashboard
    return redirect(url_for('dashboard', success='request_sent'))

# --- 8. TRACKING ROUTES (NEW) ---
@app.route('/start_ride/<int:ride_id>')
def start_ride(ride_id):
    if 'user_id' not in session:
        return redirect(url_for('home'))

    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    
    # Update status to 'in_progress'
    cursor.execute("UPDATE rides SET status = 'in_progress' WHERE ride_id = %s AND driver_id = %s", (ride_id, session['user_id']))
    conn.commit()
    
    cursor.close()
    conn.close()
    
    return redirect(url_for('track_ride', ride_id=ride_id))

@app.route('/track_ride/<int:ride_id>')
def track_ride(ride_id):
    if 'user_id' not in session:
        return redirect(url_for('home'))

    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    # Get Ride Details
    query = """
        SELECT rides.*, users.full_name 
        FROM rides 
        JOIN users ON rides.driver_id = users.user_id 
        WHERE rides.ride_id = %s
    """
    cursor.execute(query, (ride_id,))
    ride = cursor.fetchone()
    
    cursor.close()
    conn.close()

    if ride:
        return render_template('tracking.html', ride=ride)
    else:
        return "Ride not found."

# --- 9. CHAT ROUTES (NEW) ---
@app.route('/chat/<int:ride_id>')
def chat(ride_id):
    if 'user_id' not in session:
        return redirect(url_for('home'))
        
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    # Get Ride Info
    cursor.execute("SELECT * FROM rides WHERE ride_id = %s", (ride_id,))
    ride = cursor.fetchone()
    
    cursor.close()
    conn.close()
    
    return render_template('chat.html', ride=ride, current_user_id=session['user_id'])

@app.route('/api/messages/<int:ride_id>', methods=['GET'])
def get_messages(ride_id):
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    query = """
        SELECT m.content, m.timestamp, m.sender_id, u.full_name 
        FROM messages m 
        JOIN users u ON m.sender_id = u.user_id 
        WHERE m.ride_id = %s 
        ORDER BY m.timestamp ASC
    """
    cursor.execute(query, (ride_id,))
    messages = cursor.fetchall()
    
    cursor.close()
    conn.close()
    return jsonify(messages)

@app.route('/api/messages/<int:ride_id>', methods=['POST'])
def send_message(ride_id):
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
        
    content = request.json.get('content')
    sender_id = session['user_id']
    
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    
    query = "INSERT INTO messages (ride_id, sender_id, content) VALUES (%s, %s, %s)"
    cursor.execute(query, (ride_id, sender_id, content))
    
    conn.commit()
    cursor.close()
    conn.close()
    
    return jsonify({"status": "success"})

# --- 10. BOOKING MANAGEMENT (NEW) ---
@app.route('/manage_bookings/<int:ride_id>')
def manage_bookings(ride_id):
    if 'user_id' not in session:
        return redirect(url_for('home'))

    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    # Verify Driver
    cursor.execute("SELECT * FROM rides WHERE ride_id = %s AND driver_id = %s", (ride_id, session['user_id']))
    ride = cursor.fetchone()
    
    if not ride:
        return "Unauthorized or Ride not found."

    # Get Pending Bookings
    query = """
        SELECT b.booking_id, u.full_name, u.email, u.is_verified, b.status, b.seats_booked 
        FROM bookings b
        JOIN users u ON b.passenger_id = u.user_id
        WHERE b.ride_id = %s AND b.status = 'pending'
    """
    cursor.execute(query, (ride_id,))
    bookings = cursor.fetchall()

    cursor.close()
    conn.close()
    
    return render_template('manage_bookings.html', ride=ride, bookings=bookings)

# --- 11. LOCATION API (NEW) ---
@app.route('/api/update_location', methods=['POST'])
def update_location():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.json
    lat = data.get('lat')
    lng = data.get('lng')
    user_id = session['user_id']
    
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET latitude = %s, longitude = %s WHERE user_id = %s", (lat, lng, user_id))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"status": "success"})

@app.route('/api/ride_locations/<int:ride_id>')
def get_ride_locations(ride_id):
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    # Get Driver Location
    cursor.execute("""
        SELECT u.user_id, u.full_name, u.latitude, u.longitude, 'driver' as role
        FROM users u
        JOIN rides r ON u.user_id = r.driver_id
        WHERE r.ride_id = %s
    """, (ride_id,))
    driver = cursor.fetchone()
    
    # Get Passengers Locations (Accepted Only)
    cursor.execute("""
        SELECT u.user_id, u.full_name, u.latitude, u.longitude, 'passenger' as role
        FROM users u
        JOIN bookings b ON u.user_id = b.passenger_id
        WHERE b.ride_id = %s AND b.status = 'accepted'
    """, (ride_id,))
    passengers = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return jsonify({"driver": driver, "passengers": passengers})

@app.route('/update_booking/<int:booking_id>/<action>')
def update_booking(booking_id, action):
    if 'user_id' not in session:
        return redirect(url_for('home'))

    status = 'accepted' if action == 'accept' else 'rejected'
    
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    # Get seats_booked and ride_id
    cursor.execute("SELECT ride_id, seats_booked FROM bookings WHERE booking_id = %s", (booking_id,))
    booking = cursor.fetchone()
    
    if not booking:
        return redirect(request.referrer)
        
    ride_id = booking['ride_id']
    seats_booked = booking['seats_booked'] or 1
    
    # Update Status
    cursor.execute("UPDATE bookings SET status = %s WHERE booking_id = %s", (status, booking_id))
    
    # If accepted, decrease seat count
    if status == 'accepted':
        cursor.execute("UPDATE rides SET seats_available = seats_available - %s WHERE ride_id = %s", (seats_booked, ride_id))

    conn.commit()
    cursor.close()
    conn.close()
    
    return redirect(request.referrer)

@app.route('/api/ride_alerts', methods=['POST'])
def add_ride_alert():
    if 'user_id' not in session:
        return jsonify({"error": "Unauthorized"}), 401
    
    data = request.json
    start = data.get('start')
    end = data.get('end')
    
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    cursor.execute("INSERT INTO ride_alerts (passenger_id, start_location, end_location) VALUES (%s, %s, %s)", 
                   (session['user_id'], start, end))
    conn.commit()
    cursor.close()
    conn.close()
    return jsonify({"status": "success"})

# --- WALLET & PAYMENTS (MOCK) ---
@app.route('/wallet', methods=['GET', 'POST'])
def wallet():
    if 'user_id' not in session:
        return redirect(url_for('home'))
        
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    user_id = session['user_id']
    
    if request.method == 'POST':
        action = request.form.get('action')
        amount = float(request.form.get('amount', 0))
        method = request.form.get('method')
        
        if action == 'deposit':
            cursor.execute("UPDATE users SET wallet_balance = wallet_balance + %s WHERE user_id = %s", (amount, user_id))
            cursor.execute("INSERT INTO payments (user_id, amount, type, status) VALUES (%s, %s, 'deposit', 'completed')", (user_id, amount))
        elif action == 'withdraw':
            cursor.execute("SELECT wallet_balance FROM users WHERE user_id = %s", (user_id,))
            balance = cursor.fetchone()['wallet_balance']
            if balance >= amount:
                cursor.execute("UPDATE users SET wallet_balance = wallet_balance - %s WHERE user_id = %s", (amount, user_id))
                cursor.execute("INSERT INTO payments (user_id, amount, type, status) VALUES (%s, %s, 'withdrawal', 'completed')", (user_id, amount))
        conn.commit()

    cursor.execute("SELECT wallet_balance FROM users WHERE user_id = %s", (user_id,))
    balance = cursor.fetchone()['wallet_balance']
    
    cursor.execute("SELECT * FROM payments WHERE user_id = %s ORDER BY timestamp DESC LIMIT 10", (user_id,))
    transactions = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('wallet.html', balance=balance, transactions=transactions)

# --- ADMIN PORTAL ---
@app.route('/admin')
def admin_dashboard():
    if 'user_id' not in session:
        return redirect(url_for('home'))
        
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    cursor.execute("SELECT role FROM users WHERE user_id = %s", (session['user_id'],))
    user = cursor.fetchone()
    if not user or user['role'] != 'admin':
        cursor.close()
        conn.close()
        return "Unauthorized. <a href='/'>Go Home</a>"
        
    cursor.execute("SELECT COUNT(*) as total_users FROM users")
    total_users = cursor.fetchone()['total_users']
    
    cursor.execute("SELECT COUNT(*) as total_rides FROM rides")
    total_rides = cursor.fetchone()['total_rides']

    cursor.execute("SELECT * FROM users WHERE is_verified = FALSE AND cnic_image IS NOT NULL")
    unverified_users = cursor.fetchall()
    
    cursor.execute("SELECT s.*, u.full_name, u.phone_number FROM sos_alerts s JOIN users u ON s.user_id = u.user_id WHERE s.status = 'active'")
    sos_alerts = cursor.fetchall()

    cursor.execute("""
        SELECT b.*, r.start_location, r.end_location, u.full_name as passenger_name, d.full_name as driver_name 
        FROM bookings b 
        JOIN rides r ON b.ride_id = r.ride_id 
        JOIN users u ON b.passenger_id = u.user_id 
        JOIN users d ON r.driver_id = d.user_id
        WHERE b.escrow_status = 'held' AND b.status = 'accepted'
    """)
    escrow_disputes = cursor.fetchall()
    
    cursor.close()
    conn.close()
    
    return render_template('admin.html', total_users=total_users, total_rides=total_rides, 
                           unverified_users=unverified_users, sos_alerts=sos_alerts, 
                           escrow_disputes=escrow_disputes)

@app.route('/admin/kyc_override/<int:target_user_id>', methods=['POST'])
def kyc_override(target_user_id):
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    cursor.execute("UPDATE users SET is_verified = TRUE WHERE user_id = %s", (target_user_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/resolve_sos/<int:sos_id>', methods=['POST'])
def resolve_sos(sos_id):
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    cursor.execute("UPDATE sos_alerts SET status = 'resolved' WHERE sos_id = %s", (sos_id,))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('admin_dashboard'))

@app.route('/admin/resolve_escrow/<int:booking_id>/<action>', methods=['POST'])
def resolve_escrow(booking_id, action):
    new_status = 'released' if action == 'release' else 'refunded'
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor()
    cursor.execute("UPDATE bookings SET escrow_status = %s WHERE booking_id = %s", (new_status, booking_id))
    conn.commit()
    cursor.close()
    conn.close()
    return redirect(url_for('admin_dashboard'))

if __name__ == '__main__':
    app.run(debug=True)