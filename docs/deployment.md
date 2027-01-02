# Deployment

## Render
1. Create a Web Service from this repo.
2. Build: `cd frontend && npm install && npm run build && cd ../backend && pip install -r requirements.txt`
3. Start: `cd backend && python -m uvicorn app.main:app --host 0.0.0.0 --port $PORT`
4. Set env var `DEMO_MODE=1`.

## Local
Run backend on 127.0.0.1:8000 and frontend on 127.0.0.1:5173.
