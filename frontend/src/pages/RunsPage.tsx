import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiFetchJson } from "../api/client";
import type { ApplicationRun, Paginated } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

function statusClass(s: string) {
  if (s === "queued") return "queued";
  if (s === "running") return "running";
  if (s === "paused") return "paused";
  if (s === "submitted") return "submitted";
  if (s === "failed") return "failed";
  if (s === "cancelled") return "cancelled";
  return "";
}

export function RunsPage() {
  const { data, error, isLoading } = useQuery({
    queryKey: ["runs"],
    queryFn: () => apiFetchJson<Paginated<ApplicationRun>>("/api/application-runs?limit=100"),
  });

  if (isLoading) return <p className="muted">Loading runs…</p>;
  if (error) return <ErrorDisplay error={error} />;

  return (
    <>
      <h2>Application runs</h2>
      <div className="panel" style={{ overflowX: "auto" }}>
        <table className="data">
          <thead>
            <tr>
              <th>Run</th>
              <th>Status</th>
              <th>Job</th>
              <th>Pause / failure</th>
              <th>Updated</th>
            </tr>
          </thead>
          <tbody>
            {(data?.items ?? []).map((r) => (
              <tr key={r.id}>
                <td>
                  <Link to={`/runs/${r.id}`}>{r.id}</Link>
                </td>
                <td>
                  <span className={`badge ${statusClass(r.status)}`}>{r.status}</span>
                </td>
                <td>{r.job_id}</td>
                <td className="muted">
                  {r.pause_reason ?? r.failure_code ?? "—"}
                </td>
                <td className="muted">{r.updated_at}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
