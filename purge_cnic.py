import os
import time
import mysql.connector

# DB Config
db_config = {
    'host': 'localhost',
    'user': 'root',
    'password': '1234',
    'database': 'co_rider_db',
    'port': 3309
}

def purge_old_cnic():
    conn = mysql.connector.connect(**db_config)
    cursor = conn.cursor(dictionary=True)
    
    # In a real app, we would check the date the CNIC was uploaded.
    # Since we don't have an upload_date column, we simulate finding old ones.
    print("Running CNIC Retention Policy Script...")
    
    # For simulation, we'll just print out what it would do.
    cursor.execute("SELECT user_id, cnic_image FROM users WHERE cnic_image IS NOT NULL AND is_verified = TRUE")
    users = cursor.fetchall()
    
    for user in users:
        # Simulate checking if older than 30 days
        # ...
        # If older:
        filepath = user['cnic_image']
        if filepath and os.path.exists(filepath):
            # os.remove(filepath)
            print(f"Would delete {filepath} for user {user['user_id']} to comply with 30-day retention policy.")
            # cursor.execute("UPDATE users SET cnic_image = NULL WHERE user_id = %s", (user['user_id'],))
            
    # conn.commit()
    cursor.close()
    conn.close()
    print("CNIC Purge Job Complete.")

if __name__ == '__main__':
    purge_old_cnic()
