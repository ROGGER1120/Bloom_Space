-- Enable Foreign Keys
PRAGMA foreign_keys = ON;

-- Users Table
CREATE TABLE IF NOT EXISTS users (
    user_id INTEGER PRIMARY KEY AUTOINCREMENT,
    full_name TEXT NOT NULL,
    email TEXT UNIQUE NOT NULL,
    password TEXT NOT NULL,
    profile_image TEXT,
    bio TEXT,
    phone TEXT,
    location TEXT,
    timezone TEXT DEFAULT '(GMT+05:30) India Standard Time (IST)',
    preferences TEXT -- JSON string for settings like dark_mode, temp_unit, date_format, etc.
);

-- My Plants Table
CREATE TABLE IF NOT EXISTS my_plants (
    plant_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    plant_name TEXT NOT NULL,
    species TEXT,
    watering_frequency INTEGER, -- in days
    sunlight TEXT, -- Low to Bright, Bright Indirect Light, Bright Direct Light, etc.
    image TEXT,
    location TEXT DEFAULT 'Indoor', -- Indoor, Outdoor
    last_watered_date TEXT, -- YYYY-MM-DD
    next_watering_date TEXT, -- YYYY-MM-DD
    status TEXT DEFAULT 'Healthy', -- Healthy, Needs Water, Needs Attention
    date_added TEXT, -- YYYY-MM-DD
    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- Plant Library Table
CREATE TABLE IF NOT EXISTS plant_library (
    library_id INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_name TEXT NOT NULL,
    botanical_name TEXT,
    care_level TEXT, -- Easy, Moderate, Hard
    sunlight TEXT,
    watering TEXT, -- e.g., "Water every 7-10 days"
    description TEXT,
    category TEXT, -- Succulent, Indoor Plant, Flowering Plant, Edible Plant, Climber, Herb
    image TEXT,
    best_season TEXT DEFAULT 'All Year'
);

-- Watering Schedule Table
CREATE TABLE IF NOT EXISTS watering_schedule (
    schedule_id INTEGER PRIMARY KEY AUTOINCREMENT,
    plant_id INTEGER NOT NULL,
    watering_date TEXT NOT NULL, -- YYYY-MM-DD
    status TEXT DEFAULT 'Pending', -- Pending, Completed
    FOREIGN KEY(plant_id) REFERENCES my_plants(plant_id) ON DELETE CASCADE
);

-- Garden Journal Table
CREATE TABLE IF NOT EXISTS garden_journal (
    journal_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    plant_id INTEGER,
    title TEXT NOT NULL,
    note TEXT NOT NULL,
    image TEXT, -- JSON string or comma-separated image paths
    category TEXT DEFAULT 'Observation', -- Care, Feeding, Observation, Milestone
    created_at TEXT NOT NULL, -- YYYY-MM-DD HH:MM:SS or YYYY-MM-DD
    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY(plant_id) REFERENCES my_plants(plant_id) ON DELETE SET NULL
);

-- Notifications Table
CREATE TABLE IF NOT EXISTS notifications (
    notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    plant_id INTEGER,
    title TEXT NOT NULL,
    message TEXT NOT NULL,
    category TEXT DEFAULT 'info', -- e.g. success, error, info, watering, attention
    is_read INTEGER DEFAULT 0, -- 0 for unread, 1 for read
    created_at TEXT NOT NULL, -- YYYY-MM-DD HH:MM:SS
    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    FOREIGN KEY(plant_id) REFERENCES my_plants(plant_id) ON DELETE SET NULL
);

-- Password Resets Table
CREATE TABLE IF NOT EXISTS password_resets (
    email TEXT PRIMARY KEY,
    token TEXT NOT NULL,
    expires_at TEXT NOT NULL
);

-- Plant Requests Table
CREATE TABLE IF NOT EXISTS plant_requests (
    request_id INTEGER PRIMARY KEY AUTOINCREMENT,
    user_id INTEGER NOT NULL,
    plant_name TEXT NOT NULL,
    botanical_name TEXT,
    care_level TEXT, -- Easy, Moderate, Hard
    sunlight TEXT,
    watering TEXT,
    description TEXT,
    category TEXT,
    votes_count INTEGER DEFAULT 1,
    status TEXT DEFAULT 'Pending', -- Pending, Approved
    created_at TEXT NOT NULL,
    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
);

-- Request Votes Table
CREATE TABLE IF NOT EXISTS request_votes (
    vote_id INTEGER PRIMARY KEY AUTOINCREMENT,
    request_id INTEGER NOT NULL,
    user_id INTEGER NOT NULL,
    FOREIGN KEY(request_id) REFERENCES plant_requests(request_id) ON DELETE CASCADE,
    FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE,
    UNIQUE(request_id, user_id)
);

