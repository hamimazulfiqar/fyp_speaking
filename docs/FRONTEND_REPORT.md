# Frontend Investigation Report

## Frontend facts
- Git branch: `speaking` | Dev server: `http://localhost:5173` (`npm run dev`, Vite 8.2.2, no proxy)
- Dependencies: React 19.2.8, React Router DOM 7.18.3, FlexLayout-React 0.10.6

## Routes
- `/` (HomePage), `/auth` (AuthPage), `/listening` (ListeningPage), `/listening/test/:testId` (ListeningTestPage)
- `/reading` (ReadingPage), `/reading/test` (ReadingTestPage), `/writing` (WritingPage), `/writing/test` (WritingTestPage)
- `/speaking` (SpeakingPage), `/speaking/test` (SpeakingTestPage)

## Speaking page today
- Rendered component: `SpeakingPage` (`src/pages/Speaking/SpeakingPage.jsx`) & `SpeakingTestPage` (`src/pages/Speaking/SpeakingTestPage.jsx`).
- Status: Pure placeholder. `SpeakingPage` wraps `ModuleLandingPage` (title, description, "Click here" link to `/speaking/test`).
- `SpeakingTestPage` wraps `ModuleTestPage` with empty dummy FlexLayout panels. Zero API calls or dynamic state.

## API-call mismatches
1. Base URL & Env: `auth.js` uses `VITE_API_BASE_URL` (`http://127.0.0.1:8000/api`); `listeningApi.js` uses `VITE_ROOT_API_URL` (`http://localhost:8000`).
2. Cookies: Backend uses `httpOnly` cookies; frontend `fetch` omits `credentials: 'include'` and relies on `localStorage` JWTs.
3. Signup fields: Backend requires `email`, `password`, `confirm_password`, `full_name`. `auth.js` only sends `{ email, password }`.
4. Error handling: `auth.js` only inspects `data.detail`, ignoring field validation dicts, and parses JSON before `response.ok`.

## Layout and style pattern
- Shell: `Navbar` (`src/components/Navbar/Navbar.jsx`), `app-shell` container, BEM CSS classes (`.practice__*`, `.listening-page__*`).
- Theme: `src/styles/base.css` CSS variables (`--color-surface`, `--color-accent`, etc.).
- Listening pattern: API module in `lib/`, `useEffect` with cancel flag, pill filter bar, card lists, interactive question groups.

## Root gateway status
- Branch: `master` (clean, also has local branch `speaking_module`).
- Speaking status: Missing. No `/api/speaking` route, no `SpeakingGatewayAPIView`, no `SPEAKING_SERVICE_URL`, no throttle scope.

## Speaking service status
- `config/settings.py` configured; `speaking/urls.py` active with `health/`, `sessions/`, detail, `answers/`, `finish/`.

## What blocks seeing Speaking running
1. Gateway route missing: `fyp_root` does not proxy `/api/speaking/...` to port 8002.
2. Frontend Speaking UI is static placeholder: no test list, session initialization, or answer recording.
3. Auth cookie/signup mismatches: cookie credentials not passed; signup payload missing required backend fields.

## HOW TO RUN EVERYTHING
- Root (port 8000):
  `cd F:\fyp_ielts\FYP_code\fyp_root`
  `venv\Scripts\activate`
  `python manage.py runserver`
- Speaking (port 8002):
  `cd F:\fyp_ielts\FYP_code\speaking`
  `.\venv\Scripts\Activate.ps1`
  `python manage.py runserver 8002`
- Frontend (port 5173):
  `cd F:\fyp_ielts\FYP_code\fyp_frontend`
  `npm run dev`
- URL: `http://localhost:5173/speaking`
- Ready to start today: All three can be started today (Speaking service runs independently on 8002; Root and Frontend run without crashing, but gateway forwarding to Speaking and Speaking interactive UI are not yet wired up).

