import os
import sqlite3
import json
import requests
import calendar
from datetime import datetime, timedelta
from zoneinfo import available_timezones
from flask import Flask, render_template, request, redirect, url_for, session, g, flash, jsonify
from werkzeug.security import generate_password_hash, check_password_hash
from werkzeug.utils import secure_filename
from config import Config
from authlib.integrations.flask_client import OAuth
from flask_wtf.csrf import CSRFProtect

app = Flask(__name__)
app.config.from_object(Config)
csrf = CSRFProtect(app)

# Ensure upload directory exists
os.makedirs(app.config['UPLOAD_FOLDER'], exist_ok=True)

# --- OAUTH SETUP ---
oauth = OAuth(app)
google = oauth.register(
    name='google',
    client_id=app.config['GOOGLE_CLIENT_ID'],
    client_secret=app.config['GOOGLE_CLIENT_SECRET'],
    access_token_url='https://oauth2.googleapis.com/token',
    access_token_params=None,
    authorize_url='https://accounts.google.com/o/oauth2/v2/auth',
    authorize_params=None,
    api_base_url='https://openidconnect.googleapis.com/v1/',
    userinfo_endpoint='https://openidconnect.googleapis.com/v1/userinfo',
    jwks_uri='https://www.googleapis.com/oauth2/v3/certs',
    client_kwargs={
        'scope': 'openid email profile',
        'verify': not app.debug  # Disable SSL verification in debug mode for local development certificate/handshake issues
    }
)

# Database Connection Helper
def get_db():
    db = getattr(g, '_database', None)
    if db is None:
        db = g._database = sqlite3.connect(app.config['DATABASE'])
        db.row_factory = sqlite3.Row
        # Enable foreign key support
        db.execute("PRAGMA foreign_keys = ON")
        # Ensure notifications table exists
        db.execute("""
            CREATE TABLE IF NOT EXISTS notifications (
                notification_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                plant_id INTEGER,
                title TEXT NOT NULL,
                message TEXT NOT NULL,
                category TEXT DEFAULT 'info',
                is_read INTEGER DEFAULT 0,
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                FOREIGN KEY(plant_id) REFERENCES my_plants(plant_id) ON DELETE SET NULL
            )
        """)
        
        # Ensure password_resets table exists
        db.execute("""
            CREATE TABLE IF NOT EXISTS password_resets (
                email TEXT PRIMARY KEY,
                token TEXT NOT NULL,
                expires_at TEXT NOT NULL
            )
        """)

        # Ensure plant_requests table exists
        db.execute("""
            CREATE TABLE IF NOT EXISTS plant_requests (
                request_id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                plant_name TEXT NOT NULL,
                botanical_name TEXT,
                care_level TEXT,
                sunlight TEXT,
                watering TEXT,
                description TEXT,
                category TEXT,
                votes_count INTEGER DEFAULT 1,
                status TEXT DEFAULT 'Pending',
                created_at TEXT NOT NULL,
                FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE
            )
        """)

        # Ensure request_votes table exists
        db.execute("""
            CREATE TABLE IF NOT EXISTS request_votes (
                vote_id INTEGER PRIMARY KEY AUTOINCREMENT,
                request_id INTEGER NOT NULL,
                user_id INTEGER NOT NULL,
                FOREIGN KEY(request_id) REFERENCES plant_requests(request_id) ON DELETE CASCADE,
                FOREIGN KEY(user_id) REFERENCES users(user_id) ON DELETE CASCADE,
                UNIQUE(request_id, user_id)
            )
        """)
        
        # Dynamic migration: ensure best_season column exists in plant_library
        try:
            db.execute("SELECT best_season FROM plant_library LIMIT 1")
        except sqlite3.OperationalError:
            db.execute("ALTER TABLE plant_library ADD COLUMN best_season TEXT DEFAULT 'All Year'")
            db.execute("UPDATE plant_library SET best_season = 'Spring' WHERE plant_name IN ('Peace Lily', 'Rose', 'Mint')")
            db.execute("UPDATE plant_library SET best_season = 'Summer' WHERE plant_name IN ('Jasmine', 'Green Chilli', 'Tulsi (Holy Basil)', 'Curry Leaves')")
            db.execute("UPDATE plant_library SET best_season = 'Winter' WHERE plant_name = 'Coriander'")
            db.execute("UPDATE plant_library SET best_season = 'Autumn' WHERE plant_name = 'Spanish Plant'")
            
        db.commit()
    return db

@app.teardown_appcontext
def close_connection(exception):
    db = getattr(g, '_database', None)
    if db is not None:
        db.close()

# Session check decorator
def login_required(f):
    from functools import wraps
    @wraps(f)
    def decorated_function(*args, **kwargs):
        if 'user_id' not in session:
            return redirect(url_for('login'))
        
        # Verify user exists in database to avoid stale session 500 errors
        db = get_db()
        user = db.execute("SELECT user_id FROM users WHERE user_id = ?", (session['user_id'],)).fetchone()
        if not user:
            session.clear()
            return redirect(url_for('login'))
            
        return f(*args, **kwargs)
    return decorated_function


DEFAULT_PLANT_CATEGORIES = [
    'Indoor Plant',
    'Succulent',
    'Flowering Plant',
    'Edible Plant',
    'Climber',
    'Herb'
]

DEFAULT_PROFILE_TIMEZONE = 'Asia/Kolkata'


def get_plant_category_options(db):
    library_categories = [
        row['category'].strip()
        for row in db.execute(
            "SELECT DISTINCT category FROM plant_library WHERE category IS NOT NULL AND TRIM(category) != '' ORDER BY category"
        ).fetchall()
    ]
    ordered_defaults = [category for category in DEFAULT_PLANT_CATEGORIES if category in library_categories]
    extra_categories = [category for category in library_categories if category not in DEFAULT_PLANT_CATEGORIES]
    missing_defaults = [category for category in DEFAULT_PLANT_CATEGORIES if category not in library_categories]
    return ordered_defaults + extra_categories + missing_defaults


def resolve_species_value(form):
    selected_species = (form.get('species') or '').strip()
    custom_species = (form.get('species_other') or '').strip()

    if selected_species == 'Other':
        return custom_species
    if selected_species:
        return selected_species
    return custom_species


def get_timezone_options(current_timezone=''):
    try:
        timezone_options = sorted(available_timezones())
    except Exception:
        timezone_options = []

    has_legacy_value = bool(current_timezone and current_timezone not in timezone_options)
    if has_legacy_value:
        timezone_options.insert(0, current_timezone)

    if DEFAULT_PROFILE_TIMEZONE not in timezone_options:
        timezone_options.insert(1 if has_legacy_value else 0, DEFAULT_PROFILE_TIMEZONE)

    return timezone_options


def get_month_range(reference_dt=None):
    current_dt = reference_dt or datetime.now()
    month_start = current_dt.replace(day=1).date()
    _, last_day = calendar.monthrange(month_start.year, month_start.month)
    month_end = current_dt.replace(day=last_day).date()
    return month_start.isoformat(), month_end.isoformat()


def get_watering_action_count(db, user_id, start_date=None, end_date=None):
    query = """
        SELECT COUNT(*)
        FROM garden_journal
        WHERE user_id = ? AND title LIKE 'Watered %'
    """
    params = [user_id]

    if start_date:
        query += " AND date(created_at) >= ?"
        params.append(start_date)
    if end_date:
        query += " AND date(created_at) <= ?"
        params.append(end_date)

    return db.execute(query, params).fetchone()[0]


def get_recent_care_activities(db, user_id, limit=6):
    return db.execute("""
        SELECT
            CASE WHEN j.title LIKE 'Watered %' THEN 'watering' ELSE 'journal' END AS type,
            j.title AS name,
            COALESCE(j.category, 'Activity') AS detail,
            j.created_at
        FROM garden_journal j
        WHERE j.user_id = ?
        ORDER BY datetime(j.created_at) DESC, j.journal_id DESC
        LIMIT ?
    """, (user_id, limit)).fetchall()


def get_watering_trend(db, user_id, reference_dt=None, days=7):
    current_dt = reference_dt or datetime.now()
    today = current_dt.date()
    start_day = today - timedelta(days=days - 1)

    rows = db.execute("""
        SELECT date(created_at) AS activity_date, COUNT(*) AS total
        FROM garden_journal
        WHERE user_id = ?
          AND title LIKE 'Watered %'
          AND date(created_at) BETWEEN ? AND ?
        GROUP BY date(created_at)
    """, (user_id, start_day.isoformat(), today.isoformat())).fetchall()
    counts_by_day = {row['activity_date']: row['total'] for row in rows}

    dates = [start_day + timedelta(days=index) for index in range(days)]
    max_count = max([counts_by_day.get(day.isoformat(), 0) for day in dates], default=0)

    trend = []
    for day in dates:
        count = counts_by_day.get(day.isoformat(), 0)
        if max_count > 0:
            height_pct = max(12, round((count / max_count) * 95)) if count > 0 else 0
        else:
            height_pct = 0

        trend.append({
            'label': 'Today' if day == today else day.strftime('%a'),
            'count': count,
            'height_pct': height_pct,
            'is_today': day == today
        })

    return trend


def get_care_streak_days(db, user_id, reference_dt=None):
    current_dt = reference_dt or datetime.now()
    cursor_day = current_dt.date()

    activity_dates = {
        row['activity_date']
        for row in db.execute("""
            SELECT DISTINCT date(created_at) AS activity_date
            FROM garden_journal
            WHERE user_id = ?
        """, (user_id,)).fetchall()
        if row['activity_date']
    }

    streak = 0
    while cursor_day.isoformat() in activity_dates:
        streak += 1
        cursor_day -= timedelta(days=1)

    return streak

# Context Processor for User Info (available in all templates)
@app.context_processor
def inject_user():
    today = datetime.now().date()
    tomorrow = today + timedelta(days=1)
    
    context = {
        'datetime_today': today,
        'datetime_tomorrow': tomorrow,
        'datetime_now': datetime.now(),
        'current_user': None
    }
    
    if 'user_id' in session:
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE user_id = ?", (session['user_id'],)).fetchone()
        if user:
            user_dict = dict(user)
            # Parse preferences JSON
            try:
                user_dict['preferences'] = json.loads(user_dict['preferences']) if user_dict['preferences'] else {}
            except Exception:
                user_dict['preferences'] = {}
            context['current_user'] = user_dict
            
    return context

# Dynamic relative date calculations
def get_relative_date_string(date_str):
    if not date_str:
        return 'Never'
    
    # Check if not a string (date/datetime object)
    if not isinstance(date_str, str):
        try:
            target_date = date_str if not hasattr(date_str, 'date') else date_str.date()
        except Exception:
            return str(date_str)
    else:
        try:
            target_date = datetime.strptime(date_str, '%Y-%m-%d').date()
        except ValueError:
            return date_str
            
    today = datetime.now().date()
    diff = (target_date - today).days
    
    if diff == 0:
        return 'Today'
    elif diff == 1:
        return 'In 1 day'
    elif diff == -1:
        return '1 day ago'
    elif diff > 1:
        return f'In {diff} days'
    else:
        return f'{abs(diff)} days ago'

app.jinja_env.filters['relative_date'] = get_relative_date_string

# Format dates to readable e.g., "Jul 30, 2026"
def format_date_str(date_str):
    if not date_str:
        return ''
        
    # Check if not a string (date/datetime object)
    if not isinstance(date_str, str):
        try:
            return date_str.strftime('%b %d, %Y')
        except Exception:
            return str(date_str)
            
    try:
        # Check if contains time
        if ' ' in date_str:
            dt = datetime.strptime(date_str, '%Y-%m-%d %H:%M:%S')
        else:
            dt = datetime.strptime(date_str, '%Y-%m-%d')
        return dt.strftime('%b %d, %Y')
    except ValueError:
        return date_str

app.jinja_env.filters['format_date'] = format_date_str

# --- AUTH MODULE ---

@app.route('/login', methods=['GET', 'POST'])
def login():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        email = request.form.get('email')
        password = request.form.get('password')
        remember = request.form.get('remember')
        
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        
        if user and check_password_hash(user['password'], password):
            session['user_id'] = user['user_id']
            session['user_name'] = user['full_name']
            if remember:
                session.permanent = True
            flash('Logged in successfully!', 'success')
            return redirect(url_for('dashboard'))
        else:
            flash('Invalid email or password.', 'error')
            
    return render_template('login.html', active_form='login')

@app.route('/register', methods=['GET', 'POST'])
def register():
    if 'user_id' in session:
        return redirect(url_for('dashboard'))
        
    if request.method == 'POST':
        full_name = request.form.get('full_name')
        email = request.form.get('email')
        password = request.form.get('password')
        
        if not full_name or not email or not password:
            flash('All fields are required.', 'error')
            return render_template('login.html', active_form='signup')
            
        db = get_db()
        existing = db.execute("SELECT user_id FROM users WHERE email = ?", (email,)).fetchone()
        if existing:
            flash('Email address already registered.', 'error')
            return render_template('login.html', active_form='signup')
            
        hashed_password = generate_password_hash(password)
        default_preferences = {
            'dark_mode': False,
            'temp_unit': 'C',
            'date_format': 'DD MMM YYYY',
            'start_of_week': 'Sunday',
            'default_view': 'Grid',
            'language': 'English'
        }
        
        try:
            cursor = db.cursor()
            cursor.execute("""
                INSERT INTO users (full_name, email, password, profile_image, bio, timezone, preferences)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                full_name,
                email,
                hashed_password,
                'default_profile.svg',
                'New Plant Parent 🌱',
                '(GMT+05:30) India Standard Time (IST)',
                json.dumps(default_preferences)
            ))
            db.commit()
            
            # Auto-login after registration
            user_id = cursor.lastrowid
            session['user_id'] = user_id
            session['user_name'] = full_name
            flash('Registration successful! Welcome to Bloom Space.', 'success')
            return redirect(url_for('dashboard'))
        except Exception as e:
            db.rollback()
            flash(f'An error occurred: {str(e)}', 'error')
            return render_template('login.html', active_form='signup')
            
    return render_template('login.html', active_form='signup')

@app.route('/logout')
def logout():
    session.clear()
    flash('You have been logged out.', 'info')
    return redirect(url_for('login'))

@app.route('/logout-confirm', methods=['GET', 'POST'])
@login_required
def logout_confirm():
    if request.method == 'POST':
        session.clear()
        return redirect(url_for('login'))
    return render_template('logout.html')

# --- GOOGLE OAUTH ---

@app.route('/auth/google')
def google_login():
    """Redirect user to Google's OAuth 2.0 consent screen."""
    if not app.config.get('GOOGLE_CLIENT_ID'):
        flash('Google login is not configured. Please contact the administrator.', 'error')
        return redirect(url_for('login'))
    redirect_uri = url_for('google_callback', _external=True)
    return google.authorize_redirect(redirect_uri)

@app.route('/auth/google/callback')
def google_callback():
    """Handle the OAuth 2.0 callback from Google."""
    try:
        token = google.authorize_access_token()
    except Exception as e:
        print("GOOGLE AUTH ERROR:", str(e))
        import traceback
        traceback.print_exc()
        flash(f'Google authentication failed: {str(e)}', 'error')
        return redirect(url_for('login'))

    # Fetch user info from Google
    user_info = token.get('userinfo')
    if not user_info:
        flash('Could not retrieve your Google account information.', 'error')
        return redirect(url_for('login'))

    google_email = user_info.get('email')
    google_name  = user_info.get('name', google_email)
    google_picture = user_info.get('picture', 'default_profile.svg')

    if not google_email:
        flash('Google did not provide an email address. Please try again.', 'error')
        return redirect(url_for('login'))

    db = get_db()
    user = db.execute("SELECT * FROM users WHERE email = ?", (google_email,)).fetchone()

    if user:
        # Existing user — log them in
        session['user_id']   = user['user_id']
        session['user_name'] = user['full_name']
        flash(f'Welcome back, {user["full_name"]}! Signed in with Google.', 'success')
    else:
        # New user — auto-create account
        default_preferences = json.dumps({
            'dark_mode': False,
            'temp_unit': 'C',
            'date_format': 'DD MMM YYYY',
            'start_of_week': 'Sunday',
            'default_view': 'Grid',
            'language': 'English'
        })
        try:
            from secrets import token_hex
            random_pw = token_hex(16)
            hashed_password = generate_password_hash(random_pw)
            
            cursor = db.cursor()
            cursor.execute("""
                INSERT INTO users (full_name, email, password, profile_image, bio, timezone, preferences)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (
                google_name,
                google_email,
                hashed_password,  # Satisfies the password NOT NULL constraint
                google_picture,
                'New Plant Parent 🌱',
                '(GMT+05:30) India Standard Time (IST)',
                default_preferences
            ))
            db.commit()
            session['user_id']   = cursor.lastrowid
            session['user_name'] = google_name
            flash(f'Welcome to Bloom Space, {google_name}! 🌱 Your account has been created.', 'success')
        except Exception as e:
            db.rollback()
            print("DB INSERT ERROR:", str(e))
            flash(f'Could not create your account: {str(e)}', 'error')
            return redirect(url_for('login'))

    return redirect(url_for('dashboard'))

# --- DASHBOARD ---

def ensure_user_data_seeded(db, user_id):
    count = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ?", (user_id,)).fetchone()[0]
    if count > 0:
        return
        
    today = datetime.now().date()
    
    plants_data = [
        ('Aloe Vera', 'Succulent', 4, 'Bright Indirect Light', 'aloe_vera.svg', 'Indoor', today - timedelta(days=4), today, 'Healthy', today - timedelta(days=30)),
        ('Snake Plant', 'Indoor Plant', 7, 'Low to Bright Light', 'snake_plant.svg', 'Indoor', today - timedelta(days=6), today + timedelta(days=1), 'Healthy', today - timedelta(days=30)),
        ('Rose', 'Flowering Plant', 3, 'Bright Direct Light', 'rose.svg', 'Outdoor', today - timedelta(days=4), today - timedelta(days=1), 'Needs Water', today - timedelta(days=30)),
        ('Jasmine', 'Flowering Plant', 3, 'Bright Direct Light', 'jasmine.svg', 'Outdoor', today - timedelta(days=2), today + timedelta(days=1), 'Healthy', today - timedelta(days=5)),
        ('Green Chilli', 'Edible Plant', 3, 'Bright Direct Light', 'green_chilli.svg', 'Outdoor', today - timedelta(days=5), today - timedelta(days=2), 'Needs Water', today - timedelta(days=5)),
        ('Peace Lily', 'Indoor Plant', 5, 'Low to Bright Light', 'peace_lily.svg', 'Indoor', today - timedelta(days=5), today, 'Healthy', today - timedelta(days=5)),
        ('Money Plant', 'Climber', 7, 'Low to Bright Light', 'money_plant.svg', 'Indoor', today - timedelta(days=3), today + timedelta(days=4), 'Healthy', today - timedelta(days=3)),
        ('Spanish Plant', 'Indoor Plant', 7, 'Low to Bright Light', 'spanish_plant.svg', 'Indoor', today - timedelta(days=3), today, 'Needs Attention', today - timedelta(days=3)),
        ('Tulsi (Holy Basil)', 'Herb', 2, 'Bright Direct Light', 'tulsi.svg', 'Outdoor', today - timedelta(days=2), today, 'Healthy', today - timedelta(days=2)),
        ('Mint', 'Herb', 3, 'Bright Direct Light', 'mint.svg', 'Indoor', today - timedelta(days=2), today + timedelta(days=1), 'Healthy', today - timedelta(days=2))
    ]
    
    plant_ids = {}
    for name, species, freq, sun, img, loc, last_w, next_w, stat, date_add in plants_data:
        cursor = db.execute("""
            INSERT INTO my_plants (user_id, plant_name, species, watering_frequency, sunlight, image, location, last_watered_date, next_watering_date, status, date_added)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, name, species, freq, sun, img, loc, last_w.strftime('%Y-%m-%d'), next_w.strftime('%Y-%m-%d'), stat, date_add.strftime('%Y-%m-%d')))
        plant_ids[name] = cursor.lastrowid
        
    db.execute("INSERT INTO watering_schedule (plant_id, watering_date, status) VALUES (?, ?, ?)", 
               (plant_ids['Aloe Vera'], today.strftime('%Y-%m-%d'), 'Pending'))
    db.execute("INSERT INTO watering_schedule (plant_id, watering_date, status) VALUES (?, ?, ?)", 
               (plant_ids['Rose'], (today - timedelta(days=1)).strftime('%Y-%m-%d'), 'Pending'))
    db.execute("INSERT INTO watering_schedule (plant_id, watering_date, status) VALUES (?, ?, ?)", 
               (plant_ids['Green Chilli'], (today - timedelta(days=2)).strftime('%Y-%m-%d'), 'Pending'))
    db.execute("INSERT INTO watering_schedule (plant_id, watering_date, status) VALUES (?, ?, ?)", 
               (plant_ids['Peace Lily'], today.strftime('%Y-%m-%d'), 'Pending'))

    journal_entries = [
        (user_id, plant_ids['Aloe Vera'], 'You watered Aloe Vera', 
         'Watered in the morning, soil was dry.', json.dumps([]), 'Care', today.strftime('%Y-%m-%d') + ' 08:30:00'),
        (user_id, plant_ids['Green Chilli'], 'You added Green Chilli to your garden', 
         'Added a new edible plant to the balcony collection.', json.dumps([]), 'Milestone', (today - timedelta(days=5)).strftime('%Y-%m-%d') + ' 10:00:00'),
        (user_id, plant_ids['Peace Lily'], 'You completed care for Peace Lily', 
         'Pruned yellow leaves and checked soil moisture.', json.dumps([]), 'Care', (today - timedelta(days=2)).strftime('%Y-%m-%d') + ' 15:30:00')
    ]
    for uid, pid, title, note, img, cat, dt in journal_entries:
        db.execute("""
            INSERT INTO garden_journal (user_id, plant_id, title, note, image, category, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (uid, pid, title, note, img, cat, dt))
        
    db.commit()
    
    # Also seed notifications for this user
    ensure_user_notifications_seeded(db, user_id)

def ensure_user_notifications_seeded(db, user_id):
    count = db.execute("SELECT COUNT(*) FROM notifications WHERE user_id = ?", (user_id,)).fetchone()[0]
    if count > 0:
        return
        
    # Get user's plants to tie notifications to real plants if possible
    plants = db.execute("SELECT * FROM my_plants WHERE user_id = ?", (user_id,)).fetchall()
    plant_dict = {p['plant_name']: p['plant_id'] for p in plants}
    
    # We will seed some standard notifications
    today = datetime.now()
    yesterday = today - timedelta(days=1)
    two_days_ago = today - timedelta(days=2)
    
    has_rose = 'Rose' in plant_dict
    has_chilli = 'Green Chilli' in plant_dict
    has_lily = 'Peace Lily' in plant_dict
    has_spanish = 'Spanish Plant' in plant_dict
    
    notifications = [
        (user_id, plant_dict.get('Rose') if has_rose else None, 'Watering Overdue!', 
         "Your Rose needs watering (scheduled for yesterday)." if has_rose else "Your Rose needs watering.", 
         'watering', 0, yesterday.strftime('%Y-%m-%d %H:%M:%S')),
        (user_id, plant_dict.get('Spanish Plant') if has_spanish else None, 'Plant Needs Attention', 
         "Spanish Plant is showing signs of stress. Check its light levels." if has_spanish else "One of your plants is showing signs of stress.", 
         'attention', 0, yesterday.strftime('%Y-%m-%d %H:%M:%S')),
        (user_id, plant_dict.get('Peace Lily') if has_lily else None, 'Watering Scheduled', 
         "Peace Lily is scheduled for watering today." if has_lily else "Peace Lily is scheduled for watering today.", 
         'watering', 0, today.strftime('%Y-%m-%d %H:%M:%S')),
        (user_id, plant_dict.get('Green Chilli') if has_chilli else None, 'New Plant Added!', 
         "Green Chilli was successfully added to your balcony garden." if has_chilli else "A new plant was added to your garden.", 
         'info', 1, two_days_ago.strftime('%Y-%m-%d %H:%M:%S'))
    ]
    
    for uid, pid, title, msg, cat, is_r, dt in notifications:
        db.execute("""
            INSERT INTO notifications (user_id, plant_id, title, message, category, is_read, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (uid, pid, title, msg, cat, is_r, dt))
    db.commit()

def check_and_generate_dynamic_notifications(db, user_id):
    today = datetime.now()
    today_str = today.strftime('%Y-%m-%d')
    
    # Fetch all plants for user
    plants = db.execute("SELECT * FROM my_plants WHERE user_id = ?", (user_id,)).fetchall()
    
    cursor = db.cursor()
    
    for plant in plants:
        plant_id = plant['plant_id']
        plant_name = plant['plant_name']
        next_w_str = plant['next_watering_date']
        status = plant['status']
        
        # 1. Overdue Watering check
        if status == 'Needs Water' or (next_w_str and next_w_str < today_str):
            # Check if active unread notification already exists for this plant's overdue status
            exists = cursor.execute("""
                SELECT COUNT(*) FROM notifications 
                WHERE user_id = ? AND is_read = 0 AND title = 'Watering Overdue!' AND message LIKE ?
            """, (user_id, f"%{plant_name}%")).fetchone()[0]
            
            if exists == 0:
                cursor.execute("""
                    INSERT INTO notifications (user_id, plant_id, title, message, category, is_read, created_at)
                    VALUES (?, ?, ?, ?, 'watering', 0, ?)
                """, (user_id, plant_id, 'Watering Overdue!', 
                      f"Your {plant_name} needs watering (overdue since {next_w_str or 'yesterday'}).", 
                      today.strftime('%Y-%m-%d %H:%M:%S')))
                      
        # 2. Scheduled Today check
        elif next_w_str == today_str:
            # Check if active unread notification already exists for this plant's today scheduled status
            exists = cursor.execute("""
                SELECT COUNT(*) FROM notifications 
                WHERE user_id = ? AND is_read = 0 AND title = 'Watering Scheduled' AND message LIKE ?
            """, (user_id, f"%{plant_name}%")).fetchone()[0]
            
            if exists == 0:
                cursor.execute("""
                    INSERT INTO notifications (user_id, plant_id, title, message, category, is_read, created_at)
                    VALUES (?, ?, ?, ?, 'watering', 0, ?)
                """, (user_id, plant_id, 'Watering Scheduled', 
                      f"{plant_name} is scheduled for watering today.", 
                      today.strftime('%Y-%m-%d %H:%M:%S')))
                      
        # 3. Needs Attention check
        if status == 'Needs Attention':
            # Check if active unread notification already exists for this plant
            exists = cursor.execute("""
                SELECT COUNT(*) FROM notifications 
                WHERE user_id = ? AND is_read = 0 AND title = 'Plant Needs Attention' AND message LIKE ?
            """, (user_id, f"%{plant_name}%")).fetchone()[0]
            
            if exists == 0:
                cursor.execute("""
                    INSERT INTO notifications (user_id, plant_id, title, message, category, is_read, created_at)
                    VALUES (?, ?, ?, ?, 'attention', 0, ?)
                """, (user_id, plant_id, 'Plant Needs Attention', 
                      f"{plant_name} is showing signs of stress. Check its light and moisture levels.", 
                      today.strftime('%Y-%m-%d %H:%M:%S')))
                      
    db.commit()

def get_weather_emoji(desc):
    if not desc:
        return '⛅'
    desc = desc.lower()
    if 'sun' in desc or 'clear' in desc:
        return '☀️'
    elif 'cloud' in desc or 'overcast' in desc:
        return '☁️'
    elif 'rain' in desc or 'drizzle' in desc or 'shower' in desc:
        return '🌧️'
    elif 'thunder' in desc or 'storm' in desc:
        return '⛈️'
    elif 'snow' in desc or 'ice' in desc or 'sleet' in desc:
        return '❄️'
    elif 'mist' in desc or 'fog' in desc or 'haze' in desc:
        return '🌫️'
    else:
        return '⛅'

# --- SEASONAL SUGGESTIONS LOGIC ---

SEASON_METADATA = {
    'Spring': {
        'name': 'Spring',
        'emoji': '🌸',
        'tagline': 'Time for fresh blooms and green sprouts',
        'class': 'season-spring'
    },
    'Summer': {
        'name': 'Summer',
        'emoji': '☀️',
        'tagline': 'Warm sunshine and high-energy growth',
        'class': 'season-summer'
    },
    'Autumn': {
        'name': 'Autumn',
        'emoji': '🍁',
        'tagline': 'Cool breezes and harvesting mature foliage',
        'class': 'season-autumn'
    },
    'Winter': {
        'name': 'Winter',
        'emoji': '❄️',
        'tagline': 'Hardy evergreens and indoor warmth',
        'class': 'season-winter'
    }
}

SEASONAL_TIPS = {
    'Peace Lily': 'Thrives in the gentle warmth of Spring. Keep soil moist and avoid direct sunlight.',
    'Rose': 'Spring is the active blooming period. Give it plenty of sunshine and regular watering.',
    'Mint': 'Spring is perfect for rapid leafy growth. Prune regularly to encourage bushier growth.',
    'Jasmine': 'Summer heat brings out its intense fragrance. Requires daily watering in hot dry spells.',
    'Green Chilli': 'Loves hot summer days. Make sure it gets 6+ hours of direct sunlight for rich harvest.',
    'Tulsi (Holy Basil)': 'Grows vigorously in warm summer months. Pinch the tops to promote branching.',
    'Curry Leaves': 'Enjoys high temperatures and humidity. Water when the top soil layer feels dry.',
    'Spanish Plant': 'Thrives in the mild temperature of Autumn. Beautiful trailing foliage for balconies.',
    'Coriander': 'Prefers the cool temperatures of Winter. Hot weather causes it to bolt (seed) quickly.',
    'Aloe Vera': 'Can be kept indoors all year round. Winter is its dormant period, so water very sparingly.',
    'Snake Plant': 'Extremely resilient in all seasons. Great for purifying winter indoor air with closed windows.',
    'Money Plant': 'Loves humidity. A great indoor plant to grow all year, but keep away from dry drafty heaters.'
}

def get_season_from_month(month_num):
    if month_num in [3, 4, 5]:
        return 'Spring'
    elif month_num in [6, 7, 8]:
        return 'Summer'
    elif month_num in [9, 10, 11]:
        return 'Autumn'
    else:
        return 'Winter'

def get_seasonal_suggestions_data(db, season):
    # Query plants that are best suited to the season (or 'All Year' as backup)
    # Order by specific season first, then All Year
    plants = db.execute("""
        SELECT * FROM plant_library 
        WHERE best_season = ? OR best_season = 'All Year'
        ORDER BY CASE WHEN best_season = ? THEN 0 ELSE 1 END ASC, plant_name ASC
        LIMIT 4
    """, (season, season)).fetchall()
    
    result = []
    for plant in plants:
        p_dict = dict(plant)
        p_name = p_dict['plant_name']
        p_dict['seasonal_tip'] = SEASONAL_TIPS.get(p_name, f"Ideal for {season} planting. Ensure adequate care and watering during this phase.")
        result.append(p_dict)
    return result

@app.route('/')
@app.route('/dashboard')
@login_required
def dashboard():
    db = get_db()
    user_id = session['user_id']
    
    # 1. Fetch plants counts
    total_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ?", (user_id,)).fetchone()[0]
    
    healthy_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Healthy'", (user_id,)).fetchone()[0]
    needs_water = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Needs Water'", (user_id,)).fetchone()[0]
    needs_attention = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Needs Attention'", (user_id,)).fetchone()[0]
    
    # New plants added this month
    start_of_month = datetime.now().replace(day=1).strftime('%Y-%m-%d')
    new_plants = db.execute("""
        SELECT COUNT(*) FROM my_plants 
        WHERE user_id = ? AND date_added >= ?
    """, (user_id, start_of_month)).fetchone()[0]
    
    # Fetch starter plants for onboarding wizard when total_plants == 0
    starter_plants = db.execute("SELECT * FROM plant_library LIMIT 4").fetchall()
    
    # --- Dynamic Monthly Progress Calculation ---
    current_date = datetime.now()
    month_param = request.args.get('month') # e.g. "2026-07"
    
    # Validate month parameter, default to current month if invalid or missing
    selected_month = None
    if month_param:
        try:
            # check format YYYY-MM
            datetime.strptime(month_param, '%Y-%m')
            selected_month = month_param
        except ValueError:
            pass
    
    if not selected_month:
        selected_month = current_date.strftime('%Y-%m')
        
    y, m = map(int, selected_month.split('-'))
    _, last_day = calendar.monthrange(y, m)
    start_date = f"{selected_month}-01"
    end_date = f"{selected_month}-{last_day:02d}"
    
    # Query completed watering actions count
    tasks_completed_month = get_watering_action_count(db, user_id, start_date, end_date)
    
    # Estimate water used (0.33 Liters per completed watering task)
    water_used_month = round(tasks_completed_month * 0.33, 1)
    
    # Query new plants count
    new_plants_month = db.execute("""
        SELECT COUNT(*) FROM my_plants
        WHERE user_id = ? AND date_added >= ? AND date_added <= ?
    """, (user_id, start_date, end_date)).fetchone()[0]
    
    # Generate dynamic month options for filter dropdown (from 3 months prior to 1 month ahead)
    month_options = []
    for i in range(-3, 2):
        temp_y = current_date.year
        temp_m = current_date.month + i
        while temp_m <= 0:
            temp_y -= 1
            temp_m += 12
        while temp_m > 12:
            temp_y += 1
            temp_m -= 12
        dt = datetime(temp_y, temp_m, 1)
        month_options.append((dt.strftime('%Y-%m'), dt.strftime('%B %Y')))
    # ---------------------------------------------
    
    # 2. Upcoming tasks
    upcoming_tasks = db.execute("""
        SELECT * FROM my_plants
        WHERE user_id = ?
        ORDER BY next_watering_date ASC
        LIMIT 4
    """, (user_id,)).fetchall()
    
    # 3. Recent activities
    recent_activities = db.execute("""
        SELECT j.title, j.created_at, j.category 
        FROM garden_journal j
        WHERE j.user_id = ?
        ORDER BY j.created_at DESC
        LIMIT 3
    """, (user_id,)).fetchall()
    
    # 4. My plants at a glance
    my_plants = db.execute("""
        SELECT mp.*, pl.description AS library_description 
        FROM my_plants mp
        LEFT JOIN plant_library pl ON mp.plant_name = pl.plant_name
        WHERE mp.user_id = ? LIMIT 10
    """, (user_id,)).fetchall()
    
    # 5. Today's schedule tasks (watering due today or overdue)
    today_str = datetime.now().strftime('%Y-%m-%d')
    today_tasks = db.execute("""
        SELECT * FROM my_plants
        WHERE user_id = ? AND next_watering_date <= ?
        ORDER BY next_watering_date ASC
        LIMIT 3
    """, (user_id, today_str)).fetchall()
    
    stats = {
        'total': total_plants,
        'healthy': healthy_plants,
        'needs_water': needs_water,
        'needs_attention': needs_attention,
        'new_plants': new_plants,
        'tasks_completed_month': tasks_completed_month,
        'water_used_month': water_used_month,
        'new_plants_month': new_plants_month,
        'selected_month': selected_month
    }
    
    # 6. Fetch seasonal suggestions
    current_month = datetime.now().month
    current_season = get_season_from_month(current_month)
    season_meta = SEASON_METADATA[current_season]
    seasonal_suggestions = get_seasonal_suggestions_data(db, current_season)
    
    return render_template('dashboard.html', stats=stats, upcoming_tasks=upcoming_tasks, 
                           recent_activities=recent_activities, my_plants=my_plants,
                           today_tasks=today_tasks, month_options=month_options,
                           starter_plants=starter_plants, current_season=current_season,
                           season_meta=season_meta, seasonal_suggestions=seasonal_suggestions)


@app.route('/api/weather')
@login_required
def get_weather():
    db = get_db()
    user_id = session['user_id']
    user = db.execute("SELECT location FROM users WHERE user_id = ?", (user_id,)).fetchone()
    
    location = user['location'] if user and user['location'] else None
    
    if not location:
        lat = request.args.get('lat')
        lon = request.args.get('lon')
        if lat and lon:
            location = f"{lat},{lon}"
        else:
            location = "Delhi"
            
    try:
        url = f"https://wttr.in/{location}?format=j1"
        r = requests.get(url, timeout=5)
        r.raise_for_status()
        data = r.json()
        
        curr = data['current_condition'][0]
        astro = data['weather'][0]['astronomy'][0]
        
        weather_info = {
            'success': True,
            'temp': f"{curr['temp_C']}°C",
            'condition': curr['weatherDesc'][0]['value'],
            'emoji': get_weather_emoji(curr['weatherDesc'][0]['value']),
            'humidity': f"{curr['humidity']}%",
            'wind': f"{curr['windspeedKmph']} km/h",
            'sunrise': astro['sunrise'],
            'sunset': astro['sunset'],
            'location_resolved': location
        }
        return jsonify(weather_info)
    except Exception as e:
        return jsonify({
            'success': False,
            'message': str(e),
            'temp': '29°C',
            'condition': 'Partly Cloudy',
            'emoji': '⛅',
            'humidity': '61%',
            'wind': '12 km/h',
            'sunrise': '6:05 AM',
            'sunset': '6:57 PM',
            'location_resolved': 'Delhi'
        })


@app.route('/api/seasonal-suggestions')
@login_required
def get_seasonal_suggestions_api():
    db = get_db()
    season = request.args.get('season')
    
    if season not in ['Spring', 'Summer', 'Autumn', 'Winter']:
        current_month = datetime.now().month
        season = get_season_from_month(current_month)
        
    meta = SEASON_METADATA[season]
    suggestions = get_seasonal_suggestions_data(db, season)
    
    return jsonify({
        'success': True,
        'season': season,
        'metadata': meta,
        'suggestions': suggestions
    })


# --- MY PLANTS ---

@app.route('/myplants', methods=['GET'])
@login_required
def myplants():
    db = get_db()
    user_id = session['user_id']
    
    search_query = request.args.get('search', '').strip()
    status_filter = request.args.get('status', 'All Status')
    
    # Sub-statistics
    total_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ?", (user_id,)).fetchone()[0]
    healthy_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Healthy'", (user_id,)).fetchone()[0]
    needs_water = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Needs Water'", (user_id,)).fetchone()[0]
    needs_attention = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Needs Attention'", (user_id,)).fetchone()[0]
    new_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND date_added >= ?", 
                            (user_id, datetime.now().replace(day=1).strftime('%Y-%m-%d'))).fetchone()[0]

    stats = {
        'total': total_plants,
        'healthy': healthy_plants,
        'needs_water': needs_water,
        'needs_attention': needs_attention,
        'new_plants': new_plants
    }

    query = """
        SELECT mp.*, pl.description AS library_description 
        FROM my_plants mp
        LEFT JOIN plant_library pl ON mp.plant_name = pl.plant_name
        WHERE mp.user_id = ?
    """
    params = [user_id]
    
    if search_query:
        query += " AND (mp.plant_name LIKE ? OR mp.species LIKE ?)"
        params.extend([f"%{search_query}%", f"%{search_query}%"])
        
    if status_filter != 'All Status':
        query += " AND mp.status = ?"
        params.append(status_filter)
        
    query += " ORDER BY mp.plant_id DESC"
    
    plants = db.execute(query, params).fetchall()
    
    # Fetch plant library names for Add Plant dropdown helper
    lib_names = db.execute("SELECT plant_name, category, sunlight, watering, care_level FROM plant_library").fetchall()
    category_options = get_plant_category_options(db)
    
    return render_template(
        'myplants.html',
        plants=plants,
        stats=stats,
        lib_names=lib_names,
        category_options=category_options,
        search_query=search_query,
        status_filter=status_filter
    )

@app.route('/myplants/add', methods=['POST'])
@login_required
def add_plant():
    db = get_db()
    user_id = session['user_id']
    
    plant_name = request.form.get('plant_name')
    species = resolve_species_value(request.form)
    watering_frequency = request.form.get('watering_frequency')
    sunlight = request.form.get('sunlight', '')
    location = request.form.get('location', 'Indoor')
    
    if not plant_name or not watering_frequency:
        flash('Plant name and watering frequency are required.', 'error')
        return redirect(url_for('myplants'))
        
    try:
        watering_frequency = int(watering_frequency)
    except ValueError:
        flash('Watering frequency must be a number.', 'error')
        return redirect(url_for('myplants'))

    # Handle image upload
    image_filename = 'default_plant.svg'
    if 'image' in request.files:
        file = request.files['image']
        if file and file.filename != '':
            filename = secure_filename(file.filename)
            unique_filename = f"user_{user_id}_{int(datetime.now().timestamp())}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_filename))
            image_filename = unique_filename
            
    # Calculate dates
    today_str = datetime.now().strftime('%Y-%m-%d')
    next_w_str = (datetime.now() + timedelta(days=watering_frequency)).strftime('%Y-%m-%d')
    
    try:
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO my_plants (user_id, plant_name, species, watering_frequency, sunlight, image, location, last_watered_date, next_watering_date, status, date_added)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, plant_name, species, watering_frequency, sunlight, image_filename, location, today_str, next_w_str, 'Healthy', today_str))
        
        plant_id = cursor.lastrowid
        
        # Add a pending watering schedule task
        cursor.execute("""
            INSERT INTO watering_schedule (plant_id, watering_date, status)
            VALUES (?, ?, ?)
        """, (plant_id, next_w_str, 'Pending'))
        
        # Create a journal entry automatically
        cursor.execute("""
            INSERT INTO garden_journal (user_id, plant_id, title, note, image, category, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, plant_id, f"Welcomed {plant_name} to the family! 🎉", 
              f"Added a new {species or 'plant'} to my collection. Location set to {location}. Excited to watch it grow!", 
              json.dumps([]), 'Milestone', datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
              
        # Add a notification
        cursor.execute("""
            INSERT INTO notifications (user_id, plant_id, title, message, category, is_read, created_at)
            VALUES (?, ?, ?, ?, 'success', 0, ?)
        """, (user_id, plant_id, 'New Plant Added!', 
              f"{plant_name} was successfully added to your garden collection.", 
              datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
              
        db.commit()
        flash(f'Successfully added {plant_name}!', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error adding plant: {str(e)}', 'error')
        
    return redirect(url_for('myplants'))

@app.route('/myplants/add-starter', methods=['POST'])
@login_required
def add_starter_plant():
    db = get_db()
    user_id = session['user_id']
    plant_name = request.form.get('plant_name')
    
    if not plant_name:
        flash('Plant name is required.', 'error')
        return redirect(request.referrer or url_for('dashboard'))
        
    catalog_item = db.execute("SELECT * FROM plant_library WHERE plant_name = ?", (plant_name,)).fetchone()
    
    if catalog_item:
        species = catalog_item['category']
        sunlight = catalog_item['sunlight']
        image = catalog_item['image']
        w_str = catalog_item['watering'].lower()
        if '1-2' in w_str or 'daily' in w_str:
            freq = 2
        elif '2-3' in w_str:
            freq = 3
        elif '5-7' in w_str:
            freq = 6
        elif '7-10' in w_str:
            freq = 7
        elif '10-14' in w_str:
            freq = 12
        else:
            freq = 5
    else:
        species = 'Indoor Plant'
        sunlight = 'Bright Indirect Light'
        image = 'default_plant.svg'
        freq = 7
        
    location = 'Indoor'
    today_str = datetime.now().strftime('%Y-%m-%d')
    next_w_str = (datetime.now() + timedelta(days=freq)).strftime('%Y-%m-%d')
    
    try:
        cursor = db.cursor()
        cursor.execute("""
            INSERT INTO my_plants (user_id, plant_name, species, watering_frequency, sunlight, image, location, last_watered_date, next_watering_date, status, date_added)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
        """, (user_id, plant_name, species, freq, sunlight, image, location, today_str, next_w_str, 'Healthy', today_str))
        
        plant_id = cursor.lastrowid
        
        cursor.execute("""
            INSERT INTO watering_schedule (plant_id, watering_date, status)
            VALUES (?, ?, ?)
        """, (plant_id, next_w_str, 'Pending'))
        
        cursor.execute("""
            INSERT INTO garden_journal (user_id, plant_id, title, note, image, category, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, plant_id, f"Welcomed {plant_name} to your garden! 🎉", 
              f"Added {plant_name} as your starter plant. Next watering is scheduled in {freq} days.", 
              json.dumps([]), 'Milestone', datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
              
        cursor.execute("""
            INSERT INTO notifications (user_id, plant_id, title, message, category, is_read, created_at)
            VALUES (?, ?, ?, ?, 'success', 0, ?)
        """, (user_id, plant_id, 'Starter Plant Added!', 
              f"{plant_name} is now part of your garden!", 
              datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
              
        db.commit()
        flash(f'Awesome! {plant_name} was added to your garden. 🌱', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error adding starter plant: {str(e)}', 'error')
        
    return redirect(request.referrer or url_for('dashboard'))

@app.route('/myplants/edit/<int:plant_id>', methods=['POST'])
@login_required
def edit_plant(plant_id):
    db = get_db()
    user_id = session['user_id']
    
    # Confirm ownership
    plant = db.execute("SELECT * FROM my_plants WHERE plant_id = ? AND user_id = ?", (plant_id, user_id)).fetchone()
    if not plant:
        flash('Plant not found.', 'error')
        return redirect(url_for('myplants'))
        
    plant_name = request.form.get('plant_name')
    species = resolve_species_value(request.form)
    watering_frequency = request.form.get('watering_frequency')
    sunlight = request.form.get('sunlight', '')
    location = request.form.get('location', 'Indoor')
    status = request.form.get('status', 'Healthy')
    
    if not plant_name or not watering_frequency:
        flash('Plant name and watering frequency are required.', 'error')
        return redirect(url_for('myplants'))
        
    try:
        watering_frequency = int(watering_frequency)
    except ValueError:
        flash('Watering frequency must be a number.', 'error')
        return redirect(url_for('myplants'))

    image_filename = plant['image']
    if 'image' in request.files:
        file = request.files['image']
        if file and file.filename != '':
            filename = secure_filename(file.filename)
            unique_filename = f"user_{user_id}_{int(datetime.now().timestamp())}_{filename}"
            file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_filename))
            image_filename = unique_filename
            
    # Recalculate next watering date based on last watered date and new frequency
    last_watered = datetime.strptime(plant['last_watered_date'], '%Y-%m-%d').date()
    next_watering = last_watered + timedelta(days=watering_frequency)
    next_watering_str = next_watering.strftime('%Y-%m-%d')
    
    # Update status automatically if needed, or take selected
    today = datetime.now().date()
    if next_watering < today:
        status = 'Needs Water'
        
    try:
        cursor = db.cursor()
        cursor.execute("""
            UPDATE my_plants
            SET plant_name = ?, species = ?, watering_frequency = ?, sunlight = ?, image = ?, location = ?, next_watering_date = ?, status = ?
            WHERE plant_id = ? AND user_id = ?
        """, (plant_name, species, watering_frequency, sunlight, image_filename, location, next_watering_str, status, plant_id, user_id))
        
        # Update pending schedule date
        cursor.execute("""
            UPDATE watering_schedule
            SET watering_date = ?
            WHERE plant_id = ? AND status = 'Pending'
        """, (next_watering_str, plant_id))
        
        db.commit()
        flash(f'Updated {plant_name} details.', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error updating plant: {str(e)}', 'error')
        
    return redirect(url_for('myplants'))

@app.route('/myplants/delete/<int:plant_id>', methods=['POST', 'GET'])
@login_required
def delete_plant(plant_id):
    db = get_db()
    user_id = session['user_id']
    
    # Verify owner
    plant = db.execute("SELECT * FROM my_plants WHERE plant_id = ? AND user_id = ?", (plant_id, user_id)).fetchone()
    if not plant:
        flash('Plant not found.', 'error')
        return redirect(url_for('myplants'))
        
    try:
        cursor = db.cursor()
        cursor.execute("DELETE FROM my_plants WHERE plant_id = ? AND user_id = ?", (plant_id, user_id))
        db.commit()
        flash(f'Removed {plant["plant_name"]} from your collection.', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error deleting plant: {str(e)}', 'error')
        
    return redirect(url_for('myplants'))

# --- PLANT LIBRARY ---

@app.route('/library')
@login_required
def library():
    db = get_db()
    
    search_query = request.args.get('search', '').strip()
    category = request.args.get('category', 'All Categories')
    location = request.args.get('location', 'All') # Indoor/Outdoor
    difficulty = request.args.get('difficulty', 'All')
    
    query = "SELECT * FROM plant_library WHERE 1=1"
    params = []
    
    if search_query:
        query += " AND (plant_name LIKE ? OR botanical_name LIKE ? OR description LIKE ?)"
        params.extend([f"%{search_query}%", f"%{search_query}%", f"%{search_query}%"])
        
    if category != 'All Categories':
        query += " AND category = ?"
        params.append(category)
        
    if location != 'All':
        if location == 'Indoor':
            query += " AND (category = 'Indoor Plant' OR category = 'Succulent' OR category = 'Climber')"
        elif location == 'Outdoor':
            query += " AND (category = 'Flowering Plant' OR category = 'Edible Plant' OR category = 'Herb')"
            
    if difficulty != 'All':
        query += " AND care_level = ?"
        params.append(difficulty)
        
    query += " ORDER BY plant_name ASC"
    
    library_items = db.execute(query, params).fetchall()
    
    # Get all category list for sidebar search
    categories = ['Succulent', 'Indoor Plant', 'Flowering Plant', 'Edible Plant', 'Climber', 'Herb']
    
    user_id = session['user_id']
    active_tab = request.args.get('tab', 'catalog')
    
    # Fetch pending requests
    requested_items = db.execute("""
        SELECT pr.*, u.full_name AS requester_name,
               EXISTS(SELECT 1 FROM request_votes rv WHERE rv.request_id = pr.request_id AND rv.user_id = ?) AS has_voted
        FROM plant_requests pr
        JOIN users u ON pr.user_id = u.user_id
        WHERE pr.status = 'Pending'
        ORDER BY pr.votes_count DESC, pr.created_at DESC
    """, (user_id,)).fetchall()
    
    # Fetch current season recommendations for library
    current_month = datetime.now().month
    current_season = get_season_from_month(current_month)
    season_meta = SEASON_METADATA[current_season]
    seasonal_suggestions = get_seasonal_suggestions_data(db, current_season)
    
    return render_template('plantlibrary.html', library_items=library_items, categories=categories, 
                           search_query=search_query, selected_category=category, 
                           selected_location=location, selected_difficulty=difficulty,
                           requested_items=requested_items, active_tab=active_tab,
                           current_season=current_season, season_meta=season_meta,
                           seasonal_suggestions=seasonal_suggestions)

@app.route('/library/request', methods=['POST'])
@login_required
def request_plant():
    db = get_db()
    user_id = session['user_id']
    
    plant_name = request.form.get('plant_name', '').strip()
    botanical_name = request.form.get('botanical_name', '').strip()
    category = request.form.get('category', '').strip()
    care_level = request.form.get('care_level', 'Easy').strip()
    sunlight = request.form.get('sunlight', '').strip()
    watering = request.form.get('watering', '').strip()
    description = request.form.get('description', '').strip()
    
    if not plant_name or not category or not sunlight or not watering:
        flash('Please fill in all required fields.', 'error')
        return redirect(url_for('library', tab='requests'))
        
    # Check if the plant is already in the main catalog
    existing_lib = db.execute("SELECT 1 FROM plant_library WHERE LOWER(plant_name) = LOWER(?)", (plant_name,)).fetchone()
    if existing_lib:
        flash(f"'{plant_name}' is already in the plant library catalog!", 'error')
        return redirect(url_for('library', tab='requests'))
        
    # Check if already requested and pending
    existing_req = db.execute("SELECT 1 FROM plant_requests WHERE LOWER(plant_name) = LOWER(?) AND status = 'Pending'", (plant_name,)).fetchone()
    if existing_req:
        flash(f"'{plant_name}' has already been suggested and is pending upvotes!", 'error')
        return redirect(url_for('library', tab='requests'))
        
    try:
        cursor = db.cursor()
        created_at_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
        
        # Insert request with initial vote count of 1
        cursor.execute("""
            INSERT INTO plant_requests (user_id, plant_name, botanical_name, care_level, sunlight, watering, description, category, votes_count, status, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?, ?, 1, 'Pending', ?)
        """, (user_id, plant_name, botanical_name, care_level, sunlight, watering, description, category, created_at_str))
        
        request_id = cursor.lastrowid
        
        # Record the vote from the requester
        cursor.execute("""
            INSERT INTO request_votes (request_id, user_id)
            VALUES (?, ?)
        """, (request_id, user_id))
        
        db.commit()
        flash(f"Successfully requested '{plant_name}'! Once it gets 3 upvotes from the community, it will graduate to the main catalog.", 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error submitting request: {str(e)}', 'error')
        
    return redirect(url_for('library', tab='requests'))


@app.route('/library/request/vote/<int:request_id>', methods=['POST'])
@login_required
def vote_plant_request(request_id):
    db = get_db()
    user_id = session['user_id']
    
    # Check if request exists and is pending
    req = db.execute("SELECT * FROM plant_requests WHERE request_id = ? AND status = 'Pending'", (request_id,)).fetchone()
    if not req:
        flash('Request not found or has already been approved.', 'error')
        return redirect(url_for('library', tab='requests'))
        
    # Check if user has already voted
    has_voted = db.execute("SELECT 1 FROM request_votes WHERE request_id = ? AND user_id = ?", (request_id, user_id)).fetchone()
    if has_voted:
        flash('You have already upvoted this plant suggestion.', 'error')
        return redirect(url_for('library', tab='requests'))
        
    try:
        cursor = db.cursor()
        
        # Insert vote
        cursor.execute("INSERT INTO request_votes (request_id, user_id) VALUES (?, ?)", (request_id, user_id))
        
        # Get current vote count
        votes = db.execute("SELECT COUNT(*) FROM request_votes WHERE request_id = ?", (request_id,)).fetchone()[0]
        
        # Update votes count in plant_requests
        cursor.execute("UPDATE plant_requests SET votes_count = ? WHERE request_id = ?", (votes, request_id))
        
        # Check graduation
        if votes >= 3:
            # Graduate!
            # Map category to standard seeded image svg
            image_map = {
                'Succulent': 'aloe_vera.svg',
                'Indoor Plant': 'snake_plant.svg',
                'Flowering Plant': 'rose.svg',
                'Edible Plant': 'green_chilli.svg',
                'Climber': 'money_plant.svg',
                'Herb': 'tulsi.svg'
            }
            img = image_map.get(req['category'], 'default_plant.svg')
            
            # Insert into plant_library
            cursor.execute("""
                INSERT INTO plant_library (plant_name, botanical_name, care_level, sunlight, watering, description, category, image)
                VALUES (?, ?, ?, ?, ?, ?, ?, ?)
            """, (req['plant_name'], req['botanical_name'], req['care_level'], req['sunlight'], req['watering'], req['description'], req['category'], img))
            
            # Update request status to Approved
            cursor.execute("UPDATE plant_requests SET status = 'Approved' WHERE request_id = ?", (request_id,))
            
            # Notify requester
            now_str = datetime.now().strftime('%Y-%m-%d %H:%M:%S')
            cursor.execute("""
                INSERT INTO notifications (user_id, plant_id, title, message, category, is_read, created_at)
                VALUES (?, NULL, 'Plant Catalog Graduation! 🎓', ?, 'success', 0, ?)
            """, (req['user_id'], f"Congratulations! Your suggested plant '{req['plant_name']}' has been approved by the community and added to the library catalog.", now_str))
            
            # Notify the current voter (if not the requester)
            if user_id != req['user_id']:
                cursor.execute("""
                    INSERT INTO notifications (user_id, plant_id, title, message, category, is_read, created_at)
                    VALUES (?, NULL, 'Vote Graduated a Plant! 🌱', ?, 'success', 0, ?)
                """, (user_id, f"Thank you! Your vote helped graduate '{req['plant_name']}' into the main library catalog.", now_str))
                
            db.commit()
            flash(f"Thank you! '{req['plant_name']}' has graduated and is now in the main plant catalog!", 'success')
        else:
            db.commit()
            flash(f"Upvoted '{req['plant_name']}' suggestion successfully!", 'success')
            
    except Exception as e:
        db.rollback()
        flash(f'Error recording vote: {str(e)}', 'error')
        
    return redirect(url_for('library', tab='requests'))

# --- WATERING SCHEDULE ---

@app.route('/watering')
@login_required
def watering():
    db = get_db()
    user_id = session['user_id']
    now = datetime.now()
    today_str = now.strftime('%Y-%m-%d')
    
    # Formatted Header Date: e.g. "Sunday, 3 August 2026"
    header_date_str = f"{now.strftime('%A')}, {now.day} {now.strftime('%B %Y')}"
    
    # Summary cards calculations
    due_today_count = db.execute("""
        SELECT COUNT(*) FROM my_plants 
        WHERE user_id = ? AND next_watering_date <= ?
    """, (user_id, today_str)).fetchone()[0]
    
    # Due this week (between tomorrow and 7 days from now)
    tomorrow = now + timedelta(days=1)
    tomorrow_str = tomorrow.strftime('%Y-%m-%d')
    seven_days_later = now + timedelta(days=7)
    seven_days_later_str = seven_days_later.strftime('%Y-%m-%d')
    
    due_this_week_count = db.execute("""
        SELECT COUNT(*) FROM my_plants 
        WHERE user_id = ? AND next_watering_date BETWEEN ? AND ?
    """, (user_id, tomorrow_str, seven_days_later_str)).fetchone()[0]
    
    # Next plant to water (the closest future date)
    next_to_water = db.execute("""
        SELECT plant_name, next_watering_date FROM my_plants
        WHERE user_id = ? AND next_watering_date > ?
        ORDER BY next_watering_date ASC LIMIT 1
    """, (user_id, today_str)).fetchone()
    
    # Format next date subtext (e.g. "Tomorrow, 4 Aug" or "Thu, 7 Aug")
    next_date_formatted = None
    if next_to_water and next_to_water['next_watering_date']:
        try:
            nxt_dt = datetime.strptime(next_to_water['next_watering_date'], '%Y-%m-%d').date()
            diff = (nxt_dt - now.date()).days
            if diff == 1:
                next_date_formatted = f"Tomorrow, {nxt_dt.day} {nxt_dt.strftime('%b')}"
            else:
                next_date_formatted = f"{nxt_dt.strftime('%a')}, {nxt_dt.day} {nxt_dt.strftime('%b')}"
        except Exception:
            next_date_formatted = next_to_water['next_watering_date']
            
    # Completed today
    completed_today_count = db.execute("""
        SELECT COUNT(DISTINCT s.plant_id) FROM watering_schedule s
        JOIN my_plants p ON s.plant_id = p.plant_id
        WHERE p.user_id = ? AND s.status = 'Completed' AND s.watering_date = ?
    """, (user_id, today_str)).fetchone()[0]
    
    # Fetch lists for tabs
    # Today Group: overdue or due today
    today_tasks = db.execute("""
        SELECT * FROM my_plants 
        WHERE user_id = ? AND next_watering_date <= ?
        ORDER BY next_watering_date ASC
    """, (user_id, today_str)).fetchall()
    
    # This Week Group: next_watering_date between tomorrow and 7 days later
    week_tasks = db.execute("""
        SELECT * FROM my_plants 
        WHERE user_id = ? AND next_watering_date BETWEEN ? AND ?
        ORDER BY next_watering_date ASC
    """, (user_id, tomorrow_str, seven_days_later_str)).fetchall()
    
    # Upcoming: next_watering_date > 7 days later
    upcoming_tasks = db.execute("""
        SELECT * FROM my_plants 
        WHERE user_id = ? AND next_watering_date > ?
        ORDER BY next_watering_date ASC
    """, (user_id, seven_days_later_str)).fetchall()
    
    stats = {
        'due_today': due_today_count,
        'due_week': due_this_week_count,
        'next_plant': next_to_water['plant_name'] if next_to_water else 'None',
        'next_date': next_date_formatted or 'None',
        'completed_today': completed_today_count
    }
    
    return render_template('wateringschedule.html', stats=stats, today_tasks=today_tasks,
                           week_tasks=week_tasks, upcoming_tasks=upcoming_tasks,
                           datetime_today=now, header_date_str=header_date_str)

@app.route('/watering/mark/<int:plant_id>', methods=['POST'])
@login_required
def mark_as_watered(plant_id):
    db = get_db()
    user_id = session['user_id']
    
    # Authenticate ownership
    plant = db.execute("SELECT * FROM my_plants WHERE plant_id = ? AND user_id = ?", (plant_id, user_id)).fetchone()
    if not plant:
        return jsonify({'success': False, 'message': 'Plant not found.'}), 404
        
    today_str = datetime.now().strftime('%Y-%m-%d')
    next_watering_date = (datetime.now() + timedelta(days=plant['watering_frequency'])).strftime('%Y-%m-%d')
    
    try:
        cursor = db.cursor()
        
        # 1. Update plant record
        cursor.execute("""
            UPDATE my_plants
            SET last_watered_date = ?, next_watering_date = ?, status = 'Healthy'
            WHERE plant_id = ?
        """, (today_str, next_watering_date, plant_id))
        
        # 2. Mark previous pending tasks as completed
        cursor.execute("""
            UPDATE watering_schedule
            SET status = 'Completed'
            WHERE plant_id = ? AND status = 'Pending'
        """, (plant_id,))
        
        # Insert a log of today's completed task
        cursor.execute("""
            INSERT INTO watering_schedule (plant_id, watering_date, status)
            VALUES (?, ?, 'Completed')
        """, (plant_id, today_str))
        
        # 3. Insert new pending schedule task for next date
        cursor.execute("""
            INSERT INTO watering_schedule (plant_id, watering_date, status)
            VALUES (?, ?, 'Pending')
        """, (plant_id, next_watering_date))
        
        # 4. Write automatic journal log
        cursor.execute("""
            INSERT INTO garden_journal (user_id, plant_id, title, note, image, category, created_at)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, plant_id, f"Watered {plant['plant_name']}", 
              f"Conducted routine watering. Plant is showing healthy progress.", 
              json.dumps([]), 'Care', datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
              
        # 5. Mark existing unread watering notifications for this plant as read
        cursor.execute("""
            UPDATE notifications 
            SET is_read = 1 
            WHERE user_id = ? AND is_read = 0 AND category = 'watering' AND message LIKE ?
        """, (user_id, f"%{plant['plant_name']}%"))
        
        # 6. Insert success notification for watering completion
        cursor.execute("""
            INSERT INTO notifications (user_id, plant_id, title, message, category, is_read, created_at)
            VALUES (?, ?, ?, ?, 'success', 0, ?)
        """, (user_id, plant_id, 'Watering Completed!', 
              f"You successfully watered {plant['plant_name']}. Next watering is scheduled for {format_date_str(next_watering_date)}.", 
              datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
              
        db.commit()
        return jsonify({
            'success': True, 
            'last_watered': format_date_str(today_str), 
            'next_watering': format_date_str(next_watering_date), 
            'relative_next': get_relative_date_string(next_watering_date)
        })
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

# --- GARDEN JOURNAL ---

@app.route('/journal', methods=['GET', 'POST'])
@login_required
def journal():
    db = get_db()
    user_id = session['user_id']
    
    # 1. Handle New Entry POST
    if request.method == 'POST':
        title = request.form.get('title')
        note = request.form.get('note')
        plant_id = request.form.get('plant_id')
        category = request.form.get('category', 'Observation')
        
        if not title or not note:
            flash('Title and note are required.', 'error')
            return redirect(url_for('journal'))
            
        plant_id = int(plant_id) if plant_id and plant_id != '' else None
        
        # Handle multiple photos
        uploaded_photos = []
        if 'photos' in request.files:
            files = request.files.getlist('photos')
            for file in files:
                if file and file.filename != '':
                    filename = secure_filename(file.filename)
                    unique_filename = f"journal_{user_id}_{int(datetime.now().timestamp())}_{filename}"
                    file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_filename))
                    uploaded_photos.append(unique_filename)
                    
        try:
            cursor = db.cursor()
            cursor.execute("""
                INSERT INTO garden_journal (user_id, plant_id, title, note, image, category, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (user_id, plant_id, title, note, json.dumps(uploaded_photos), category, datetime.now().strftime('%Y-%m-%d %H:%M:%S')))
            db.commit()
            flash('Added new journal entry!', 'success')
        except Exception as e:
            db.rollback()
            flash(f'Error adding entry: {str(e)}', 'error')
            
        return redirect(url_for('journal'))

    # GET Parameters
    search_query = request.args.get('search', '').strip()
    selected_plant = request.args.get('plant_id', 'All Plants')
    selected_category = request.args.get('category', 'All Categories')
    
    # Build filter queries
    query = "SELECT j.*, p.plant_name, p.species, p.image as plant_image FROM garden_journal j LEFT JOIN my_plants p ON j.plant_id = p.plant_id WHERE j.user_id = ?"
    params = [user_id]
    
    if search_query:
        query += " AND (j.title LIKE ? OR j.note LIKE ? OR p.plant_name LIKE ?)"
        params.extend([f"%{search_query}%", f"%{search_query}%", f"%{search_query}%"])
        
    if selected_plant != 'All Plants':
        query += " AND j.plant_id = ?"
        params.append(int(selected_plant))
        
    if selected_category != 'All Categories':
        query += " AND j.category = ?"
        params.append(selected_category)
        
    query += " ORDER BY j.created_at DESC"
    
    all_filtered_entries = db.execute(query, params).fetchall()
    
    # Pagination (5 entries per section/page)
    try:
        current_page = int(request.args.get('page', 1))
    except (ValueError, TypeError):
        current_page = 1
        
    per_page = 5
    all_entries_count = len(all_filtered_entries)
    total_pages = max(1, (all_entries_count + per_page - 1) // per_page)
    
    if current_page < 1:
        current_page = 1
    elif current_page > total_pages:
        current_page = total_pages
        
    start_index = (current_page - 1) * per_page
    end_index = start_index + per_page
    entries = all_filtered_entries[start_index:end_index]
    
    start_num = start_index + 1 if all_entries_count > 0 else 0
    end_num = min(end_index, all_entries_count)
    
    # Fetch user plants for filters and add dropdowns
    plants = db.execute("SELECT plant_id, plant_name FROM my_plants WHERE user_id = ? ORDER BY plant_name ASC", (user_id,)).fetchall()
    
    # Statistics cards
    total_entries = db.execute("SELECT COUNT(*) FROM garden_journal WHERE user_id = ?", (user_id,)).fetchone()[0]
    this_month_entries = db.execute("SELECT COUNT(*) FROM garden_journal WHERE user_id = ? AND created_at >= ?", 
                                    (user_id, datetime.now().replace(day=1).strftime('%Y-%m-%d'))).fetchone()[0]
    plants_tracked = db.execute("SELECT COUNT(DISTINCT plant_id) FROM garden_journal WHERE user_id = ? AND plant_id IS NOT NULL", (user_id,)).fetchone()[0]
    
    # Count photos
    all_journals = db.execute("SELECT image FROM garden_journal WHERE user_id = ?", (user_id,)).fetchall()
    photos_count = 0
    for j_row in all_journals:
        if j_row['image']:
            try:
                photos_count += len(json.loads(j_row['image']))
            except Exception:
                pass
                
    stats = {
        'total': total_entries,
        'this_month': this_month_entries,
        'plants_tracked': plants_tracked,
        'photos_added': photos_count
    }
    
    # Select the first entry to display on load (or specific entry by id)
    selected_entry = None
    selected_entry_id = request.args.get('selected_id')
    
    if selected_entry_id:
        selected_entry = db.execute("""
            SELECT j.*, p.plant_name, p.species, p.image as plant_image, p.status as plant_status, p.last_watered_date, p.next_watering_date, p.location
            FROM garden_journal j 
            LEFT JOIN my_plants p ON j.plant_id = p.plant_id 
            WHERE j.journal_id = ? AND j.user_id = ?
        """, (int(selected_entry_id), user_id)).fetchone()
        
    if not selected_entry and all_filtered_entries:
        # Load the latest entry's complete detail
        selected_entry = db.execute("""
            SELECT j.*, p.plant_name, p.species, p.image as plant_image, p.status as plant_status, p.last_watered_date, p.next_watering_date, p.location
            FROM garden_journal j 
            LEFT JOIN my_plants p ON j.plant_id = p.plant_id 
            WHERE j.journal_id = ? AND j.user_id = ?
        """, (all_filtered_entries[0]['journal_id'], user_id)).fetchone()

    selected_entry_photos = []
    if selected_entry and selected_entry['image']:
        try:
            selected_entry_photos = json.loads(selected_entry['image'])
        except Exception:
            selected_entry_photos = []

    return render_template('gardenjournal.html', entries=entries, plants=plants, stats=stats,
                           selected_entry=selected_entry, selected_photos=selected_entry_photos,
                           search_query=search_query, selected_plant=selected_plant, selected_category=selected_category,
                           datetime_now=datetime.now(), current_page=current_page, total_pages=total_pages,
                           all_entries_count=all_entries_count, start_num=start_num, end_num=end_num)

@app.route('/journal/delete/<int:journal_id>', methods=['POST'])
@login_required
def delete_journal(journal_id):
    db = get_db()
    user_id = session['user_id']
    
    entry = db.execute("SELECT * FROM garden_journal WHERE journal_id = ? AND user_id = ?", (journal_id, user_id)).fetchone()
    if not entry:
        flash('Journal entry not found.', 'error')
        return redirect(url_for('journal'))
        
    try:
        cursor = db.cursor()
        cursor.execute("DELETE FROM garden_journal WHERE journal_id = ? AND user_id = ?", (journal_id, user_id))
        db.commit()
        flash('Journal entry deleted.', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error deleting entry: {str(e)}', 'error')
        
    return redirect(url_for('journal'))

@app.route('/journal/edit/<int:journal_id>', methods=['POST'])
@login_required
def edit_journal(journal_id):
    db = get_db()
    user_id = session['user_id']
    
    entry = db.execute("SELECT * FROM garden_journal WHERE journal_id = ? AND user_id = ?", (journal_id, user_id)).fetchone()
    if not entry:
        flash('Journal entry not found.', 'error')
        return redirect(url_for('journal'))
        
    title = request.form.get('title')
    note = request.form.get('note')
    plant_id = request.form.get('plant_id')
    category = request.form.get('category', 'Observation')
    
    if not title or not note:
        flash('Title and note are required.', 'error')
        return redirect(url_for('journal', selected_id=journal_id))
        
    plant_id = int(plant_id) if plant_id and plant_id != '' else None
    
    # Existing photos list
    existing_photos = []
    if entry['image']:
        try:
            existing_photos = json.loads(entry['image'])
        except Exception:
            existing_photos = []
            
    # Handle optional new uploaded photos
    if 'photos' in request.files:
        files = request.files.getlist('photos')
        for file in files:
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                unique_filename = f"journal_{user_id}_{int(datetime.now().timestamp())}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_filename))
                existing_photos.append(unique_filename)
                
    try:
        cursor = db.cursor()
        cursor.execute("""
            UPDATE garden_journal
            SET plant_id = ?, title = ?, note = ?, image = ?, category = ?
            WHERE journal_id = ? AND user_id = ?
        """, (plant_id, title, note, json.dumps(existing_photos), category, journal_id, user_id))
        db.commit()
        flash('Updated journal entry successfully!', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error updating entry: {str(e)}', 'error')
        
    return redirect(url_for('journal', selected_id=journal_id))

# --- PROFILE MODULE ---

@app.route('/profile', methods=['GET', 'POST'])
@login_required
def profile():
    db = get_db()
    user_id = session['user_id']
    existing_user = db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    
    if request.method == 'POST':
        form_type = request.form.get('form_type', 'all')

        full_name = request.form.get('full_name', existing_user['full_name'])
        email = request.form.get('email', existing_user['email'])
        bio = request.form.get('bio', existing_user['bio'] or '')
        phone = request.form.get('phone', existing_user['phone'] or '')
        location = request.form.get('location', existing_user['location'] or '')
        timezone = request.form.get('timezone', existing_user['timezone'] or DEFAULT_PROFILE_TIMEZONE).strip()
        
        # Parse existing preferences
        existing_pref = {}
        if existing_user['preferences']:
            try:
                existing_pref = json.loads(existing_user['preferences'])
            except Exception:
                existing_pref = {}
                
        if form_type == 'preferences' or 'temp_unit' in request.form:
            existing_pref['temp_unit'] = request.form.get('temp_unit', existing_pref.get('temp_unit', 'C'))
            existing_pref['date_format'] = request.form.get('date_format', existing_pref.get('date_format', 'DD MMM YYYY'))
            existing_pref['start_of_week'] = request.form.get('start_of_week', existing_pref.get('start_of_week', 'Sunday'))
            existing_pref['default_view'] = request.form.get('default_view', existing_pref.get('default_view', 'Grid'))
            existing_pref['language'] = request.form.get('language', existing_pref.get('language', 'English'))

        profile_img = None
        if 'profile_image' in request.files:
            file = request.files['profile_image']
            if file and file.filename != '':
                filename = secure_filename(file.filename)
                unique_filename = f"avatar_{user_id}_{int(datetime.now().timestamp())}_{filename}"
                file.save(os.path.join(app.config['UPLOAD_FOLDER'], unique_filename))
                profile_img = unique_filename

        try:
            cursor = db.cursor()
            if profile_img:
                cursor.execute("""
                    UPDATE users
                    SET full_name = ?, email = ?, bio = ?, phone = ?, location = ?, timezone = ?, preferences = ?, profile_image = ?
                    WHERE user_id = ?
                """, (full_name, email, bio, phone, location, timezone, json.dumps(existing_pref), profile_img, user_id))
            else:
                cursor.execute("""
                    UPDATE users
                    SET full_name = ?, email = ?, bio = ?, phone = ?, location = ?, timezone = ?, preferences = ?
                    WHERE user_id = ?
                """, (full_name, email, bio, phone, location, timezone, json.dumps(existing_pref), user_id))
                
            db.commit()
            if full_name:
                session['user_name'] = full_name
            flash('Profile updated successfully!', 'success')
        except Exception as e:
            db.rollback()
            flash(f'Error updating profile: {str(e)}', 'error')
            
        return redirect(url_for('profile'))
        
    month_start, month_end = get_month_range()

    # Get achievements and task counts
    total_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ?", (user_id,)).fetchone()[0]
    total_journals = db.execute("SELECT COUNT(*) FROM garden_journal WHERE user_id = ?", (user_id,)).fetchone()[0]
    journals_this_month = db.execute("""
        SELECT COUNT(*)
        FROM garden_journal
        WHERE user_id = ? AND date(created_at) BETWEEN ? AND ?
    """, (user_id, month_start, month_end)).fetchone()[0]
    completed_tasks_total = get_watering_action_count(db, user_id)
    completed_tasks_month = get_watering_action_count(db, user_id, month_start, month_end)
    
    # Fake achievements logic for beautiful presentation
    achievements = []
    if total_plants >= 1:
        achievements.append({'title': 'Sprout Starter', 'desc': 'Added your first plant.'})
    if total_plants >= 10:
        achievements.append({'title': 'Botanist Companion', 'desc': 'Added 10 plants.'})
    if total_journals >= 5:
        achievements.append({'title': 'Green Diary', 'desc': 'Written 5 journal entries.'})
    if completed_tasks_total >= 10:
        achievements.append({'title': 'Hydration Hero', 'desc': 'Completed 10 watering tasks.'})
    if len(achievements) < 5:
        achievements.append({'title': 'First Step', 'desc': 'Signed up on Bloom Space.'})
        
    stats = {
        'plants': total_plants,
        'journals_total': total_journals,
        'journals_this_month': journals_this_month,
        'tasks_completed_month': completed_tasks_month,
        'achievements_count': len(achievements),
        'waterings_done_total': completed_tasks_total
    }
    
    current_timezone = existing_user['timezone'] or DEFAULT_PROFILE_TIMEZONE
    timezone_options = get_timezone_options(current_timezone)

    return render_template(
        'profile.html',
        stats=stats,
        achievements=achievements,
        timezone_options=timezone_options,
        default_profile_timezone=DEFAULT_PROFILE_TIMEZONE
    )

# --- OVERALL STATS DASHBOARD MODULE ---

@app.route('/stats')
@login_required
def stats_dashboard():
    db = get_db()
    user_id = session['user_id']
    
    total_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ?", (user_id,)).fetchone()[0]
    total_journals = db.execute("SELECT COUNT(*) FROM garden_journal WHERE user_id = ?", (user_id,)).fetchone()[0]
    completed_tasks = get_watering_action_count(db, user_id)
    
    # Health distribution
    healthy_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND (status = 'Healthy' OR status IS NULL)", (user_id,)).fetchone()[0]
    needs_water_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Needs Water'", (user_id,)).fetchone()[0]
    attention_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Needs Attention'", (user_id,)).fetchone()[0]
    
    # Journal categories breakdown
    care_entries = db.execute("SELECT COUNT(*) FROM garden_journal WHERE user_id = ? AND category = 'Care'", (user_id,)).fetchone()[0]
    feeding_entries = db.execute("SELECT COUNT(*) FROM garden_journal WHERE user_id = ? AND category = 'Feeding'", (user_id,)).fetchone()[0]
    obs_entries = db.execute("SELECT COUNT(*) FROM garden_journal WHERE user_id = ? AND category = 'Observation'", (user_id,)).fetchone()[0]
    milestone_entries = db.execute("SELECT COUNT(*) FROM garden_journal WHERE user_id = ? AND category = 'Milestone'", (user_id,)).fetchone()[0]
    repotting_entries = db.execute("SELECT COUNT(*) FROM garden_journal WHERE user_id = ? AND category = 'Repotting'", (user_id,)).fetchone()[0]

    # Recent activity log and activity metrics
    recent_activities = get_recent_care_activities(db, user_id)
    watering_trend = get_watering_trend(db, user_id)
    care_streak_days = get_care_streak_days(db, user_id)

    stats = {
        'plants': total_plants,
        'journals': total_journals,
        'tasks_completed': completed_tasks,
        'waterings_done': completed_tasks,
        'healthy_plants': healthy_plants,
        'needs_water_plants': needs_water_plants,
        'attention_plants': attention_plants,
        'health_rate': round((healthy_plants / max(1, total_plants)) * 100),
        'care_entries': care_entries,
        'feeding_entries': feeding_entries,
        'obs_entries': obs_entries,
        'milestone_entries': milestone_entries,
        'repotting_entries': repotting_entries,
        'care_pct': round((care_entries / max(1, total_journals)) * 100),
        'feeding_pct': round((feeding_entries / max(1, total_journals)) * 100),
        'obs_pct': round((obs_entries / max(1, total_journals)) * 100),
        'milestone_pct': round((milestone_entries / max(1, total_journals)) * 100),
        'healthy_pct': round((healthy_plants / max(1, total_plants)) * 100),
        'needs_water_pct': round((needs_water_plants / max(1, total_plants)) * 100),
        'attention_pct': round((attention_plants / max(1, total_plants)) * 100)
    }
    
    return render_template(
        'stats.html',
        stats=stats,
        recent_activities=recent_activities,
        watering_trend=watering_trend,
        care_streak_days=care_streak_days,
        datetime_now=datetime.now()
    )

# --- SETTINGS MODULE ---

@app.route('/settings')
@login_required
def settings():
    db = get_db()
    user_id = session['user_id']
    user = db.execute("SELECT * FROM users WHERE user_id = ?", (user_id,)).fetchone()
    
    total_plants = db.execute("SELECT COUNT(*) FROM my_plants WHERE user_id = ?", (user_id,)).fetchone()[0]
    total_journals = db.execute("SELECT COUNT(*) FROM garden_journal WHERE user_id = ?", (user_id,)).fetchone()[0]
    
    backup_stats = {
        'total_plants': total_plants,
        'total_journals': total_journals,
        'db_size': '2.4 MB'
    }
    
    return render_template('settings.html', backup_stats=backup_stats)

@app.route('/settings/toggle-theme', methods=['POST'])
@login_required
def toggle_theme():
    db = get_db()
    user_id = session['user_id']
    
    user = db.execute("SELECT preferences FROM users WHERE user_id = ?", (user_id,)).fetchone()
    try:
        preferences = json.loads(user['preferences']) if user['preferences'] else {}
    except Exception:
        preferences = {}
        
    current_dark = preferences.get('dark_mode', False)
    preferences['dark_mode'] = not current_dark
    
    try:
        cursor = db.cursor()
        cursor.execute("UPDATE users SET preferences = ? WHERE user_id = ?", (json.dumps(preferences), user_id))
        db.commit()
        return jsonify({'success': True, 'dark_mode': preferences['dark_mode']})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/settings/update-preferences', methods=['POST'])
@login_required
def update_settings_preferences():
    db = get_db()
    user_id = session['user_id']
    
    user = db.execute("SELECT preferences FROM users WHERE user_id = ?", (user_id,)).fetchone()
    try:
        preferences = json.loads(user['preferences']) if user['preferences'] else {}
    except Exception:
        preferences = {}
        
    if 'water_alerts' in request.form:
        preferences['water_alerts'] = request.form.get('water_alerts') == 'true'
    if 'journal_digest' in request.form:
        preferences['journal_digest'] = request.form.get('journal_digest') == 'true'
    if 'email_alerts' in request.form:
        preferences['email_alerts'] = request.form.get('email_alerts') == 'true'
        
    if 'temp_unit' in request.form:
        preferences['temp_unit'] = request.form.get('temp_unit')
    if 'date_format' in request.form:
        preferences['date_format'] = request.form.get('date_format')
    if 'start_of_week' in request.form:
        preferences['start_of_week'] = request.form.get('start_of_week')
    if 'default_view' in request.form:
        preferences['default_view'] = request.form.get('default_view')
    if 'language' in request.form:
        preferences['language'] = request.form.get('language')
    if 'reminder_time' in request.form:
        preferences['reminder_time'] = request.form.get('reminder_time')
        
    try:
        cursor = db.cursor()
        cursor.execute("UPDATE users SET preferences = ? WHERE user_id = ?", (json.dumps(preferences), user_id))
        db.commit()
        flash('Settings updated successfully!', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error updating settings: {str(e)}', 'error')
        
    return redirect(url_for('settings'))

@app.route('/settings/export-data')
@login_required
def export_user_data():
    db = get_db()
    user_id = session['user_id']
    
    plants = [dict(row) for row in db.execute("SELECT * FROM my_plants WHERE user_id = ?", (user_id,)).fetchall()]
    journals = [dict(row) for row in db.execute("SELECT * FROM garden_journal WHERE user_id = ?", (user_id,)).fetchall()]
    
    backup_data = {
        'export_date': datetime.now().strftime('%Y-%m-%d %H:%M:%S'),
        'user_name': session.get('user_name', 'User'),
        'plants': plants,
        'journals': journals
    }
    
    response = app.response_class(
        response=json.dumps(backup_data, indent=2),
        status=200,
        mimetype='application/json'
    )
    response.headers["Content-Disposition"] = f"attachment; filename=bloom_space_backup_{datetime.now().strftime('%Y%m%d')}.json"
    return response

@app.route('/settings/change-password', methods=['POST'])
@login_required
def change_password():
    db = get_db()
    user_id = session['user_id']
    
    current_pw = request.form.get('current_password')
    new_pw = request.form.get('new_password')
    confirm_pw = request.form.get('confirm_password')
    
    if not current_pw or not new_pw or not confirm_pw:
        flash('All password fields are required.', 'error')
        return redirect(url_for('settings'))
        
    if new_pw != confirm_pw:
        flash('New passwords do not match.', 'error')
        return redirect(url_for('settings'))
        
    user = db.execute("SELECT password FROM users WHERE user_id = ?", (user_id,)).fetchone()
    if not check_password_hash(user['password'], current_pw):
        flash('Current password is incorrect.', 'error')
        return redirect(url_for('settings'))
        
    try:
        hashed = generate_password_hash(new_pw)
        cursor = db.cursor()
        cursor.execute("UPDATE users SET password = ? WHERE user_id = ?", (hashed, user_id))
        db.commit()
        flash('Password changed successfully!', 'success')
    except Exception as e:
        db.rollback()
        flash(f'Error updating password: {str(e)}', 'error')
        
    return redirect(url_for('settings'))

# --- NOTIFICATION API ENDPOINTS ---

@app.route('/api/notifications', methods=['GET'])
@login_required
def get_notifications():
    db = get_db()
    user_id = session['user_id']
    
    # Check and dynamically generate notifications for overdue or scheduled tasks
    check_and_generate_dynamic_notifications(db, user_id)
    
    try:
        # Fetch current (unread) notifications
        unread_rows = db.execute("""
            SELECT * FROM notifications 
            WHERE user_id = ? AND is_read = 0 
            ORDER BY created_at DESC
        """, (user_id,)).fetchall()
        
        # Fetch recent (read) notifications
        read_rows = db.execute("""
            SELECT * FROM notifications 
            WHERE user_id = ? AND is_read = 1 
            ORDER BY created_at DESC 
            LIMIT 10
        """, (user_id,)).fetchall()
        
        unread_list = [dict(row) for row in unread_rows]
        read_list = [dict(row) for row in read_rows]
        
        return jsonify({
            'success': True,
            'current': unread_list,
            'recent': read_list
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/notifications/<int:notification_id>/read', methods=['POST'])
@login_required
def mark_notification_read(notification_id):
    db = get_db()
    user_id = session['user_id']
    try:
        db.execute("""
            UPDATE notifications 
            SET is_read = 1 
            WHERE notification_id = ? AND user_id = ?
        """, (notification_id, user_id))
        db.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/notifications/read-all', methods=['POST'])
@login_required
def mark_all_notifications_read():
    db = get_db()
    user_id = session['user_id']
    try:
        db.execute("""
            UPDATE notifications 
            SET is_read = 1 
            WHERE user_id = ? AND is_read = 0
        """, (user_id,))
        db.commit()
        return jsonify({'success': True})
    except Exception as e:
        db.rollback()
        return jsonify({'success': False, 'message': str(e)}), 500

@app.route('/api/plant-health-stats', methods=['GET'])
@login_required
def get_plant_health_stats():
    filter_val = request.args.get('filter', 'all')
    db = get_db()
    user_id = session['user_id']
    
    query_suffix = ""
    params = [user_id]
    
    if filter_val == 'month':
        start_of_month = datetime.now().replace(day=1).strftime('%Y-%m-%d')
        query_suffix = " AND date_added >= ?"
        params.append(start_of_month)
    elif filter_val == 'week':
        start_of_week = (datetime.now() - timedelta(days=7)).strftime('%Y-%m-%d')
        query_suffix = " AND date_added >= ?"
        params.append(start_of_week)
        
    try:
        total = db.execute(f"SELECT COUNT(*) FROM my_plants WHERE user_id = ?{query_suffix}", params).fetchone()[0]
        healthy = db.execute(f"SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Healthy'{query_suffix}", params).fetchone()[0]
        needs_water = db.execute(f"SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Needs Water'{query_suffix}", params).fetchone()[0]
        needs_attention = db.execute(f"SELECT COUNT(*) FROM my_plants WHERE user_id = ? AND status = 'Needs Attention'{query_suffix}", params).fetchone()[0]
        
        return jsonify({
            'success': True,
            'total': total,
            'healthy': healthy,
            'needs_water': needs_water,
            'needs_attention': needs_attention
        })
    except Exception as e:
        return jsonify({'success': False, 'message': str(e)}), 500

# --- PASSWORD RESET FLOW ---

@app.route('/forgot-password', methods=['GET', 'POST'])
def forgot_password():
    if request.method == 'POST':
        email = request.form.get('email')
        captcha_answer = request.form.get('captcha')
        
        # 1. Validate Captcha
        stored_result = session.get('captcha_result')
        try:
            if not captcha_answer or int(captcha_answer) != stored_result:
                flash('Incorrect captcha answer. Please try again.', 'error')
                return redirect(url_for('forgot_password'))
        except (ValueError, TypeError):
            flash('Invalid captcha answer format.', 'error')
            return redirect(url_for('forgot_password'))
            
        # 2. Validate Email exists in database
        db = get_db()
        user = db.execute("SELECT * FROM users WHERE email = ?", (email,)).fetchone()
        if not user:
            flash('Email address not found.', 'error')
            return redirect(url_for('forgot_password'))
            
        # 3. Generate secure reset token & set expiry (15 minutes)
        import secrets
        token = secrets.token_urlsafe(32)
        expires_at = (datetime.now() + timedelta(minutes=15)).strftime('%Y-%m-%d %H:%M:%S')
        
        # Store in password_resets database (replace if already exists for this email)
        try:
            cursor = db.cursor()
            cursor.execute("""
                INSERT OR REPLACE INTO password_resets (email, token, expires_at)
                VALUES (?, ?, ?)
            """, (email, token, expires_at))
            db.commit()
        except Exception as e:
            db.rollback()
            flash(f'Database error: {str(e)}', 'error')
            return redirect(url_for('forgot_password'))
            
        # 4. Construct reset link
        reset_link = f"{request.url_root.rstrip('/')}/reset-password/{token}"
        
        # Print verification link directly to logs (standard debug and local testing method)
        print("\n" + "="*80)
        print(f"  PASSWORD RESET LINK FOR {email}:")
        print(f"  {reset_link}  ")
        print("="*80 + "\n")
        
        # 5. Attempt SMTP dispatch if configured
        smtp_host = os.environ.get('SMTP_HOST')
        smtp_port = os.environ.get('SMTP_PORT')
        smtp_user = os.environ.get('SMTP_USER')
        smtp_password = os.environ.get('SMTP_PASSWORD')
        
        mail_sent = False
        if smtp_host and smtp_user and smtp_password:
            try:
                import smtplib
                from email.mime.text import MIMEText
                from email.mime.multipart import MIMEMultipart
                
                msg = MIMEMultipart()
                msg['From'] = smtp_user
                msg['To'] = email
                msg['Subject'] = 'Bloom Space - Password Reset'
                
                body = f"""Hello,

We received a request to reset your password.

Click below:

{reset_link}

This link expires in 15 minutes.

If you didn't request this, simply ignore this email.

Thanks,
Bloom Space Team
"""
                msg.attach(MIMEText(body, 'plain'))
                
                port = int(smtp_port) if smtp_port else 587
                server = smtplib.SMTP(smtp_host, port)
                server.starttls()
                server.login(smtp_user, smtp_password)
                server.sendmail(smtp_user, email, msg.as_string())
                server.quit()
                mail_sent = True
            except Exception as e:
                print(f"Error sending email through SMTP: {str(e)}")
        
        if mail_sent:
            flash('A password reset link has been sent to your email address.', 'success')
        else:
            flash('A password reset link has been generated! (Check server console logs for link)', 'success')
            
        return redirect(url_for('login'))
        
    # GET: Generate Captcha
    import random
    num1 = random.randint(1, 15)
    num2 = random.randint(1, 10)
    session['captcha_result'] = num1 + num2
    session['captcha_text'] = f"{num1} + {num2}"
    
    return render_template('forgot_password.html')

@app.route('/reset-password/<token>', methods=['GET', 'POST'])
def reset_password(token):
    db = get_db()
    
    # 1. Look up token in database
    row = db.execute("SELECT * FROM password_resets WHERE token = ?", (token,)).fetchone()
    if not row:
        flash('Invalid or expired reset link.', 'error')
        return redirect(url_for('login'))
        
    # 2. Check token expiration
    expires_str = row['expires_at']
    try:
        expires = datetime.strptime(expires_str, '%Y-%m-%d %H:%M:%S')
        if datetime.now() > expires:
            # Clean up expired token
            db.execute("DELETE FROM password_resets WHERE token = ?", (token,))
            db.commit()
            flash('Reset link has expired. Please request a new one.', 'error')
            return redirect(url_for('forgot_password'))
    except ValueError:
        flash('Invalid expiration format on token.', 'error')
        return redirect(url_for('forgot_password'))
        
    email = row['email']
    
    if request.method == 'POST':
        password = request.form.get('password')
        confirm_password = request.form.get('confirm_password')
        
        if not password or not confirm_password:
            flash('Password fields cannot be empty.', 'error')
            return render_template('reset_password.html', token=token)
            
        if password != confirm_password:
            flash('Passwords do not match. Please try again.', 'error')
            return render_template('reset_password.html', token=token)
            
        # 3. Update user password in users table
        hashed_password = generate_password_hash(password)
        try:
            cursor = db.cursor()
            cursor.execute("UPDATE users SET password = ? WHERE email = ?", (hashed_password, email))
            # Delete token so it cannot be reused
            cursor.execute("DELETE FROM password_resets WHERE token = ?", (token,))
            db.commit()
            flash('Your password has been reset successfully! Please login with your new password.', 'success')
            return redirect(url_for('login'))
        except Exception as e:
            db.rollback()
            flash(f'Error updating database: {str(e)}', 'error')
            return render_template('reset_password.html', token=token)
            
    return render_template('reset_password.html', token=token)

if __name__ == '__main__':
    app.run(debug=True, port=5000)
