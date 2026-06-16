import mysql.connector
from mysql.connector import errorcode

db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '1234',
    'database': 'co_rider_db',
    'port': 3309
}

TABLES = {}

# 1. Users Table
TABLES['users'] = (
    "CREATE TABLE IF NOT EXISTS users ("
    "  user_id INT AUTO_INCREMENT PRIMARY KEY,"
    "  full_name VARCHAR(100) NOT NULL,"
    "  email VARCHAR(100) UNIQUE NOT NULL,"
    "  password VARCHAR(100) NOT NULL,"
    "  cnic_image VARCHAR(255),"
    "  selfie_image VARCHAR(255),"
    "  license_image VARCHAR(255),"
    "  gender VARCHAR(10),"
    "  is_verified BOOLEAN DEFAULT FALSE"
    ")"
)

# 2. Rides Table
TABLES['rides'] = (
    "CREATE TABLE IF NOT EXISTS rides ("
    "  ride_id INT AUTO_INCREMENT PRIMARY KEY,"
    "  driver_id INT,"
    "  start_location VARCHAR(255) NOT NULL,"
    "  end_location VARCHAR(255) NOT NULL,"
    "  date_time DATETIME NOT NULL,"
    "  price FLOAT NOT NULL,"
    "  vehicle_reg_no VARCHAR(50),"
    "  vehicle_type VARCHAR(20),"
    "  seats_available INT,"
    "  status VARCHAR(20) DEFAULT 'active',"
    "  FOREIGN KEY (driver_id) REFERENCES users(user_id)"
    ")"
)

# 3. Bookings Table
TABLES['bookings'] = (
    "CREATE TABLE IF NOT EXISTS bookings ("
    "  booking_id INT AUTO_INCREMENT PRIMARY KEY,"
    "  ride_id INT NOT NULL,"
    "  passenger_id INT NOT NULL,"
    "  status VARCHAR(20) DEFAULT 'pending',"
    "  FOREIGN KEY (ride_id) REFERENCES rides(ride_id),"
    "  FOREIGN KEY (passenger_id) REFERENCES users(user_id)"
    ")"
)

# 4. Messages Table (Chat)
TABLES['messages'] = (
    "CREATE TABLE IF NOT EXISTS messages ("
    "  message_id INT AUTO_INCREMENT PRIMARY KEY,"
    "  ride_id INT NOT NULL,"
    "  sender_id INT NOT NULL,"
    "  content TEXT NOT NULL,"
    "  timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,"
    "  FOREIGN KEY (ride_id) REFERENCES rides(ride_id),"
    "  FOREIGN KEY (sender_id) REFERENCES users(user_id)"
    ")"
)

# 5. Ride Alerts Table
TABLES['ride_alerts'] = (
    "CREATE TABLE IF NOT EXISTS ride_alerts ("
    "  alert_id INT AUTO_INCREMENT PRIMARY KEY,"
    "  passenger_id INT NOT NULL,"
    "  start_location VARCHAR(255) NOT NULL,"
    "  end_location VARCHAR(255) NOT NULL,"
    "  FOREIGN KEY (passenger_id) REFERENCES users(user_id)"
    ")"
)

# 6. SOS Alerts Table
TABLES['sos_alerts'] = (
    "CREATE TABLE IF NOT EXISTS sos_alerts ("
    "  sos_id INT AUTO_INCREMENT PRIMARY KEY,"
    "  user_id INT NOT NULL,"
    "  latitude FLOAT,"
    "  longitude FLOAT,"
    "  timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,"
    "  status VARCHAR(20) DEFAULT 'active',"
    "  FOREIGN KEY (user_id) REFERENCES users(user_id)"
    ")"
)

# 7. Payments Table
TABLES['payments'] = (
    "CREATE TABLE IF NOT EXISTS payments ("
    "  payment_id INT AUTO_INCREMENT PRIMARY KEY,"
    "  user_id INT NOT NULL,"
    "  amount FLOAT NOT NULL,"
    "  type VARCHAR(20) NOT NULL,"
    "  status VARCHAR(20) DEFAULT 'completed',"
    "  timestamp DATETIME DEFAULT CURRENT_TIMESTAMP,"
    "  FOREIGN KEY (user_id) REFERENCES users(user_id)"
    ")"
)

def create_tables():
    try:
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor()
        print("Connected to Database. Creating tables...")
        
        for name, ddl in TABLES.items():
            try:
                print(f"Creating table: {name}...")
                cursor.execute(ddl)
            except mysql.connector.Error as err:
                if err.errno == errorcode.ER_TABLE_EXISTS_ERROR:
                    print(f"Table {name} already exists.")
                else:
                    print(err.msg)
        
        print("Done! All tables created successfully.")

        # --- SCHEMA MIGRATIONS ---
        print("Checking for schema updates...")
        alter_commands = [
            "ALTER TABLE users ADD COLUMN cnic_image VARCHAR(255)",
            "ALTER TABLE users ADD COLUMN selfie_image VARCHAR(255)",
            "ALTER TABLE users ADD COLUMN is_verified BOOLEAN DEFAULT FALSE",
            "ALTER TABLE users ADD COLUMN license_image VARCHAR(255)",
            "ALTER TABLE users ADD COLUMN gender VARCHAR(10)",
            "ALTER TABLE users ADD COLUMN latitude FLOAT",
            "ALTER TABLE users ADD COLUMN longitude FLOAT",
            "ALTER TABLE users ADD COLUMN role VARCHAR(20) DEFAULT 'user'",
            "ALTER TABLE users ADD COLUMN wallet_balance FLOAT DEFAULT 0.0",
            "ALTER TABLE users ADD COLUMN phone_number VARCHAR(20)",
            "ALTER TABLE rides ADD COLUMN vehicle_reg_no VARCHAR(50)",
            "ALTER TABLE rides ADD COLUMN vehicle_type VARCHAR(20)",
            "ALTER TABLE rides ADD COLUMN seats_available INT",
            "ALTER TABLE rides ADD COLUMN total_cost FLOAT",
            "ALTER TABLE rides ADD COLUMN total_seats INT",
            "ALTER TABLE rides ADD COLUMN is_recurring BOOLEAN DEFAULT FALSE",
            "ALTER TABLE rides ADD COLUMN recurring_days VARCHAR(100)",
            "ALTER TABLE rides ADD COLUMN waypoints TEXT",
            "ALTER TABLE rides ADD COLUMN toll_cost FLOAT DEFAULT 0.0",
            "ALTER TABLE bookings ADD COLUMN seats_booked INT DEFAULT 1",
            "ALTER TABLE bookings ADD COLUMN escrow_status VARCHAR(20) DEFAULT 'held'"
        ]
        
        for cmd in alter_commands:
            try:
                cursor.execute(cmd)
                print(f"Executed: {cmd}")
            except mysql.connector.Error as err:
                # Ignore "Duplicate column name" error
                if err.errno == 1060:
                    print(f"Column already exists: {cmd.split('ADD COLUMN ')[1].split(' ')[0]}")
                else:
                    print(f"Error executing {cmd}: {err}")

        conn.commit()
        cursor.close()
        conn.close()
    except mysql.connector.Error as err:
        print(f"Database Error: {err}")

if __name__ == "__main__":
    create_tables()