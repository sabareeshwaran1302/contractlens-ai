# Setup

1. Create a virtualenv in `backend/`.
2. Install `backend/requirements.txt`.
3. Copy `backend/.env.example` to `backend/.env`.
4. Set `DEMO_MODE=1`.
5. Run `python -m uvicorn app.main:app --host 127.0.0.1 --port 8000` from `backend/`.
6. In `frontend/`, run `npm install` then `npm run dev`.
