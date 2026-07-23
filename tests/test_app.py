import unittest
import os
import sqlite3
import json
from datetime import datetime
from app import app, get_db, get_watering_action_count, get_care_streak_days, get_watering_trend

class BloomSpaceTestCase(unittest.TestCase):
    def setUp(self):
        # Configure app for testing
        app.config['TESTING'] = True
        app.config['WTF_CSRF_ENABLED'] = False
        app.config['SECRET_KEY'] = 'test-secret'
        self.client = app.test_client()
        
    def test_login_redirect(self):
        # Accessing dashboard should redirect to login
        response = self.client.get('/dashboard')
        self.assertEqual(response.status_code, 302)
        self.assertIn('/login', response.location)
        
    def test_login_page_load(self):
        # Accessing login page directly
        response = self.client.get('/login')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Bloom Space', response.data)
        self.assertIn(b'Email or Username', response.data)
        
    def test_register_page_load(self):
        # Accessing register page directly
        response = self.client.get('/register')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'Sign Up', response.data)
        self.assertIn(b'Full Name', response.data)

    def test_database_connection(self):
        # Verify db helper works within app context
        with app.app_context():
            db = get_db()
            self.assertIsInstance(db, sqlite3.Connection)
            # Ensure test user exists
            db.execute("INSERT OR IGNORE INTO users (user_id, full_name, email, password) VALUES (1, 'Janini', 'janini@example.com', 'pass')")
            db.commit()
            # Test user seeded correctly
            user = db.execute("SELECT * FROM users WHERE email = ?", ('janini@example.com',)).fetchone()
            self.assertIsNotNone(user)
            self.assertIn(user['full_name'], ['Janini', 'Janani'])

    def test_plant_request_graduation_flow(self):
        with app.app_context():
            db = get_db()
            # Ensure we have mock users
            db.execute("INSERT OR IGNORE INTO users (user_id, full_name, email, password) VALUES (2, 'User Two', 'two@example.com', 'pass')")
            db.execute("INSERT OR IGNORE INTO users (user_id, full_name, email, password) VALUES (3, 'User Three', 'three@example.com', 'pass')")
            db.commit()

        # Login as User 1 (Janini)
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1

        # Check library page loads
        res = self.client.get('/library')
        self.assertEqual(res.status_code, 200)

        # 1. Request a new plant
        plant_data = {
            'plant_name': 'Blue Orchid',
            'botanical_name': 'Phalaenopsis coerulea',
            'category': 'Flowering Plant',
            'care_level': 'Moderate',
            'sunlight': 'Indirect Bright',
            'watering': 'Water every 7 days',
            'description': 'Beautiful rare orchid.'
        }
        res = self.client.post('/library/request', data=plant_data, follow_redirects=True)
        self.assertEqual(res.status_code, 200)
        
        with app.app_context():
            db = get_db()
            req = db.execute("SELECT * FROM plant_requests WHERE plant_name = ?", ('Blue Orchid',)).fetchone()
            self.assertIsNotNone(req)
            self.assertEqual(req['status'], 'Pending')
            self.assertEqual(req['votes_count'], 1)

            # Check that user 1 cannot vote again (should redirect or flash error)
            has_voted = db.execute("SELECT 1 FROM request_votes WHERE request_id = ? AND user_id = ?", (req['request_id'], 1)).fetchone()
            self.assertTrue(has_voted)

        # 2. Try to vote again as user 1
        res = self.client.post(f"/library/request/vote/{req['request_id']}", follow_redirects=True)
        # Should flash warning/error
        self.assertIn(b'already upvoted', res.data)

        # 3. Vote as User 2
        with self.client.session_transaction() as sess:
            sess['user_id'] = 2
        res = self.client.post(f"/library/request/vote/{req['request_id']}", follow_redirects=True)
        self.assertEqual(res.status_code, 200)

        with app.app_context():
            db = get_db()
            req = db.execute("SELECT * FROM plant_requests WHERE plant_name = ?", ('Blue Orchid',)).fetchone()
            self.assertEqual(req['votes_count'], 2)

        # 4. Vote as User 3 (this should trigger graduation)
        with self.client.session_transaction() as sess:
            sess['user_id'] = 3
        res = self.client.post(f"/library/request/vote/{req['request_id']}", follow_redirects=True)
        self.assertEqual(res.status_code, 200)

        with app.app_context():
            db = get_db()
            # Request should now be approved
            req = db.execute("SELECT * FROM plant_requests WHERE plant_name = ?", ('Blue Orchid',)).fetchone()
            self.assertEqual(req['status'], 'Approved')

            # Plant should be added to the main plant_library catalog
            lib_plant = db.execute("SELECT * FROM plant_library WHERE plant_name = ?", ('Blue Orchid',)).fetchone()
            self.assertIsNotNone(lib_plant)
            self.assertEqual(lib_plant['botanical_name'], 'Phalaenopsis coerulea')
            self.assertEqual(lib_plant['category'], 'Flowering Plant')
            self.assertEqual(lib_plant['care_level'], 'Moderate')

            # Clean up mock users and the library plant for isolation
            db.execute("DELETE FROM request_votes WHERE request_id = ?", (req['request_id'],))
            db.execute("DELETE FROM plant_requests WHERE request_id = ?", (req['request_id'],))
            db.execute("DELETE FROM plant_library WHERE plant_name = ?", ('Blue Orchid',))
            db.execute("DELETE FROM users WHERE user_id IN (2, 3)")
            db.commit()

    def test_add_plant_uses_custom_species_from_other_option(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1

        response = self.client.post('/myplants/add', data={
            'plant_name': 'Custom Mint',
            'species': 'Other',
            'species_other': 'Medicinal Plant',
            'watering_frequency': '4',
            'sunlight': 'Partial Sun',
            'location': 'Indoor'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        with app.app_context():
            db = get_db()
            plant = db.execute(
                "SELECT * FROM my_plants WHERE user_id = ? AND plant_name = ? ORDER BY plant_id DESC",
                (1, 'Custom Mint')
            ).fetchone()
            self.assertIsNotNone(plant)
            self.assertEqual(plant['species'], 'Medicinal Plant')

            db.execute("DELETE FROM my_plants WHERE plant_id = ?", (plant['plant_id'],))
            db.commit()

    def test_edit_plant_uses_custom_species_from_other_option(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1

        with app.app_context():
            db = get_db()
            db.execute("""
                INSERT INTO my_plants (
                    user_id, plant_name, species, watering_frequency, sunlight, image, location,
                    last_watered_date, next_watering_date, status, date_added
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                1, 'Edit Test Plant', 'Herb', 3, 'Bright Indirect Light', 'default_plant.svg',
                'Indoor', '2026-07-20', '2026-07-23', 'Healthy', '2026-07-20'
            ))
            plant_id = db.execute(
                "SELECT plant_id FROM my_plants WHERE user_id = ? AND plant_name = ? ORDER BY plant_id DESC",
                (1, 'Edit Test Plant')
            ).fetchone()['plant_id']
            db.execute(
                "INSERT INTO watering_schedule (plant_id, watering_date, status) VALUES (?, ?, ?)",
                (plant_id, '2026-07-23', 'Pending')
            )
            db.commit()

        response = self.client.post(f'/myplants/edit/{plant_id}', data={
            'plant_name': 'Edit Test Plant',
            'species': 'Other',
            'species_other': 'Rare Hybrid',
            'watering_frequency': '5',
            'sunlight': 'Filtered Light',
            'location': 'Outdoor',
            'status': 'Healthy'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        with app.app_context():
            db = get_db()
            plant = db.execute("SELECT * FROM my_plants WHERE plant_id = ?", (plant_id,)).fetchone()
            self.assertIsNotNone(plant)
            self.assertEqual(plant['species'], 'Rare Hybrid')
            self.assertEqual(plant['watering_frequency'], 5)
            self.assertEqual(plant['location'], 'Outdoor')

            db.execute("DELETE FROM my_plants WHERE plant_id = ?", (plant_id,))
            db.commit()

    def test_profile_page_renders_timezone_dropdown(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1

        response = self.client.get('/profile')
        self.assertEqual(response.status_code, 200)
        self.assertIn(b'<select name="timezone" class="form-control">', response.data)
        self.assertIn(b'Asia/Kolkata', response.data)

    def test_profile_update_saves_selected_timezone(self):
        with self.client.session_transaction() as sess:
            sess['user_id'] = 1

        with app.app_context():
            db = get_db()
            original_user = db.execute("SELECT * FROM users WHERE user_id = ?", (1,)).fetchone()
            original_timezone = original_user['timezone']

        response = self.client.post('/profile', data={
            'form_type': 'personal_info',
            'full_name': 'Janini',
            'email': 'janini@example.com',
            'phone': '+91 98765 43210',
            'location': 'Bangalore, Karnataka, India',
            'timezone': 'Europe/London'
        }, follow_redirects=True)
        self.assertEqual(response.status_code, 200)

        with app.app_context():
            db = get_db()
            updated_user = db.execute("SELECT * FROM users WHERE user_id = ?", (1,)).fetchone()
            self.assertEqual(updated_user['timezone'], 'Europe/London')

            db.execute("UPDATE users SET timezone = ? WHERE user_id = ?", (original_timezone, 1))
            db.commit()

    def test_stats_helpers_use_journaled_watering_actions(self):
        with app.app_context():
            db = get_db()
            db.execute("DELETE FROM my_plants WHERE plant_id = ?", (4001,))
            db.execute("DELETE FROM users WHERE user_id = ?", (4,))
            db.execute("INSERT OR IGNORE INTO users (user_id, full_name, email, password) VALUES (4, 'Stats User', 'stats@example.com', 'pass')")
            db.execute("""
                INSERT INTO my_plants (
                    plant_id, user_id, plant_name, species, watering_frequency, sunlight, image, location,
                    last_watered_date, next_watering_date, status, date_added
                ) VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
            """, (
                4001, 4, 'Stats Plant', 'Herb', 3, 'Bright Indirect Light', 'default_plant.svg',
                'Indoor', '2026-07-21', '2026-07-24', 'Healthy', '2026-07-20'
            ))

            db.execute("INSERT INTO watering_schedule (plant_id, watering_date, status) VALUES (?, ?, ?)", (4001, '2026-07-18', 'Completed'))
            db.execute("INSERT INTO watering_schedule (plant_id, watering_date, status) VALUES (?, ?, ?)", (4001, '2026-07-21', 'Completed'))
            db.execute("INSERT INTO watering_schedule (plant_id, watering_date, status) VALUES (?, ?, ?)", (4001, '2026-07-24', 'Pending'))

            db.execute("""
                INSERT INTO garden_journal (user_id, plant_id, title, note, image, category, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (4, 4001, 'Watered Stats Plant', 'Routine watering completed.', json.dumps([]), 'Care', '2026-07-21 09:00:00'))
            db.execute("""
                INSERT INTO garden_journal (user_id, plant_id, title, note, image, category, created_at)
                VALUES (?, ?, ?, ?, ?, ?, ?)
            """, (4, 4001, 'Checked leaf color', 'Leaves look healthy.', json.dumps([]), 'Observation', '2026-07-20 08:00:00'))
            db.commit()

            self.assertEqual(get_watering_action_count(db, 4), 1)
            self.assertEqual(get_watering_action_count(db, 4, '2026-07-01', '2026-07-31'), 1)
            self.assertEqual(get_care_streak_days(db, 4, datetime(2026, 7, 21, 12, 0, 0)), 2)

            trend = get_watering_trend(db, 4, datetime(2026, 7, 21, 12, 0, 0))
            today_entry = trend[-1]
            self.assertEqual(today_entry['label'], 'Today')
            self.assertEqual(today_entry['count'], 1)

            db.execute("DELETE FROM my_plants WHERE plant_id = ?", (4001,))
            db.execute("DELETE FROM users WHERE user_id = ?", (4,))
            db.commit()

if __name__ == '__main__':
    unittest.main()
