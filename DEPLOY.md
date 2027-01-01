# Live deploy (Vercel)

One URL serves both the web UI and the API (`api/index.py` mounts `backend/web`, the built frontend).

* Vercel config: `vercel.json`, Python packages: `requirements.txt`.
* Data (database, generated projects) lives in `/tmp` on Vercel and resets when the server restarts or redeploys.
  Download the ZIP of anything you want to keep.
* Not available on Vercel: the **Run** tab (starting generated apps) and the Unsloth AI (it runs on a local machine).
  Studio, Preview, Generate, Refine, Code view and ZIP download work.
* After changing anything in `frontend/src`, rebuild the UI before pushing:
  `cd frontend && npm install && npx vite build --outDir ../backend/web --emptyOutDir`

Local use is unchanged: `start-backend.bat` + `start-frontend.bat`.
