import mysql.connector

# Your exact DB config from app.py
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '1234',
    'database': 'co_rider_db',
    'port': 3309
}

def make_admin(user_email):
    try:
        conn = mysql.connector.connect(**db_config)
        cursor = conn.cursor()
        
        # Update the role to 'admin'
        query = "UPDATE users SET role = 'admin' WHERE email = %s"
        cursor.execute(query, (user_email,))
        
        conn.commit()
        
        if cursor.rowcount > 0:
            print(f"✅ Success! {user_email} is now an Admin.")
        else:
            print(f"⚠️ Could not find user with email: {user_email}")
            
        cursor.close()
        conn.close()
    except Exception as e:
        print(f"Error: {e}")

# PUT YOUR REGISTERED EMAIL HERE
make_admin('waqaswarsi102@gmail.com')