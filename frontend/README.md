# Job Application Bot — Operator UI

Local React + TypeScript console (Vite). Implements [Milestone 4](../../docs/milestones/MILESTONE_4.md): profile, materials, intent-driven discovery, jobs, queue, runs, SSE / replay events, artifacts, manual tasks.

## Run locally

1. Start the FastAPI backend (default `http://127.0.0.1:8000`).
2. From this directory:

```bash
npm install
npm run dev
```

3. Open the URL Vite prints (usually `http://127.0.0.1:5173`). The dev server proxies `/api` to `http://127.0.0.1:8000`.

To point at a different API origin (no proxy), set `VITE_API_BASE` (e.g. `VITE_API_BASE=http://127.0.0.1:8000`) and open the app accordingly.

## Contracts

The UI only uses published HTTP and event shapes from `docs/contracts/` (see `API_CONTRACTS.md`, `EVENT_SCHEMAS.md`, `ERROR_CODES.md`, `APPLICATION_STATE_MACHINE.md`). Types in `src/api/types.ts` mirror those docs; where the live backend differs, the UI may need small field mapping (called out in-app or in Milestone 4 notes).

## Build

```bash
npm run build
npm run preview
```
