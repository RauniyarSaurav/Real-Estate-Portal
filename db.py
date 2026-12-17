"""Database layer: schema, connection helper and demo data (SQLite)."""
import os
import sqlite3

from werkzeug.security import generate_password_hash

BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.environ.get("DATABASE_PATH", os.path.join(BASE_DIR, "realestate.db"))

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    name          TEXT NOT NULL,
    email         TEXT NOT NULL UNIQUE,
    phone         TEXT,
    password_hash TEXT NOT NULL,
    is_admin      INTEGER NOT NULL DEFAULT 0,
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS properties (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    title         TEXT NOT NULL,
    description   TEXT,
    listing_type  TEXT NOT NULL CHECK (listing_type IN ('sale','rent')),
    property_type TEXT NOT NULL,
    price         INTEGER NOT NULL,
    city          TEXT NOT NULL,
    locality      TEXT,
    address       TEXT,
    bedrooms      INTEGER NOT NULL DEFAULT 0,
    bathrooms     INTEGER NOT NULL DEFAULT 0,
    area_sqft     INTEGER NOT NULL DEFAULT 0,
    furnishing    TEXT NOT NULL DEFAULT 'unfurnished',
    image         TEXT,
    owner_name    TEXT NOT NULL,
    owner_phone   TEXT NOT NULL,
    owner_email   TEXT,
    featured      INTEGER NOT NULL DEFAULT 0,
    status        TEXT NOT NULL DEFAULT 'active' CHECK (status IN ('active','closed')),
    created_at    TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE TABLE IF NOT EXISTS favourites (
    user_id     INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    created_at  TEXT NOT NULL DEFAULT (datetime('now')),
    PRIMARY KEY (user_id, property_id)
);

CREATE TABLE IF NOT EXISTS inquiries (
    id          INTEGER PRIMARY KEY AUTOINCREMENT,
    property_id INTEGER NOT NULL REFERENCES properties(id) ON DELETE CASCADE,
    user_id     INTEGER REFERENCES users(id) ON DELETE SET NULL,
    name        TEXT NOT NULL,
    email       TEXT NOT NULL,
    phone       TEXT NOT NULL,
    message     TEXT NOT NULL,
    status      TEXT NOT NULL DEFAULT 'new' CHECK (status IN ('new','read')),
    created_at  TEXT NOT NULL DEFAULT (datetime('now'))
);

CREATE INDEX IF NOT EXISTS idx_properties_city ON properties(city);
CREATE INDEX IF NOT EXISTS idx_properties_price ON properties(price);
"""

# (title, description, listing_type, property_type, price, city, locality, address,
#  bedrooms, bathrooms, area_sqft, furnishing, owner_name, owner_phone, owner_email, featured)
DEMO_PROPERTIES = [
    ("3 BHK Sea-View Apartment", "Bright corner apartment on a high floor with an open sea view, modular kitchen, covered parking and 24x7 security. Walking distance to Bandra station and the promenade.",
     "sale", "apartment", 28500000, "Mumbai", "Bandra West", "Hill Road, Bandra West, Mumbai 400050", 3, 3, 1450, "furnished", "Rohan Mehta", "9876500001", "rohan.mehta@example.com", 1),
    ("2 BHK Modern Flat near IT Park", "Well-ventilated flat in a gated society with gym, clubhouse and children's play area. Ten minutes from the ITPL tech park.",
     "sale", "apartment", 8500000, "Bangalore", "Whitefield", "Varthur Road, Whitefield, Bangalore 560066", 2, 2, 1100, "semi-furnished", "Anita Rao", "9876500002", "anita.rao@example.com", 0),
    ("Luxury Villa with Private Garden", "Five-bedroom independent villa with a landscaped garden, home theatre, servant quarters and a two-car garage in a prime residential enclave.",
     "sale", "villa", 65000000, "Hyderabad", "Banjara Hills", "Road No. 12, Banjara Hills, Hyderabad 500034", 5, 5, 4200, "furnished", "Imran Qureshi", "9876500003", "imran.q@example.com", 1),
    ("1 BHK Studio near Metro Station", "Compact, fully furnished studio ideal for working professionals. Five-minute walk to the metro and a nearby market.",
     "rent", "apartment", 18000, "Delhi", "Dwarka Sector 12", "Sector 12, Dwarka, New Delhi 110078", 1, 1, 520, "furnished", "Sunita Verma", "9876500004", "sunita.v@example.com", 0),
    ("4 BHK Independent House", "Spacious double-storey house with a front lawn, terrace, and ample parking. Quiet street, close to schools and hospitals.",
     "sale", "house", 12500000, "Indore", "Vijay Nagar", "Scheme 54, Vijay Nagar, Indore 452010", 4, 3, 2400, "unfurnished", "Deepak Joshi", "9876500005", "deepak.j@example.com", 1),
    ("Residential Plot in Growing Hinjewadi", "Clear-title, east-facing residential plot in a developed layout with internal roads, drainage and street lights. Great for investment or building your own home.",
     "sale", "plot", 6500000, "Pune", "Hinjewadi Phase 2", "Near Wipro Circle, Hinjewadi, Pune 411057", 0, 0, 2000, "unfurnished", "Kiran Patil", "9876500006", "kiran.patil@example.com", 0),
    ("Premium Office Space in Cyber City", "Ready-to-move office with workstations for 30, conference room, pantry and power backup in a Grade-A tower.",
     "rent", "commercial", 95000, "Gurgaon", "Cyber City", "DLF Cyber City, Phase 2, Gurgaon 122002", 0, 2, 1800, "semi-furnished", "Vikram Malhotra", "9876500007", "vikram.m@example.com", 0),
    ("3 BHK Family Apartment for Rent", "Airy apartment overlooking a green park, with two balconies, wardrobes in all rooms and a dedicated parking slot.",
     "rent", "apartment", 42000, "Pune", "Koregaon Park", "Lane 5, Koregaon Park, Pune 411001", 3, 3, 1600, "semi-furnished", "Neha Kulkarni", "9876500008", "neha.k@example.com", 0),
    ("Heritage-Style Villa in C-Scheme", "Elegant four-bedroom villa with arched verandahs, a courtyard and modern interiors, located in the heart of the Pink City.",
     "sale", "villa", 32000000, "Jaipur", "C-Scheme", "Ashok Marg, C-Scheme, Jaipur 302001", 4, 4, 3500, "semi-furnished", "Raghav Singh Shekhawat", "9876500009", "raghav.s@example.com", 1),
    ("2 BHK Apartment in Salt Lake", "Well-maintained flat with a lift, 24x7 water supply and covered parking. Close to Sector V offices and City Centre mall.",
     "sale", "apartment", 6200000, "Kolkata", "Salt Lake Sector 3", "Sector 3, Salt Lake City, Kolkata 700106", 2, 2, 980, "unfurnished", "Soumya Banerjee", "9876500010", "soumya.b@example.com", 0),
    ("Corner Shop in Main Market", "Ground-floor corner shop with high footfall and large glass frontage. Suitable for retail, showroom or a cafe.",
     "sale", "commercial", 11000000, "Chandigarh", "Sector 17", "Sector 17 Plaza, Chandigarh 160017", 0, 1, 450, "unfurnished", "Harpreet Gill", "9876500011", "harpreet.g@example.com", 0),
    ("2 BHK Furnished Flat for Rent", "Move-in-ready flat with AC in bedrooms, washing machine, fridge and a sofa set. Near Anna Nagar tower park and metro.",
     "rent", "apartment", 26000, "Chennai", "Anna Nagar", "2nd Avenue, Anna Nagar, Chennai 600040", 2, 2, 1050, "furnished", "Lakshmi Narayanan", "9876500012", "lakshmi.n@example.com", 0),
    ("4 BHK Penthouse with Terrace", "Top-floor penthouse with a private terrace, lake view, jacuzzi and two reserved parking spots in a premium tower.",
     "rent", "apartment", 150000, "Mumbai", "Powai", "Hiranandani Gardens, Powai, Mumbai 400076", 4, 4, 2800, "furnished", "Farah Khan", "9876500013", "farah.khan@example.com", 1),
]


def connect():
    conn = sqlite3.connect(DB_PATH)
    conn.row_factory = sqlite3.Row
    conn.execute("PRAGMA foreign_keys = ON")
    return conn


def init_db():
    """Create tables and load demo data the first time the app runs."""
    conn = connect()
    conn.executescript(SCHEMA)
    if conn.execute("SELECT COUNT(*) FROM users").fetchone()[0] == 0:
        conn.execute(
            "INSERT INTO users (name, email, phone, password_hash, is_admin) VALUES (?,?,?,?,1)",
            ("Admin", "admin@estatehub.com", "9000000000", generate_password_hash("admin123")),
        )
        conn.execute(
            "INSERT INTO users (name, email, phone, password_hash, is_admin) VALUES (?,?,?,?,0)",
            ("Demo User", "user@example.com", "9111111111", generate_password_hash("user123")),
        )
    if conn.execute("SELECT COUNT(*) FROM properties").fetchone()[0] == 0:
        conn.executemany(
            """INSERT INTO properties
               (title, description, listing_type, property_type, price, city, locality, address,
                bedrooms, bathrooms, area_sqft, furnishing, owner_name, owner_phone, owner_email, featured)
               VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)""",
            DEMO_PROPERTIES,
        )
    conn.commit()
    conn.close()
