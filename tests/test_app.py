"""End-to-end tests. Run:  python -m unittest discover -s tests -v"""
import io
import os
import re
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
_tmp = tempfile.mkdtemp()
os.environ["DATABASE_PATH"] = os.path.join(_tmp, "test.db")

import app as portal  # noqa: E402

PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 32


class PortalTests(unittest.TestCase):
    def setUp(self):
        portal.app.config["TESTING"] = True
        self.c = portal.app.test_client()

    def token(self, path="/"):
        html = self.c.get(path).get_data(as_text=True)
        return re.search(r'name="csrf-token" content="([^"]+)"', html).group(1)

    def login(self, email, password):
        t = self.token("/login")
        return self.c.post("/login", data={"email": email, "password": password, "csrf_token": t}, follow_redirects=True)

    # ---- public
    def test_home_and_listing_pages(self):
        self.assertEqual(self.c.get("/").status_code, 200)
        page1 = self.c.get("/properties").get_data(as_text=True)
        self.assertIn("4 BHK Penthouse", page1)          # newest listing first
        self.assertIn("page=2", page1)                   # pagination present
        page2 = self.c.get("/properties?page=2").get_data(as_text=True)
        self.assertIn("Sea-View Apartment", page2)

    def test_filters(self):
        def titles(qs):
            return self.c.get("/properties?" + qs).get_data(as_text=True)
        self.assertNotIn("Premium Office", titles("listing_type=sale"))
        self.assertIn("Premium Office", titles("listing_type=rent"))
        self.assertIn("Hinjewadi", titles("city=pune&property_type=plot"))
        self.assertNotIn("Sea-View", titles("max_price=1000000"))
        self.assertIn("No properties match", titles("q=zzzzzz"))
        self.assertIn("4 BHK Penthouse", titles("bedrooms=4"))

    def test_sort_price(self):
        html = self.c.get("/properties?listing_type=sale&sort=price_high").get_data(as_text=True)
        self.assertLess(html.index("Luxury Villa"), html.index("Sea-View"))

    def test_detail_and_404(self):
        self.assertEqual(self.c.get("/property/1").status_code, 200)
        self.assertEqual(self.c.get("/property/9999").status_code, 404)

    def test_csrf_blocks_post(self):
        self.assertEqual(self.c.post("/login", data={"email": "a", "password": "b"}).status_code, 400)

    # ---- contact owner
    def test_contact_owner(self):
        t = self.token("/property/1")
        bad = self.c.post("/property/1/contact", data={"name": "A", "email": "x", "phone": "1", "message": "", "csrf_token": t})
        self.assertEqual(bad.status_code, 400)
        ok = self.c.post("/property/1/contact", follow_redirects=True, data={
            "name": "Test Buyer", "email": "buyer@example.com", "phone": "9998887776",
            "message": "Is this still available?", "csrf_token": t})
        self.assertIn("Your message has been sent", ok.get_data(as_text=True))

    # ---- auth + favourites
    def test_register_login_favourites(self):
        t = self.token("/register")
        r = self.c.post("/register", follow_redirects=True, data={
            "name": "Student One", "email": "student@example.com", "phone": "9876543210",
            "password": "secret12", "csrf_token": t})
        self.assertIn("Welcome to EstateHub", r.get_data(as_text=True))
        t = self.token("/")
        r = self.c.post("/favourite/2", headers={"X-CSRF-Token": t})
        self.assertEqual(r.get_json(), {"favourited": True, "count": 1})
        self.assertIn("2 BHK Modern Flat", self.c.get("/favourites").get_data(as_text=True))
        r = self.c.post("/favourite/2", headers={"X-CSRF-Token": t})
        self.assertEqual(r.get_json()["favourited"], False)
        # duplicate registration rejected
        self.c.post("/logout", data={"csrf_token": t})
        t = self.token("/register")
        r = self.c.post("/register", data={"name": "Dup", "email": "student@example.com", "password": "secret12", "csrf_token": t})
        self.assertIn("already exists", r.get_data(as_text=True))

    def test_favourite_requires_login(self):
        t = self.token("/")
        r = self.c.post("/favourite/1", headers={"X-CSRF-Token": t})
        self.assertEqual(r.status_code, 401)
        self.assertEqual(self.c.get("/favourites").status_code, 302)

    def test_wrong_password(self):
        r = self.login("user@example.com", "nope")
        self.assertIn("Invalid email or password", r.get_data(as_text=True))

    def test_open_redirect_blocked(self):
        t = self.token("/login")
        r = self.c.post("/login", data={"email": "user@example.com", "password": "user123",
                                        "next": "//evil.com", "csrf_token": t})
        self.assertNotIn("evil.com", r.headers.get("Location", ""))

    # ---- admin
    def test_admin_access_control(self):
        self.assertEqual(self.c.get("/admin").status_code, 302)  # anonymous
        self.login("user@example.com", "user123")
        self.assertEqual(self.c.get("/admin").status_code, 403)  # normal user

    def test_admin_crud(self):
        self.login("admin@estatehub.com", "admin123")
        for path in ("/admin", "/admin/properties", "/admin/inquiries", "/admin/users", "/admin/properties/new"):
            self.assertEqual(self.c.get(path).status_code, 200, path)
        t = self.token("/admin/properties/new")
        data = {"title": "Test Flat for Sale", "listing_type": "sale", "property_type": "apartment", "price": "4500000",
                "city": "nagpur", "locality": "Dharampeth", "bedrooms": "2", "bathrooms": "2", "area_sqft": "900",
                "furnishing": "semi-furnished", "owner_name": "Owner X", "owner_phone": "9000012345",
                "status": "active", "featured": "1", "csrf_token": t, "description": "Nice", "address": "",
                "owner_email": "", "image_url": ""}
        # validation failure
        bad = self.c.post("/admin/properties/new", data={**data, "price": ""})
        self.assertEqual(bad.status_code, 400)
        # create with image upload
        r = self.c.post("/admin/properties/new", data={**data, "image": (io.BytesIO(PNG), "pic.png")},
                        content_type="multipart/form-data", follow_redirects=True)
        html = r.get_data(as_text=True)
        self.assertIn("Property added", html)
        self.assertIn("Test Flat for Sale", html)
        row = portal.db.connect().execute("SELECT * FROM properties WHERE title='Test Flat for Sale'").fetchone()
        self.assertEqual(row["city"], "Nagpur")
        self.assertTrue(row["image"].endswith(".png"))
        upload = os.path.join(portal.UPLOAD_DIR, row["image"])
        self.assertTrue(os.path.isfile(upload))
        # fake image rejected
        bad = self.c.post("/admin/properties/new", data={**data, "image": (io.BytesIO(b"<?php evil ?>"), "x.png")},
                          content_type="multipart/form-data")
        self.assertEqual(bad.status_code, 400)
        # edit
        pid = row["id"]
        r = self.c.post("/admin/properties/%d/edit" % pid, data={**data, "price": "5000000", "title": "Test Flat Updated"},
                        content_type="multipart/form-data", follow_redirects=True)
        self.assertIn("Property updated", r.get_data(as_text=True))
        # public page shows it, then delete
        self.assertEqual(self.c.get("/property/%d" % pid).status_code, 200)
        r = self.c.post("/admin/properties/%d/delete" % pid, data={"csrf_token": t}, follow_redirects=True)
        self.assertIn("Property deleted", r.get_data(as_text=True))
        self.assertFalse(os.path.exists(upload))
        self.assertEqual(self.c.get("/property/%d" % pid).status_code, 404)

    def test_admin_inquiries_and_users(self):
        t = self.token("/property/3")
        self.c.post("/property/3/contact", data={"name": "Zed", "email": "z@example.com", "phone": "9990001112",
                                                 "message": "Please call me", "csrf_token": t})
        self.login("admin@estatehub.com", "admin123")
        html = self.c.get("/admin/inquiries?status=new").get_data(as_text=True)
        self.assertIn("Please call me", html)
        iid = portal.db.connect().execute("SELECT id FROM inquiries WHERE name='Zed'").fetchone()["id"]
        t = self.token("/admin")
        self.c.post("/admin/inquiries/%d/read" % iid, data={"csrf_token": t})
        row = portal.db.connect().execute("SELECT status FROM inquiries WHERE id=?", (iid,)).fetchone()
        self.assertEqual(row["status"], "read")
        self.c.post("/admin/inquiries/%d/delete" % iid, data={"csrf_token": t})
        self.assertIsNone(portal.db.connect().execute("SELECT 1 FROM inquiries WHERE id=?", (iid,)).fetchone())
        # cannot delete self
        me = portal.db.connect().execute("SELECT id FROM users WHERE email='admin@estatehub.com'").fetchone()["id"]
        r = self.c.post("/admin/users/%d/delete" % me, data={"csrf_token": t}, follow_redirects=True)
        self.assertIn("cannot delete your own", r.get_data(as_text=True))


if __name__ == "__main__":
    unittest.main()
