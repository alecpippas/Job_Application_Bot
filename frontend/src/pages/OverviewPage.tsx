export function OverviewPage() {
  return (
    <>
      <h2>Operator console</h2>
      <div className="panel">
        <p>
          Local dashboard for profile, discovery, queue, runs, live events, and manual tasks. API calls use the envelope
          from <code>API_CONTRACTS.md</code>; event rows follow <code>EVENT_SCHEMAS.md</code> projections.
        </p>
        <p className="muted">
          Run <code>npm run dev</code> and ensure the FastAPI backend is on <code>http://127.0.0.1:8000</code> (Vite
          proxies <code>/api</code>). Override with <code>VITE_API_BASE</code> if needed.
        </p>
        <p className="muted">
          After resume, status may show <code>queued</code> before the worker picks up the run (Milestone 3 deviation
          D1)—that is expected, not a failure.
        </p>
      </div>
    </>
  );
}
