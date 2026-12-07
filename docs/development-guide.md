# Local development

Use Python 3.13, Node.js 24, npm and PostgreSQL. From the repository root on Windows, create the backend environment and copy the configuration template into the directory read by Settings.

```powershell
Copy-Item .env.example backend/.env
cd backend
py -3.13 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r requirements.txt
```

Set `DB_HOST`, `DB_PORT`, `DB_NAME`, `DB_USER` and `DB_PASSWORD` in `backend/.env` for a dedicated database accessible to the development role. Clear sample token values. Anonymous GitHub access works within GitHub's public API limits. A server-side `GITHUB_TOKEN` increases the available quota. Set `GEMINI_API_KEY` only when using live AI. `REDIS_URL` enables the optional Redis readiness check. Keep `APP_ENV=development` for a local HTTP development session.

Run the migration and start the API. Start the worker in a second terminal using the same backend Python environment.

```sh
python -m alembic upgrade head
python -m uvicorn app.main:app --reload
```

```sh
python -m app.worker
```

In a third terminal, run the following from `frontend`.

```sh
npm ci
npm run dev
```

Open `http://localhost:5173`. The Vite proxy sends API requests to `http://127.0.0.1:8000`. Optional `VITE_API_BASE_URL` changes the configured backend target. Backend credentials belong exclusively in the backend environment. See the [testing guide](testing-guide.md) for the verification commands and the [deployment guide](deployment-guide.md) for Compose.
