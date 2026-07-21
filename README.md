# 🌱 Bloom Space — Smart Plant Care & Garden Management System

Welcome to **Bloom Space**! Bloom Space is an all-in-one, feature-rich web application designed to help plant lovers, home gardeners, and plant parents keep track of their plants, manage watering schedules, record garden journal notes, discover new plant species, and track plant health analytics.

Whether you have a single indoor succulent or a bustling balcony garden, Bloom Space gives you all the tools to ensure your green companions thrive!

---

## 📋 Table of Contents
1. [Key Features](#-key-features)
2. [Tech Stack](#-tech-stack)
3. [Project Directory Structure](#-project-directory-structure)
4. [Database Architecture](#-database-architecture)
5. [Beginner's Step-by-Step Setup Guide](#-beginners-step-by-step-setup-guide)
   - [Prerequisites](#1-prerequisites)
   - [Step 1: Clone or Open the Project](#step-1-clone-or-open-the-project)
   - [Step 2: Create & Activate Virtual Environment](#step-2-create--activate-a-virtual-environment)
   - [Step 3: Install Required Dependencies](#step-3-install-required-dependencies)
   - [Step 4: Configure Environment Variables (.env)](#step-4-configure-environment-variables-env)
   - [Step 5: Initialize & Seed the Database](#step-5-initialize--seed-the-database)
   - [Step 6: Run the Application](#step-6-run-the-application)
6. [How It Works — System Architecture & Backend Logic](#-how-it-works--system-architecture--backend-logic)
   - [Authentication & Google OAuth 2.0](#1-authentication--google-oauth-20)
   - [Dynamic Data Auto-Seeding](#2-dynamic-data-auto-seeding)
   - [Smart Notification System](#3-smart-notification-system)
   - [Watering Lifecycle & Schedule Recalculation](#4-watering-lifecycle--schedule-recalculation)
   - [Community Plant Request & Graduation Voting System](#5-community-plant-request--graduation-voting-system)
   - [Live Weather Fetching (wttr.in)](#6-live-weather-fetching-wttrin)
7. [Detailed Page-by-Page Functionality](#-detailed-page-by-page-functionality)
   - [1. Authentication (Login / Sign Up / Forgot Password)](#1-authentication-login--sign-up--forgot-password)
   - [2. Dashboard Page](#2-dashboard-page)
   - [3. My Plants Page](#3-my-plants-page)
   - [4. Plant Library & Requests Page](#4-plant-library--requests-page)
   - [5. Watering Schedule Page](#5-watering-schedule-page)
   - [6. Garden Journal Page](#6-garden-journal-page)
   - [7. Analytics & Stats Page](#7-analytics--stats-page)
   - [8. User Profile Page](#8-user-profile-page)
   - [9. Settings Page](#9-settings-page)
8. [Troubleshooting & FAQ](#-troubleshooting--faq)
9. [License & Credits](#-license--credits)

---

## ✨ Key Features

- 🪴 **Plant Inventory Management (`My Plants`)**: Add, edit, track, and remove plants from your collection with custom photo uploads, location tags (Indoor/Outdoor), sunlight requirements, and custom watering frequencies.
- 🗓️ **Smart Watering Schedule (`Watering Schedule`)**: Automated calculation of watering due dates, organized into **Today/Overdue**, **This Week**, and **Upcoming**. Features 1-click quick watering completion via AJAX.
- 📖 **Garden Journal with Multi-Photo Uploads (`Garden Journal`)**: Keep detailed observation notes, growth milestones, feeding logs, and care entries. Supports uploading multiple high-res photos per entry.
- 📚 **Plant Library & Community Requests (`Plant Library`)**: Search a pre-built catalog of indoor/outdoor plants. Can't find a plant? Suggest it in the **Plant Requests** tab! Community members can upvote suggestions; once a plant receives **3 upvotes**, it automatically graduates into the global catalog!
- 🌤️ **Live Weather Card**: Fetches real-time weather, temperature, humidity, wind, sunrise, and sunset based on user location or browser geolocation using `wttr.in`.
- 📊 **Garden Analytics & Stats (`Stats`)**: Detailed visualization of overall garden health percentage, plant status distribution, monthly progress, water usage estimation, and journal entry category percentages.
- 🔔 **Interactive Notification Center**: Real-time notifications for overdue watering, scheduled care, newly added plants, and graduated community plant suggestions.
- 🛡️ **Authentication & Google OAuth 2.0**: Secure email/password login, auto-registration, password reset flow (with Math Captcha & secure token generation), and optional Google 1-tap sign-in.
- 💾 **Data Backup & Export**: Export your entire plant collection and journal logs into structured JSON format anytime from Settings.
- 🌙 **Dark Mode & Personalization**: Switch seamlessly between Light Mode and Dark Mode with saved user preferences.

---

## 🛠️ Tech Stack

| Component | Technology / Library | Description |
| :--- | :--- | :--- |
| **Backend Language** | Python 3.8+ | Primary backend processing engine |
| **Web Framework** | Flask 3.1.0 | Lightweight, flexible Python web framework |
| **Database** | SQLite3 | Local, file-based relational database with foreign key support enabled |
| **Authentication** | Werkzeug Security & Authlib | Hashed password security (`pbkdf2:sha256`) and OAuth 2.0 Google integration |
| **Security** | Flask-WTF | CSRF Protection for all web forms |
| **Environment Config** | python-dotenv | Secure loading of secret keys and API credentials from `.env` |
| **External APIs** | `requests` & `wttr.in` | Fetches JSON weather forecast data based on user city/coords |
| **Frontend Templates**| HTML5 + Jinja2 | Dynamic server-side page rendering |
| **Frontend Styling** | Vanilla CSS3 | Modular CSS design system with CSS Variables, Flexbox, Grid, animations, and Dark Mode theme |
| **Frontend Logic** | Vanilla JavaScript (ES6) | Asynchronous AJAX Fetch requests, modal handlers, image previews, and UI updates |

---

## 📁 Project Directory Structure

```text
Bloom_Space/
├── app.py                      # Main Flask application (routes, business logic, DB connection)
├── config.py                   # App configuration (Secret keys, DB paths, OAuth configs)
├── requirements.txt            # Required Python dependencies
├── .env.example                # Sample environment variables file
├── database/
│   ├── bloomspace.db           # SQLite database file (generated automatically)
│   ├── schema.sql              # SQL DDL script for database tables & relationships
│   └── init_db.py              # Script to set up tables and seed initial default data
├── static/
│   ├── css/                    # Modular stylesheet per page (style.css, dashboard.css, etc.)
│   ├── js/                     # Client-side JS code (script.js for notifications, AJAX, UI)
│   ├── images/                 # Default SVG icons, logos, and illustration assets
│   └── uploads/                # Directory for user-uploaded plant and profile photos
└── templates/                  # Jinja2 HTML Templates
    ├── base.html               # Master layout template (Sidebar, Navbar, Modals)
    ├── login.html              # Login & Register forms
    ├── forgot_password.html    # Password reset request form with captcha
    ├── reset_password.html     # New password input form
    ├── logout.html             # Logout confirmation modal/page
    ├── dashboard.html          # Main overview dashboard
    ├── myplants.html           # Plant inventory list and modal
    ├── plantlibrary.html       # Plant catalog and community suggestions tab
    ├── wateringschedule.html   # Smart watering task list
    ├── gardenjournal.html      # Journal entries, filtering, and detail inspector
    ├── stats.html              # Analytics and garden metrics
    ├── profile.html            # User profile, preferences, and achievements
    └── settings.html           # Settings, password change, backup export, theme toggle
```

---

## 🗄️ Database Architecture

Bloom Space uses an SQLite relational database (`bloomspace.db`). Foreign keys are enforced (`PRAGMA foreign_keys = ON`) with cascade deletes for clean data maintenance.

```mermaid
erDiagram
    USERS ||--o{ MY_PLANTS : owns
    USERS ||--o{ GARDEN_JOURNAL : writes
    USERS ||--o{ NOTIFICATIONS : receives
    USERS ||--o{ PLANT_REQUESTS : submits
    USERS ||--o{ REQUEST_VOTES : votes
    MY_PLANTS ||--o{ WATERING_SCHEDULE : schedules
    MY_PLANTS ||--o{ GARDEN_JOURNAL : logs
    PLANT_REQUESTS ||--o{ REQUEST_VOTES : receives
```

### Table Breakdown:
1. **`users`**: Stores user authentication data, profile details (name, bio, phone, location, timezone, avatar), and JSON-encoded user preferences.
2. **`my_plants`**: Tracks user's personal plants (species, location, watering frequency, sunlight needs, last/next watering dates, status).
3. **`plant_library`**: Global catalog of standard plant species with detailed descriptions and care requirements.
4. **`watering_schedule`**: Logs watering events and pending scheduled tasks tied to each plant.
5. **`garden_journal`**: Stores rich journal entries with notes, categories (Care, Feeding, Observation, Milestone), and JSON photo paths.
6. **`notifications`**: User alert queue for watering alerts, plant health warnings, system messages, and catalog updates.
7. **`password_resets`**: Temporary, 15-minute token storage for secure password resets.
8. **`plant_requests`**: Community-submitted plant suggestions pending upvotes.
9. **`request_votes`**: Tracks upvotes per plant request to prevent duplicate votes from the same user.

---

## 🚀 Beginner's Step-by-Step Setup Guide

Follow these simple steps to set up and run Bloom Space on your computer!

### 1. Prerequisites
Before starting, ensure you have the following installed on your system:
- **Python 3.8 or higher** (Check by running `python --version` in terminal)
- **Git** (Check by running `git --version`)
- A code editor like **VS Code** (Optional, but recommended)

---

### Step 1: Clone or Open the Project
Open your Command Prompt (Windows) or Terminal (Mac/Linux) and navigate to your desired folder:

```bash
git clone https://github.com/ROGGER1120/Bloom_Space.git
cd Bloom_Space
```

---

### Step 2: Create & Activate a Virtual Environment
A virtual environment isolates project dependencies so they don't clash with other Python projects on your system.

**On Windows:**
```cmd
python -m venv venv
venv\Scripts\activate
```

**On macOS / Linux:**
```bash
python3 -m venv venv
source venv/bin/activate
```
*(You will see `(venv)` appear at the start of your command prompt line).*

---

### Step 3: Install Required Dependencies
Install Flask and all necessary libraries using `pip`:

```bash
pip install -r requirements.txt
```

---

### Step 4: Configure Environment Variables (`.env`)
1. In the project root folder, copy `.env.example` to create a new `.env` file:
   - **Windows (CMD):** `copy .env.example .env`
   - **Mac/Linux:** `cp .env.example .env`
2. Open `.env` in any text editor. You can customize your secret key:
   ```env
   SECRET_KEY=bloomspace-secret-key-super-secure-123
   GOOGLE_CLIENT_ID=your-google-client-id.apps.googleusercontent.com
   GOOGLE_CLIENT_SECRET=your-google-client-secret
   ```
   *(Note: Google OAuth credentials are optional. If not configured, traditional Email/Password login works seamlessly out of the box).*

---

### Step 5: Initialize & Seed the Database
Run the database initialization script to create tables and automatically seed default sample data (a demo user **Janini**, standard plant catalog, initial garden journal entries, watering tasks, and notifications):

```bash
python database/init_db.py
```
*Expected Output:* `Database initialized and seeded successfully!`

---

### Step 6: Run the Application
Start the Flask development server:

```bash
python app.py
```

You will see output similar to this:
```text
 * Serving Flask app 'app'
 * Debug mode: on
 * Running on http://127.0.0.1:5000
```

🎉 **Open your web browser and navigate to:** `http://127.0.0.1:5000`

---

### 🔑 Demo Account Credentials
If you want to log in immediately using the pre-seeded account:
- **Email:** `janini@example.com`
- **Password:** `password123`

*(Or simply click **Sign Up** to create your own brand-new account!)*

---

## ⚙️ How It Works — System Architecture & Backend Logic

### 1. Authentication & Google OAuth 2.0
- User passwords are securely hashed using `werkzeug.security.generate_password_hash` with `pbkdf2:sha256`.
- Session security is managed via Flask sessions with a secure `SECRET_KEY`.
- Google OAuth is integrated via `authlib.integrations.flask_client`. When a user clicks "Sign in with Google", Flask redirects to Google's OpenID Connect consent screen. Upon successful callback, if the Google email exists in the database, the user is logged in; otherwise, a new account is automatically created.
- The password reset system generates cryptographically secure, 15-minute expiring tokens saved in `password_resets`. For local development, the reset link is printed directly to the terminal console if SMTP is not configured.

### 2. Dynamic Data Auto-Seeding
- When a new user logs in for the first time, `ensure_user_data_seeded(db, user_id)` detects an empty collection and automatically populates starter plants (e.g., Aloe Vera, Snake Plant, Rose, Peace Lily), initial watering schedules, welcome journal entries, and starter notifications so the user is greeted with a vibrant UI right away.

### 3. Smart Notification System
- Every request to `/api/notifications` triggers `check_and_generate_dynamic_notifications(db, user_id)`.
- It evaluates the user's plants:
  - If `next_watering_date < today` or status is `Needs Water`, an unread **Watering Overdue!** notification is dynamically pushed.
  - If `next_watering_date == today`, a **Watering Scheduled** notification is pushed.
  - If status is `Needs Attention`, a **Plant Needs Attention** alert is triggered.
- When a user waters a plant, related active notifications are automatically marked as read, keeping the notification bell clean and relevant.

### 4. Watering Lifecycle & Schedule Recalculation
When a user clicks "Mark Watered" (either on Dashboard, My Plants, or Watering Schedule):
1. An AJAX `POST` request hits `/watering/mark/<plant_id>`.
2. `last_watered_date` is updated to today's date (`YYYY-MM-DD`).
3. `next_watering_date` is recalculated by adding `watering_frequency` (in days) to today's date:
   $$\text{next\_watering\_date} = \text{today} + \text{watering\_frequency}$$
4. The plant's status is reset to `Healthy`.
5. The pending schedule entry in `watering_schedule` is updated to `Completed`, and a new `Pending` schedule task is created for the next watering date.
6. A **Care** journal entry ("Watered [Plant Name]") is automatically logged in the Garden Journal.
7. The server responds with JSON containing updated date strings, updating the UI dynamically without requiring a full page refresh!

### 5. Community Plant Request & Graduation Voting System
- Users can submit plant suggestions that aren't yet in the catalog via the **Plant Requests** tab.
- Submitting a request initializes `votes_count = 1` and records the creator's vote in `request_votes`.
- Other community members can click **Upvote**.
- When `votes_count` reaches **3 votes**, the system triggers **Graduation**:
  1. The plant details are automatically copied into the primary `plant_library` table.
  2. The request status changes to `Approved`.
  3. Notifications are dispatched to both the original requester and the graduating voter!

### 6. Live Weather Fetching (`wttr.in`)
- The endpoint `/api/weather` checks the user's saved location in their profile (or lat/lon coordinates from browser geolocation).
- It queries the JSON weather endpoint `https://wttr.in/<location>?format=j1`.
- It dynamically maps weather descriptions to friendly emojis (e.g., ☀️ Clear, 🌧️ Rain, ☁️ Cloud) and returns temperature, humidity, wind speed, sunrise, and sunset.

---

## 🖥️ Detailed Page-by-Page Functionality

### 1. Authentication (Login / Sign Up / Forgot Password)
- **Files**: `templates/login.html`, `templates/forgot_password.html`, `templates/reset_password.html`
- **Functionality**:
  - Toggle seamlessly between **Sign In** and **Sign Up** forms.
  - **Google OAuth Button**: 1-click authorization via Google.
  - **Forgot Password**: Includes an automated math captcha (`N1 + N2`) to prevent spam bot submissions. Generates a secure reset link with token verification.

---

### 2. Dashboard Page
- **Route**: `/` or `/dashboard`
- **File**: `templates/dashboard.html`
- **Functionality**:
  - **Garden Overview Cards**: Total plants, healthy count, plants needing water, plants needing attention.
  - **Monthly Progress Widget**: Dynamic month filter (e.g. July 2026, August 2026) showing watering tasks completed, estimated liters of water used, and new plants added.
  - **Today's Tasks & Upcoming Tasks**: Interactive list of plants due for care today with quick "Mark Watered" action buttons.
  - **Plants at a Glance**: Visual card grid of user's plants.
  - **Live Weather Widget**: Displays local ambient weather, temperature, humidity, wind, and sunrise/sunset times.
  - **Quick Recent Activity Stream**: Shows recent garden journal actions and milestones.

---

### 3. My Plants Page
- **Route**: `/myplants`
- **File**: `templates/myplants.html`
- **Functionality**:
  - **Complete Inventory**: Grid list of all personal plants with status badges (**Healthy**, **Needs Water**, **Needs Attention**).
  - **Search & Status Filter**: Search by plant name or species; filter by health status.
  - **Add Plant Modal**: Form to add new plants with name, species dropdown helper, location (Indoor/Outdoor), sunlight preference, watering interval (in days), and custom photo upload.
  - **Edit Plant Modal**: Modify existing plant details, adjust watering frequency, or upload a new photo.
  - **Delete Plant**: Option to remove a plant with confirmation dialog.

---

### 4. Plant Library & Requests Page
- **Route**: `/library`
- **File**: `templates/plantlibrary.html`
- **Functionality**:
  - **Plant Catalog Tab**: Searchable species encyclopedia with care level badges (Easy, Moderate, Hard), sunlight requirements, watering guides, and category filtering (Succulents, Indoor, Flowering, Edible, Climbers, Herbs).
  - **Plant Requests Tab**: View community-suggested plants pending catalog approval.
  - **Upvote Button**: Community upvoting counter. Reaching 3 upvotes graduates the suggestion into the main catalog.
  - **Suggest a Plant Modal**: Submit new plant details (Name, Botanical name, Category, Care level, Description).

---

### 5. Watering Schedule Page
- **Route**: `/watering`
- **File**: `templates/wateringschedule.html`
- **Functionality**:
  - **Header Summary Cards**: Displays count of tasks Due Today, Due This Week, Next Plant to Water (with relative date like "Tomorrow, 4 Aug"), and Completed Today.
  - **Grouped Task Tabs**:
    - **Today / Overdue**: Highlights plants that need water right now.
    - **This Week**: Plants due in the next 7 days.
    - **Upcoming**: Future scheduled watering tasks.
  - **1-Click Mark Watered**: Instantly completes watering via AJAX, automatically updating next watering date and schedule subtext.

---

### 6. Garden Journal Page
- **Route**: `/journal`
- **File**: `templates/gardenjournal.html`
- **Functionality**:
  - **Rich Entry Creation**: Write notes, choose linked plant, select category (**Care**, **Feeding**, **Observation**, **Milestone**, **Repotting**).
  - **Multi-Photo Uploads**: Upload multiple plant growth photos per entry.
  - **Filtering & Search**: Search notes by keyword, filter by specific plant, or filter by entry category.
  - **Detail Inspector View**: Select any journal entry from the list to view its complete narrative, full-screen gallery modal, and associated plant profile details.
  - **Pagination**: Supports clean page navigation (5 entries per page).
  - **Edit / Delete Entries**: Update notes, add new photos, or remove entries.

---

### 7. Analytics & Stats Page
- **Route**: `/stats`
- **File**: `templates/stats.html`
- **Functionality**:
  - **Overall Garden Health Index**: Displays percentage score of healthy vs. stressed plants.
  - **Garden Breakdown Charts**: Graphical progress bars for journal category distribution (Care %, Feeding %, Observations %, Milestones %).
  - **Watering Activity Stats**: Total waterings completed count.
  - **Unified Timeline**: Combined reverse-chronological stream of watering events and journal posts.

---

### 8. User Profile Page
- **Route**: `/profile`
- **File**: `templates/profile.html`
- **Functionality**:
  - **User Bio & Contact**: Edit full name, email, bio, phone number, location, and timezone.
  - **Avatar Upload**: Custom profile image upload.
  - **Garden Badges & Achievements**: Displays unlocked achievements (e.g. "Sprout Starter", "Botanist Companion", "Hydration Hero", "Green Diary") based on user activity.
  - **Personal Preferences**: Configure temperature units (°C / °F), date formatting, start of week, default view, and language.

---

### 9. Settings Page
- **Route**: `/settings`
- **File**: `templates/settings.html`
- **Functionality**:
  - **Theme Customization**: Toggle between Light Mode and Dark Mode (saved in database preferences).
  - **Export Data Backup**: Click **Export JSON Backup** to download your complete plants and journal entries history as a `.json` file.
  - **Security / Password Change**: Update account password securely.
  - **Account Management**: Option to clear data or manage account settings.

---

## ❓ Troubleshooting & FAQ

### Q1: `ModuleNotFoundError: No module named 'flask'`
**Solution:** Ensure your virtual environment is activated (`venv\Scripts\activate` on Windows or `source venv/bin/activate` on Mac/Linux) and run `pip install -r requirements.txt`.

### Q2: How do I log in if I haven't configured Google OAuth?
**Solution:** You can use traditional Email/Password login! Click **Sign Up** to create an account, or log in with the default seeded demo account (`janini@example.com` / `password123`).

### Q3: How do I test the Forgot Password link locally?
**Solution:** When you request a password reset, Bloom Space prints the generated reset URL directly to your terminal/command prompt console window! Copy and paste that link into your browser.

### Q4: Database is locked or tables are missing?
**Solution:** Stop the server (`Ctrl + C`) and run `python database/init_db.py` to reset and re-seed the SQLite database schema.

---

## 📜 License & Credits

- **Developer**: Developed with ❤️ for plant lovers worldwide.
- **License**: Open Source under the MIT License. Feel free to customize and expand Bloom Space for your own gardening needs!

---

*Happy Gardening with **Bloom Space**! 🌱✨*
