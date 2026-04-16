import { useQuery } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { apiFetchJson } from "../api/client";
import type { ManualTask, Paginated } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

export function ManualTasksPage() {
  const { data, error, isLoading } = useQuery({
    queryKey: ["manual-tasks", "all"],
    queryFn: () => apiFetchJson<Paginated<ManualTask>>("/api/manual-tasks?limit=100"),
  });

  if (isLoading) return <p className="muted">Loading manual tasks…</p>;
  if (error) return <ErrorDisplay error={error} />;

  return (
    <>
      <h2>Manual tasks</h2>
      <p className="muted">Open tasks block resume until resolved (see run detail).</p>
      <div className="panel" style={{ overflowX: "auto" }}>
        <table className="data">
          <thead>
            <tr>
              <th>Task</th>
              <th>Run</th>
              <th>Type</th>
              <th>Status</th>
              <th>Instructions</th>
            </tr>
          </thead>
          <tbody>
            {(data?.items ?? []).map((t) => (
              <tr key={t.id}>
                <td>{t.id}</td>
                <td>
                  <Link to={`/runs/${t.run_id}`}>{t.run_id}</Link>
                </td>
                <td>
                  {t.task_type}
                  <div className="muted">{t.reason_code}</div>
                </td>
                <td>{t.status}</td>
                <td style={{ maxWidth: "360px" }}>{t.instructions}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
