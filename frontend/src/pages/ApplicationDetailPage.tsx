import { useQuery } from "@tanstack/react-query";
import { Link, useParams } from "react-router-dom";
import { apiFetchJson } from "../api/client";
import type { Application } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

export function ApplicationDetailPage() {
  const { applicationId } = useParams<{ applicationId: string }>();
  const { data, error, isLoading } = useQuery({
    queryKey: ["application", applicationId],
    queryFn: () => apiFetchJson<Application>(`/api/applications/${applicationId}`),
    enabled: Boolean(applicationId),
  });

  if (!applicationId) return <p className="muted">Missing id</p>;
  if (isLoading) return <p className="muted">Loading…</p>;
  if (error) return <ErrorDisplay error={error} />;
  if (!data) return null;

  return (
    <>
      <h2>Application</h2>
      <div className="panel">
        <p>
          <strong>ID</strong> {data.id}
        </p>
        <p>
          <strong>Job</strong> {data.job_id}
        </p>
        <p>
          <strong>Status</strong> <span className="badge">{data.status}</span>
        </p>
        <p>
          <strong>Resume version</strong> {data.selected_resume_version_id ?? "—"}
        </p>
        <p>
          <strong>Last run</strong>{" "}
          {data.last_run_id ? (
            <Link to={`/runs/${data.last_run_id}`}>{data.last_run_id}</Link>
          ) : (
            "—"
          )}
        </p>
        {data.latest_run && (
          <p className="muted">
            Latest run summary: {data.latest_run.status} @ {data.latest_run.updated_at}
          </p>
        )}
      </div>
      <Link to="/applications">← Applications</Link>
    </>
  );
}
