# Best Price Predictor

**Best Price Predictor** is an AI-powered Python & Flask web application designed to help shoppers in Pakistan upload a product image, automatically identify product details, compare total landed costs (product price + delivery charges) across major Pakistani online shopping platforms, and highlight the cheapest overall option.

> **Transparency Notice (Demo vs. Live Mode):**
> By default (`USE_LIVE_STORE_APIS=false`), store prices, delivery fees, and availability are served from a **clearly labelled Demo Catalog** (`app/data/demo_catalog.json`) and are **not live prices**. Live store fetching only runs when authorized partner API credentials are configured in `.env`. Similarly, when `GEMINI_API_KEY` is omitted, product recognition runs in **Demo Recognition Mode** rather than pretending to call Gemini.

---

## Features

- **Specialized for Mobile Phones & Tech in Pakistan**: Built for all mobile phone brands (Samsung, Apple, Xiaomi/Redmi/POCO, Infinix, Tecno, itel, Oppo, Vivo, Realme, OnePlus, etc.) and tech/electronics (laptops, earbuds, smartwatches, chargers, power banks, accessories, including unbranded/generic items).
- **Mandatory Product Name + Image Verification**: Requires the user to enter a product name alongside the uploaded image so Google Gemini (`gemini-3.5-flash-lite`) can verify the exact model, variant (RAM/storage/wattage), and confidence level (`high` / `medium` / `low`).
- **Modern Blue & White UI**: Responsive Bootstrap 5 interface with drag-and-drop image upload, instant preview, multi-step loading animation, Cards/Table toggle, Free Delivery filter, and sorting controls.
- **Secure Image Validation**: Validates allowed extensions (`JPG`, `JPEG`, `PNG`, `WEBP`), maximum upload size (`5 MB` default), and actual image binary structure via Pillow (`Image.open().verify()`).
- **Manage Verified Store Prices (`/manage`)**: Real SQLite database (`data/best_price_predictor.db`, or system temp dir on Vercel serverless) to add, edit, delete, and automatically prioritize verified Pakistani store prices over demo catalog entries.
- **Direct Live Store Search Links**: Generates clean `Brand + Model + Variant` search links across Daraz.pk, PriceOye.pk, Telemart.pk, HomeShopping.pk, and Shophive.com.
- **30-Day Price History & Analytics**: Interactive Chart.js trend chart and recent snapshot table backed by Supabase when connected (or clearly labelled demo history fallback otherwise).
- **Vercel Deployment Ready**: Includes `vercel.json` and `api/index.py` serverless entrypoint with in-memory image handling (no persistent local disk writes required).

---

## Project Structure

```text
best-price-predictor/
├── api/
│   └── index.py                 # Vercel serverless entrypoint
├── app/
│   ├── __init__.py              # Flask create_app() factory & error handlers
│   ├── config.py                # Environment variable configuration
│   ├── adapters/                # Isolated Pakistani platform adapters
│   │   ├── base.py              # BaseStoreAdapter & ProductOffer dataclass
│   │   ├── daraz.py
│   │   ├── priceoye.py
│   │   ├── telemart.py
│   │   ├── homeshopping.py
│   │   ├── shophive.py
│   │   └── registry.py
│   ├── data/
│   │   └── demo_catalog.json    # Clearly labelled simulated demo prices
│   ├── routes/
│   │   ├── main.py              # Homepage route
│   │   └── api.py               # REST endpoints (/api/health, /api/compare, /api/history)
│   ├── services/
│   │   ├── image_validator.py   # Extension, size & Pillow binary validation
│   │   ├── vision_service.py    # Google Gemini API + Demo fallback
│   │   ├── search_service.py    # Orchestrates adapters & ranks best total price
│   │   └── supabase_service.py  # Supabase persistence for products, stores, history
│   ├── static/
│   │   ├── css/styles.css
│   │   ├── js/main.js
│   │   └── img/placeholder-product.svg
│   └── templates/
│       ├── base.html
│       └── index.html
├── supabase/
│   └── schema.sql               # SQL schema for stores, products, price_history
├── tests/                       # Automated unit & API integration tests
├── .env.example
├── .gitignore
├── requirements.txt
├── run.py
└── vercel.json
```

---

## How to Run Locally

### 1. Navigate to the project directory
```bash
cd "best price predictor/best-price-predictor"
```

### 2. Activate the virtual environment
On Windows PowerShell:
```powershell
.\venv\Scripts\Activate.ps1
```
On macOS/Linux:
```bash
source venv/bin/activate
```

### 3. Install dependencies
```bash
pip install -r requirements.txt
```

### 4. Configure environment variables
Copy `.env.example` to `.env`:
```powershell
Copy-Item .env.example .env
```
Edit `.env` to add your optional keys (leave blank to run in Demo Mode):
- `SECRET_KEY`: Random Flask secret key
- `GEMINI_API_KEY`: Your Google Gemini API key (optional; enables live multimodal recognition)
- `SUPABASE_URL` & `SUPABASE_KEY`: Your Supabase project URL and service/anon key (optional; enables price history storage)
- `USE_LIVE_STORE_APIS=false`: Keep `false` unless you have authorized live partner API credentials

### 5. Run the Flask server
```bash
python run.py
```
Open your browser at: `http://127.0.0.1:5000`

---

## Supabase Setup (Optional)

1. Create a project at [supabase.com](https://supabase.com).
2. Open the **SQL Editor** and run the contents of `supabase/schema.sql`.
3. Copy your Project URL and API key into `.env` (`SUPABASE_URL` and `SUPABASE_KEY`).

---

## Running Tests

Run the automated test suite using `unittest`:
```bash
python -m unittest discover -s tests -v
```

---

## Deploying to Vercel

### 1. Push to GitHub
```bash
cd "best price predictor/best-price-predictor"
git init
git add .
git commit -m "Initial Best Price Predictor release"
git branch -M main
git remote add origin https://github.com/<your-username>/<your-repo>.git
git push -u origin main
```
*(Verify `.env`, `venv/`, and `data/*.db` are NOT committed — they are already listed in `.gitignore`.)*

### 2. Import in Vercel
1. Go to [vercel.com/new](https://vercel.com/new) and import your GitHub repository.
2. Vercel auto-detects `vercel.json` and routes all requests to `api/index.py`.
3. Under **Settings → Environment Variables**, add:
   - `SECRET_KEY` (required — generate a strong random string)
   - `GEMINI_API_KEY` (required for live Gemini Vision recognition — **rotate your key first if it was ever shared**)
   - `GEMINI_MODEL` = `gemini-3.5-flash-lite`
   - `USE_LIVE_STORE_APIS` = `false`
   - `MAX_UPLOAD_MB` = `5`
   - `SUPABASE_URL` & `SUPABASE_KEY` *(optional, recommended for permanent cloud storage since Vercel's `/tmp` SQLite file is ephemeral)*
4. Click **Deploy**, then verify `https://<your-app>.vercel.app/api/health`.

---

## Security Practices

- Secret keys (`GEMINI_API_KEY`, `SUPABASE_KEY`, `SECRET_KEY`) are read server-side from environment variables and never exposed to frontend JavaScript.
- Uploaded files are verified in memory for extension, max file size (`5 MB`), and real image binary headers via Pillow before processing.
- External store links use `rel="noopener noreferrer"`.
