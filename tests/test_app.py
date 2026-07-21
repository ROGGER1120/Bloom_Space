import unittest
import os
import sqlite3
import json
from app import app, get_db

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

if __name__ == '__main__':
    unittest.main()
