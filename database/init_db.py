import sqlite3
import os
import json
from datetime import datetime, timedelta
from werkzeug.security import generate_password_hash

# Define database file path
DB_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(DB_DIR, 'bloomspace.db')
SCHEMA_PATH = os.path.join(DB_DIR, 'schema.sql')

def init_db():
    print("Initializing SQLite database...")
    
    # Ensure database directory exists
    os.makedirs(DB_DIR, exist_ok=True)
    
    # Connect to database
    conn = sqlite3.connect(DB_PATH)
    cursor = conn.cursor()
    
    # Read and execute schema
    with open(SCHEMA_PATH, 'r') as f:
        schema_sql = f.read()
    
    cursor.executescript(schema_sql)
    print("Schema executed successfully.")
    
    # Check if database is already seeded
    cursor.execute("SELECT COUNT(*) FROM users")
    if cursor.fetchone()[0] > 0:
        print("Database already contains data. Skipping seeding.")
        conn.close()
        return

    print("Seeding database...")

    # 1. Seed User (Janini)
    # Password will be hashed
    hashed_password = generate_password_hash('password123')
    
    user_preferences = {
        'dark_mode': False,
        'temp_unit': 'C',
        'date_format': 'DD MMM YYYY',
        'start_of_week': 'Sunday',
        'default_view': 'Grid',
        'language': 'English'
    }
    
    cursor.execute("""
        INSERT INTO users (full_name, email, password, profile_image, bio, phone, location, timezone, preferences)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, (
        'Janini',
        'janini@example.com',
        hashed_password,
        'profile_janini.png',
        'Plant Lover 🌱 | I love nature not nurture.',
        '+91 98765 43210',
        'Bangalore, Karnataka, India',
        '(GMT+05:30) India Standard Time (IST)',
        json.dumps(user_preferences)
    ))
    
    user_id = cursor.lastrowid
    print(f"Created user Janini (ID: {user_id})")

    # 2. Seed Plant Library Catalog (12 Standard Plants)
    library_plants = [
        ('Aloe Vera', 'Aloe barbadensis miller', 'Easy', 'Bright Indirect Light', 'Water every 7-10 days', 
         'A succulent plant species of the genus Aloe. Famous for its soothing gel and air-purifying qualities.', 'Succulent', 'aloe_vera.svg', 'All Year'),
        ('Snake Plant', 'Sansevieria trifasciata', 'Easy', 'Low to Bright Light', 'Water every 10-14 days', 
         'An extremely hardy indoor plant with upright sword-like leaves. Excellent at filtering indoor air.', 'Indoor Plant', 'snake_plant.svg', 'All Year'),
        ('Peace Lily', 'Spathiphyllum wallisii', 'Easy', 'Low to Bright Light', 'Water every 5-7 days', 
         'A popular indoor plant known for its dark green leaves and elegant white blooms. Prefers moist soil.', 'Indoor Plant', 'peace_lily.svg', 'Spring'),
        ('Jasmine', 'Jasminum officinale', 'Moderate', 'Bright Direct Light', 'Water every 2-3 days', 
         'A climbing vine known for its incredibly fragrant white flowers. Thrives in warm, sunny spots.', 'Flowering Plant', 'jasmine.svg', 'Summer'),
        ('Rose', 'Rosa', 'Moderate', 'Bright Direct Light', 'Water every 2-3 days', 
         'Classic garden flower with gorgeous aromatic blooms. Needs regular watering and good sunlight.', 'Flowering Plant', 'rose.svg', 'Spring'),
        ('Money Plant', 'Epipremnum aureum', 'Easy', 'Low to Bright Light', 'Water every 7-10 days', 
         'A fast-growing climber with heart-shaped, variegated leaves. Thrives with minimal care.', 'Climber', 'money_plant.svg', 'All Year'),
        ('Green Chilli', 'Capsicum annuum', 'Moderate', 'Bright Direct Light', 'Water every 2-3 days', 
         'An edible plant producing spicy green chillies. Requires plenty of sunshine and damp soil.', 'Edible Plant', 'green_chilli.svg', 'Summer'),
        ('Tulsi (Holy Basil)', 'Ocimum tenuiflorum', 'Easy', 'Bright Direct Light', 'Water every 1-2 days', 
         'A sacred aromatic herb in Hindu culture, valued for its medicinal properties and herbal tea.', 'Herb', 'tulsi.svg', 'Summer'),
        ('Mint', 'Mentha', 'Easy', 'Bright Direct Light', 'Water every 1-2 days', 
         'A highly aromatic herb that spreads quickly. Prefers moist soil and partial to full sunlight.', 'Herb', 'mint.svg', 'Spring'),
        ('Coriander', 'Coriandrum sativum', 'Easy', 'Bright Direct Light', 'Water every 1-2 days', 
         'A fresh annual herb widely used in cooking. Requires moist, well-draining soil.', 'Herb', 'coriander.svg', 'Winter'),
        ('Spanish Plant', 'Plectranthus coleoides', 'Easy', 'Low to Bright Light', 'Water every 7-10 days', 
         'An attractive trailing indoor plant with scalloped, white-bordered green leaves.', 'Indoor Plant', 'spanish_plant.svg', 'Autumn'),
        ('Curry Leaves', 'Murraya koenigii', 'Easy', 'Bright Direct Light', 'Water every 2-3 days', 
         'A tropical to sub-tropical tree in the family Rutaceae, native to India. Highly aromatic leaves.', 'Herb', 'curry_leaves.svg', 'Summer')
    ]
    
    cursor.executemany("""
        INSERT INTO plant_library (plant_name, botanical_name, care_level, sunlight, watering, description, category, image, best_season)
        VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)
    """, library_plants)
    print("Seeded plant library catalog.")

    # 3. Seed My_Plants for Janini (10 plants with relative dates so schedule is alive!)
    today = datetime.now().date()
    
    # Last watered and next watering dates based on current day
    # Status rules: 
    #   next_watering_date < today -> 'Needs Water'
    #   next_watering_date == today -> 'Due Today' (we represent it as 'Healthy' but shows up on Today's Tasks)
    #   curry leaves is 'Needs Attention'
    my_plants_data = [
        ('Aloe Vera', 'Succulent', 4, 'Bright Indirect Light', 'aloe_vera.svg', 'Indoor', today - timedelta(days=4), today, 'Healthy', today - timedelta(days=30)),
        ('Snake Plant', 'Indoor Plant', 7, 'Low to Bright Light', 'snake_plant.svg', 'Indoor', today - timedelta(days=6), today + timedelta(days=1), 'Healthy', today - timedelta(days=30)),
        ('Rose', 'Flowering Plant', 3, 'Bright Direct Light', 'rose.svg', 'Outdoor', today - timedelta(days=4), today - timedelta(days=1), 'Needs Water', today - timedelta(days=30)),
        ('Jasmine', 'Flowering Plant', 3, 'Bright Direct Light', 'jasmine.svg', 'Outdoor', today - timedelta(days=2), today + timedelta(days=1), 'Healthy', today - timedelta(days=5)),
        ('Green Chilli', 'Edible Plant', 3, 'Bright Direct Light', 'green_chilli.svg', 'Outdoor', today - timedelta(days=5), today - timedelta(days=2), 'Needs Water', today - timedelta(days=5)),
        ('Peace Lily', 'Indoor Plant', 5, 'Low to Bright Light', 'peace_lily.svg', 'Indoor', today - timedelta(days=5), today, 'Healthy', today - timedelta(days=5)),
        ('Money Plant', 'Climber', 7, 'Low to Bright Light', 'money_plant.svg', 'Indoor', today - timedelta(days=3), today + timedelta(days=4), 'Healthy', today - timedelta(days=3)),
        ('Tulsi (Holy Basil)', 'Herb', 2, 'Bright Direct Light', 'tulsi.svg', 'Outdoor', today - timedelta(days=2), today, 'Healthy', today - timedelta(days=2)),
        ('Mint', 'Herb', 3, 'Bright Direct Light', 'mint.svg', 'Indoor', today - timedelta(days=2), today + timedelta(days=1), 'Healthy', today - timedelta(days=2)),
        ('Curry Leaves', 'Herb', 6, 'Bright Direct Light', 'curry_leaves.svg', 'Outdoor', today - timedelta(days=7), today - timedelta(days=1), 'Needs Attention', today - timedelta(days=7))
    ]
    
    plant_ids = {}
    for name, species, freq, sun, img, loc, last_w, next_w, stat, date_add in my_plants_data:
        cursor.execute("""
            INSERT INTO my_plants (user_id, plant_name, species, watering_frequency, sunlight, image, location, last_watered_date, next_watering_date, status, date_added)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, name, species, freq, sun, img, loc, last_w.strftime('%Y-%m-%d'), next_w.strftime('%Y-%m-%d'), stat, date_add.strftime('%Y-%m-%d')))
        plant_ids[name] = cursor.lastrowid
        
    print("Seeded Janini's plant collection (My_Plants).")

    # 4. Seed Watering Tasks (Watering Schedule)
    # We will seed some task histories and active tasks
    # Task history (Completed tasks)
    cursor.execute("""
        INSERT INTO watering_schedule (plant_id, watering_date, status)
        VALUES (?, ?, ?)
    """, (plant_ids['Aloe Vera'], (today - timedelta(days=4)).strftime('%Y-%m-%d'), 'Completed'))
    
    # Active tasks (Pending)
    cursor.execute("""
        INSERT INTO watering_schedule (plant_id, watering_date, status)
        VALUES (?, ?, ?)
    """, (plant_ids['Aloe Vera'], today.strftime('%Y-%m-%d'), 'Pending'))
    
    cursor.execute("""
        INSERT INTO watering_schedule (plant_id, watering_date, status)
        VALUES (?, ?, ?)
    """, (plant_ids['Rose'], (today - timedelta(days=1)).strftime('%Y-%m-%d'), 'Pending'))
    
    cursor.execute("""
        INSERT INTO watering_schedule (plant_id, watering_date, status)
        VALUES (?, ?, ?)
    """, (plant_ids['Green Chilli'], (today - timedelta(days=2)).strftime('%Y-%m-%d'), 'Pending'))
    
    cursor.execute("""
        INSERT INTO watering_schedule (plant_id, watering_date, status)
        VALUES (?, ?, ?)
    """, (plant_ids['Peace Lily'], today.strftime('%Y-%m-%d'), 'Pending'))
    
    print("Seeded watering schedule tasks.")

    # 5. Seed Garden Journal Entries
    # Commas represent multiple photos or JSON array
    journal_entries = [
        (user_id, plant_ids['Aloe Vera'], 'Repotted my Aloe Vera', 
         'Today, I repotted my Aloe Vera into a slightly bigger pot. Used a mix of cactus soil, perlite and sand for better drainage. The roots were healthy and white. Watered lightly after repotting.',
         json.dumps(['aloe_repot_1.svg', 'aloe_repot_2.svg', 'aloe_repot_3.svg']), 'Care', 
         (today - timedelta(days=0)).strftime('%Y-%m-%d %H:%M:%S')),
         
        (user_id, plant_ids['Green Chilli'], 'Added Organic Fertilizer',
         'Added homemade compost tea to boost growth. Leaves look more vibrant now and some tiny white flower buds are forming.',
         json.dumps(['chilli_fertilizer.svg']), 'Feeding',
         (today - timedelta(days=2)).strftime('%Y-%m-%d %H:%M:%S')),
         
        (user_id, plant_ids['Jasmine'], 'New Leaves on Jasmine 🌱',
         'Noticed new buds and leaves today. So happy to see progress! The sunshine seems to be helping a lot.',
         json.dumps(['jasmine_buds.svg']), 'Observation',
         (today - timedelta(days=4)).strftime('%Y-%m-%d %H:%M:%S')),
         
        (user_id, plant_ids['Mint'], 'Watering Schedule Update',
         'Changed watering to once daily as the weather is getting hotter. Mint likes damp soil, so checking moisture levels in the morning.',
         json.dumps([]), 'Care',
         (today - timedelta(days=6)).strftime('%Y-%m-%d %H:%M:%S')),
         
        (user_id, plant_ids['Rose'], 'Rose is Blooming! 🌹',
         'First bloom of the season! So beautiful and fragrant. It has a gorgeous deep red color.',
         json.dumps(['rose_bloom.svg']), 'Milestone',
         (today - timedelta(days=7)).strftime('%Y-%m-%d %H:%M:%S'))
    ]
    
    # We will insert these 5 core ones plus add dummy entries to reach 18 entries in total as in the mockup!
    # Having 18 entries will match "18 Journal Entries" on Profile and Journal statistics perfectly!
    for i in range(13):
        # Additional historical entries
        tag = ['Care', 'Feeding', 'Observation', 'Milestone'][i % 4]
        journal_entries.append((
            user_id, 
            plant_ids['Snake Plant' if i % 2 == 0 else 'Money Plant'],
            f'Regular Maintenance Log #{i+1}',
            f'Conducted routine health check. The leaves are firm and free of pests. Soil moisture is optimal.',
            json.dumps([]),
            tag,
            (today - timedelta(days=8 + i)).strftime('%Y-%m-%d %H:%M:%S')
        ))
        
    cursor.executemany("""
        INSERT INTO garden_journal (user_id, plant_id, title, note, image, category, created_at)
        VALUES (?, ?, ?, ?, ?, ?, ?)
    """, journal_entries)
    print(f"Seeded {len(journal_entries)} garden journal entries.")

    conn.commit()
    conn.close()
    print("Database initialization complete.")

if __name__ == '__main__':
    init_db()
