# My Grocery Shopper

A personal grocery shopping app that works **offline**. Keep your own price list with pictures, build a cart for each shop visit, edit prices as they change, and see where your money goes. It installs on a phone like a native app and syncs to the cloud whenever a connection is available.

**Live demo:** (https://mpshopper-1.onrender.com) 


<img width="1339" height="603" alt="Screenshot 2026-11-25 143331" src="https://github.com/user-attachments/assets/4907a237-2d91-488e-ae2b-a11d0b9df522" />
<img width="1335" height="610" alt="Screenshot 2026-11-25 143418" src="https://github.com/user-attachments/assets/9411a561-48d2-4e21-afe3-0671af9922df" />


## Features

- **Your own shelf.** Add products with a picture, category, unit (kg, bag, tin...), default quantity and price.
- **Price tracking.** Edit a price whenever it changes. Every change is recorded, and each product shows a rise or fall badge.
- **Shopping cart.** Tap products on the dashboard to add them. Adjust quantity and the price you actually see in the shop.
- **Budget meter.** Set a budget per trip and watch the remaining amount. It warns you at 90% and when you go over.
- **Trip history.** Finished trips keep the prices you paid. Repeat a past trip with one tap.
- **Stats.** Monthly spending, spending by category, most-bought items, and a "where is it cheapest?" store comparison per product.
- **Works offline.** Everything is stored on the device first. Changes sync automatically when you are back online.
- **Installable (PWA)** with a mobile-first layout and a bottom tab bar on phones.
- **Edit and delete products**, search your history, and manage your profile (username and password).
- **Tick items off in the cart** as you shop; bought items fade so you can see what is left.
- **Barcode scanning.** Scan a product to add it to your cart, or scan an unknown one to create it (the name is suggested from the open Open Food Facts database). Works with the camera in Chrome and Edge; elsewhere, type the number or use a USB scanner.
- **Pantry.** Track what you have at home, set a "running low" level, and add low items to the cart in one tap. Finishing a trip restocks the pantry automatically.
- **Households.** Create a household and share the invite code: everyone in it uses the same shelf, cart, pantry and history, and changes appear on each phone after syncing. Your own data stays safe in your account if you join someone else's household, and comes back if you leave.
- **Download your cart** as a printable checklist (.txt) or a spreadsheet (.csv).
- **Pictures are shrunk on your phone** before saving, so uploads are quick and light on data.
- **Accounts.** Each person only ever sees their own data.

## How it works

```mermaid
flowchart LR
  subgraph Device["Browser or installed app"]
    UI["React UI"] --> API["api.js (local API)"]
    API --> DB[("IndexedDB via Dexie")]
    SYNC["sync.js"] <--> DB
    SW["Service worker"]
  end
  SYNC <-->|"HTTPS: push, pull, images"| DJ["Django REST API"]
  DJ --> PG[("PostgreSQL")]
  DJ --> CL["Cloudinary pictures"]
```

The app is **offline-first**. The screens read and write a database inside the browser, so they never wait for the network. A background sync sends local changes to the server and receives changes made elsewhere. See [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md) for the details.

## Tech stack

| Layer | Technology |
|---|---|
| Frontend | React 19, Vite 8, React Router 7, lucide-react icons |
| Offline | Dexie (IndexedDB), vite-plugin-pwa (service worker, installable app) |
| Backend | Python 3.13, Django 6.1, Django REST Framework (token auth) |
| Database | PostgreSQL |
| Pictures | Cloudinary (local disk in development) |
| Hosting | Render (API and static site), Neon (database) |

## Quick start

You need Python 3.12+, Node.js 20.19+ (or 22.12+), and a running PostgreSQL.

```bash
git clone https://github.com/Zeehy123/MPshopper.git
cd MPshopper
```

**Backend**

```bash
cd backend
python -m venv venv
source venv/bin/activate          # Windows: venv\Scripts\activate
pip install -r requirements.txt
cp .env.example .env              # then edit DATABASE_URL
python manage.py migrate
python manage.py createsuperuser
python manage.py runserver
```

**Frontend** (in a second terminal)

```bash
cd frontend
npm install
cp .env.example .env              # VITE_API_URL=http://127.0.0.1:8000/api
npm run dev
```

Open http://localhost:5173, create an account, and add a product. Full setup notes and troubleshooting are in [docs/DEVELOPMENT.md](docs/DEVELOPMENT.md).

## Project structure

```
MPshopper/
├── backend/                 Django API
│   ├── config/              settings, root URLs
│   └── shop/                models, sync endpoints, accounts, admin
├── frontend/                React app (PWA)
│   └── src/
│       ├── pages/           Dashboard, Add product, Cart, History, Stats, Login
│       ├── components/      ProductCard, CartItemRow, SyncStatus, Navbar...
│       ├── context/         Auth and Cart state
│       ├── api.js           the app's data layer (reads and writes IndexedDB)
│       ├── db.js            Dexie schema and outbox helpers
│       ├── sync.js          push, pull and image upload
│       └── auth.js          login and token storage
└── docs/                    architecture, API, development, deployment
```

## Documentation

| Document | What is in it |
|---|---|
| [Architecture](docs/ARCHITECTURE.md) | Offline-first design, data model, sync algorithm, security |
| [API reference](docs/API.md) | Every endpoint with request and response examples |
| [Development guide](docs/DEVELOPMENT.md) | Local setup, environment variables, common problems |
| [Deployment guide](docs/DEPLOYMENT.md) | Render, Neon and Cloudinary, step by step |

## Known limitations

- Conflicts are resolved by **last edit wins**. That works for one person on a few devices or a family taking turns, but it is not a live collaborative editor: two people changing the same item at the same moment will keep whichever edit syncs last.
- A household has up to 10 people. Joining or leaving switches that phone to a different set of data, so changes made offline and not yet synced are asked to be sent first.
- On the free hosting plan the API sleeps when idle, so the first sync after a quiet spell can take up to a minute. The app itself still opens and works offline.
- There is no password reset yet.

## Roadmap

Meal planner that builds a shopping list from recipes (using what the pantry already has). On hold for now.

## Running the tests

```bash
# frontend: the app's logic (image sizing, barcode checks, pantry rules)
cd frontend
npm test

# backend: sync, accounts and the data rules
cd backend
python manage.py test
```

## Author

Built by Zainab Yusuf ([@Zeehy123](https://github.com/Zeehy123)).
