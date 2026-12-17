# 🏠 EstateHub – Real Estate Portal

A full-stack real estate web application where users can browse property listings, filter them, contact owners and save favourites, while an admin manages everything from a dashboard.

Built with **Python (Flask)**, **SQLite** and plain **HTML / CSS / JavaScript** – no heavy frameworks, easy to run and easy to explain.

| Home | Listings with filters | Property details |
|---|---|---|
| ![Home](docs/screenshots/home.png) | ![Listings](docs/screenshots/listings.png) | ![Detail](docs/screenshots/property-detail.png) |

## ✨ Features

**For visitors / users**
- 🏘 **Property listings** – card grid with photo, price (₹ lakh / crore format), location, beds, baths and area
- 🔍 **Search & filters** – keyword, city, buy/rent, property type, price range, bedrooms, furnishing, plus sorting (newest, price, area) and pagination
- 📞 **Contact owner** – inquiry form on every property (saved to the database and visible to admin) and a "show phone number" reveal
- ❤️ **Favourite properties** – one-click heart button (AJAX, no page reload) and a personal *Favourites* page
- 👤 **Authentication** – register, login, logout with hashed passwords
- 📱 Fully responsive design

**Admin panel** (`/admin`)
- 📊 Dashboard – totals, unread inquiries, most-favourited properties, listings by city
- 🏠 Properties – add / edit / delete, upload photo or paste image URL, mark *featured*, mark *closed* (sold/rented)
- ✉️ Inquiries – read / unread tabs, mark as read, delete
- 👥 Users – view, promote/demote admin, delete

**Security basics included:** password hashing, CSRF protection on every POST, admin-only route guard, safe image upload validation (type + file signature + size limit), open-redirect protection, parameterised SQL queries.

## 🛠 Tech stack
| Layer | Tech |
|---|---|
| Backend | Python 3.9+, Flask |
| Database | SQLite (auto-created, includes demo data) |
| Frontend | Jinja2 templates, CSS (custom), vanilla JavaScript |

## 🚀 Run locally

```bash
# 1. Clone
git clone https://github.com/<your-username>/real-estate-portal.git
cd real-estate-portal

# 2. (Optional but recommended) virtual environment
python -m venv venv
venv\Scripts\activate          # Windows
# source venv/bin/activate     # macOS / Linux

# 3. Install dependency
pip install -r requirements.txt

# 4. Start the app
python app.py
```

Open **http://127.0.0.1:5000** in your browser.
The database (`realestate.db`) and 13 demo properties are created automatically on first run.

### 🔑 Demo logins
| Role | Email | Password |
|---|---|---|
| Admin | `admin@estatehub.com` | `admin123` |
| User | `user@example.com` | `user123` |

> Change these passwords before deploying anywhere public.

## 🧪 Tests
End-to-end tests cover listings, filters, contact form, auth, favourites, CSRF, access control and the full admin CRUD (including image upload):

```bash
python -m unittest discover -s tests -v
```

## 📁 Project structure
```
real-estate-portal/
├── app.py                  # Flask app: routes, auth, filters, admin
├── db.py                   # SQLite schema + demo data
├── requirements.txt
├── templates/              # Jinja2 pages (public + admin/)
├── static/
│   ├── css/style.css
│   ├── js/main.js          # favourites (AJAX), phone reveal, confirm dialogs
│   ├── img/                # generated placeholder illustrations
│   └── uploads/            # photos uploaded by admin
├── scripts/make_placeholders.py
├── tests/test_app.py
└── docs/screenshots/
```

## 🗄 Database design
- **users** (id, name, email, phone, password_hash, is_admin)
- **properties** (id, title, description, listing_type, property_type, price, city, locality, address, bedrooms, bathrooms, area_sqft, furnishing, image, owner_name, owner_phone, owner_email, featured, status)
- **favourites** (user_id, property_id) – many-to-many between users and properties
- **inquiries** (id, property_id, user_id, name, email, phone, message, status)

## 🔮 Future improvements
Multiple photos per property, owner accounts to post their own listings, map view, email notifications for inquiries, deployment on Render / PythonAnywhere.

## 📄 License
Free to use for learning and academic purposes.
