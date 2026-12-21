# CHAINIQ: Supply Chain and Vendor Risk Intelligence

A demo web app for tracking vendors, purchase orders, shipments and delivery risk. It uses synthetic data.

## Features
- Dashboards for vendors and delivery performance
- AI assistant for chat, documents, images and voice input
- Chat history
- Email alerts and Word reports
- Policy library with sample policies

## Tech stack
React, TypeScript, Vite, Recharts, Python, FastAPI, MySQL, Gemini API, Ollama

## Run locally
1. Create a MySQL database and add its settings to `.env`.
2. Add `GEMINI_API_KEY` and, for email, the `SMTP_` settings to `.env`.
3. Backend:
   `pip install -r requirements.txt`
   `python -m uvicorn src.api.main:app --port 8001`
4. Frontend:
   `cd frontend`
   `npm install`
   `npm run dev`
5. Open http://localhost:5173

## Limitations
- Data and policies are samples, not real company records.
- Chat text is sent to Google's Gemini API. File and image analysis runs locally and is slower.
- No user login.

## Screenshots
Add screenshots here.
