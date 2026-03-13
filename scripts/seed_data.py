import os
import random
import mysql.connector
from datetime import datetime, timedelta
from dotenv import load_dotenv

load_dotenv()

GENRES = ['Action','RPG','Strategy','Sports','Indie','Horror']
PLATFORMS = ['PC', 'PS5', 'Xbox', 'Switch']

GAMES_DATA = [
    ("Elden Ring", "RPG", "PC", 59.99),
    ("Hades", "Indie", "Switch", 24.99),
    ("Modern Warfare", "Action", "PS5", 69.99),
    ("Civilization VI", "Strategy", "PC", 59.99),
    ("FIFA 23", "Sports", "Xbox", 59.99),
    ("Resident Evil Village", "Horror", "PS5", 59.99),
    ("Stardew Valley", "Indie", "PC", 14.99),
    ("The Witcher 3", "RPG", "PC", 39.99),
    ("Street Fighter 6", "Action", "PS5", 59.99),
    ("Starcraft II", "Strategy", "PC", 0.00),
    # Add more to reach 100+
]

def seed_tenant(store_id):
    host = os.getenv("TIDB_HOST")
    port = os.getenv("TIDB_PORT", 4000)
    root_user = os.getenv("TIDB_ROOT_USER")
    root_password = os.getenv("TIDB_ROOT_PASSWORD")

    print(f"[*] Seeding data for {store_id}...")
    import time

    # Retry logic for connection
    max_retries = 5
    retry_delay = 2
    conn = None
    
    for attempt in range(max_retries):
        try:
            conn = mysql.connector.connect(
                host=host,
                port=port,
                user=root_user,
                password=root_password,
                database=store_id,
                autocommit=True
            )
            break
        except mysql.connector.Error as err:
            if attempt < max_retries - 1:
                print(f"[*] Connection attempt {attempt + 1} failed: {err}. Retrying in {retry_delay}s...")
                time.sleep(retry_delay)
                retry_delay *= 2
            else:
                print(f"[-] Failed to connect to TiDB after {max_retries} attempts.")
                raise err

    cursor = conn.cursor(buffered=True)

    # 1. Seed Games
    print(f"  - Inserting games...")
    games = []
    for i in range(100):
        if i < len(GAMES_DATA):
            title, genre, platform, price = GAMES_DATA[i]
        else:
            genre = random.choice(GENRES)
            title = f"{genre} Master {i}"
            platform = random.choice(PLATFORMS)
            price = round(random.uniform(9.99, 79.99), 2)
        
        # Check if game exists
        cursor.execute("SELECT game_id FROM games WHERE title = %s AND platform = %s", (title, platform))
        existing_game = cursor.fetchone()
        
        if existing_game:
            games.append(existing_game[0])
        else:
            cursor.execute(
                "INSERT INTO games (title, genre, platform, price, release_date, stock) VALUES (%s, %s, %s, %s, %s, %s)",
                (title, genre, platform, price, datetime.now().date() - timedelta(days=random.randint(0, 1000)), random.randint(10, 500))
            )
            games.append(cursor.lastrowid)

    # 2. Seed Customers
    print(f"  - Inserting customers...")
    customers = []
    for i in range(50):
        name = f"Customer {i} of {store_id}"
        email = f"customer{i}@{store_id}.com"
        
        # Check if customer exists
        cursor.execute("SELECT customer_id FROM customers WHERE email = %s", (email,))
        existing_customer = cursor.fetchone()
        
        if existing_customer:
            customers.append(existing_customer[0])
        else:
            cursor.execute(
                "INSERT INTO customers (name, email, registered_at) VALUES (%s, %s, %s)",
                (name, email, datetime.now() - timedelta(days=random.randint(0, 365)))
            )
            customers.append(cursor.lastrowid)

    # 3. Seed Orders and Items
    print(f"  - Inserting orders...")
    for _ in range(200):
        customer_id = random.choice(customers)
        status = random.choice(['completed', 'completed', 'completed', 'pending', 'cancelled'])
        ordered_at = datetime.now() - timedelta(days=random.randint(0, 90))
        
        # Insert Order (temporary total_amount)
        cursor.execute(
            "INSERT INTO orders (customer_id, status, ordered_at, total_amount) VALUES (%s, %s, %s, 0)",
            (customer_id, status, ordered_at)
        )
        order_id = cursor.lastrowid
        
        total_amount = 0
        # 1-5 items per order
        for _ in range(random.randint(1, 5)):
            game_id = random.choice(games)
            # Find price of game
            cursor.execute("SELECT price FROM games WHERE game_id = %s", (game_id,))
            price = cursor.fetchone()[0]
            quantity = random.randint(1, 2)
            unit_price = price
            
            cursor.execute(
                "INSERT INTO order_items (order_id, game_id, quantity, unit_price) VALUES (%s, %s, %s, %s)",
                (order_id, game_id, quantity, unit_price)
            )
            total_amount += unit_price * quantity
        
        # Update Order Total
        cursor.execute("UPDATE orders SET total_amount = %s WHERE order_id = %s", (total_amount, order_id))

    print(f"[+] Seeding complete for {store_id}")
    cursor.close()
    conn.close()

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python seed_data.py <store_id>")
    else:
        seed_tenant(sys.argv[1])
