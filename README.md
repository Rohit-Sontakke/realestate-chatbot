# Realestate Chatbot — Mini Real Estate Analysis (React + Django)

**Mini real-estate analysis chatbot** — React frontend + Django (DRF) backend.  
Upload an Excel containing localities data, ask queries like **"Analyze Wakad"** or **"Compare Aundh and Wakad"** and get:

- A short natural-language summary (mocked or via OpenAI if enabled)  
- Chart JSON suitable for Chart.js (price/demand trends per year)  
- Filtered data table extracted from the Excel file

---

## Demo (local)
1. Start backend:
```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
python manage.py migrate
python manage.py runserver

## 🔗 Project Directories

- [Frontend (React App)](./frontend)
- [Backend (Django API)](./backend)

