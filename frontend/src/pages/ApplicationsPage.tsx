import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { Link } from "react-router-dom";
import { useState } from "react";
import { apiFetchJson } from "../api/client";
import type { Application, Paginated, Resume } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

export function ApplicationsPage() {
  const qc = useQueryClient();
  const { data, error, isLoading } = useQuery({
    queryKey: ["applications"],
    queryFn: () => apiFetchJson<Paginated<Application>>("/api/applications?limit=100"),
  });

  const { data: resumes } = useQuery({
    queryKey: ["resumes"],
    queryFn: () => apiFetchJson<Paginated<Resume>>("/api/resumes?limit=50"),
  });

  const [versions, setVersions] = useState<Record<string, string>>({});

  const defaultRv = (() => {
    const def = resumes?.items.find((r) => r.is_default);
    const pick = def ?? resumes?.items[0];
    return pick?.latest_version?.id ?? "";
  })();

  const startRun = useMutation({
    mutationFn: ({ applicationId, resumeVersionId }: { applicationId: string; resumeVersionId: string }) =>
      apiFetchJson<{ run_id: string; application_id: string; status: string }>("/api/application-runs/start", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ application_id: applicationId, resume_version_id: resumeVersionId }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["applications"] });
      qc.invalidateQueries({ queryKey: ["runs"] });
    },
  });

  if (isLoading) return <p className="muted">Loading applications…</p>;
  if (error) return <ErrorDisplay error={error} />;

  return (
    <>
      <h2>Applications</h2>
      <p className="muted">
        Queue jobs from the Jobs screen, then start a run with a <code>resume_version_id</code>. Start response uses HTTP
        202; <code>status</code> may reflect application row state—confirm run rows on the Runs page.
      </p>
      {startRun.isError && <ErrorDisplay error={startRun.error} />}
      <div className="panel" style={{ overflowX: "auto" }}>
        <table className="data">
          <thead>
            <tr>
              <th>Application</th>
              <th>Job</th>
              <th>Status</th>
              <th>Last run</th>
              <th>Start run</th>
            </tr>
          </thead>
          <tbody>
            {(data?.items ?? []).map((a) => {
              const rv = versions[a.id] ?? defaultRv;
              return (
                <tr key={a.id}>
                  <td>
                    <Link to={`/applications/${a.id}`}>{a.id}</Link>
                  </td>
                  <td>{a.job_id}</td>
                  <td>
                    <span className="badge">{a.status}</span>
                  </td>
                  <td>
                    {a.last_run_id ? (
                      <Link to={`/runs/${a.last_run_id}`}>{a.last_run_id}</Link>
                    ) : (
                      <span className="muted">—</span>
                    )}
                  </td>
                  <td>
                    {a.status === "queued" ? (
                      <div className="row">
                        <select value={rv} onChange={(e) => setVersions((m) => ({ ...m, [a.id]: e.target.value }))}>
                          <option value="">Pick resume version…</option>
                          {(resumes?.items ?? []).flatMap((r) =>
                            r.latest_version
                              ? [
                                  <option key={r.latest_version.id} value={r.latest_version.id}>
                                    {r.name} v{r.latest_version.version_number}
                                  </option>,
                                ]
                              : [],
                          )}
                        </select>
                        <button
                          type="button"
                          className="btn btn-primary"
                          disabled={startRun.isPending || !rv}
                          onClick={() => startRun.mutate({ applicationId: a.id, resumeVersionId: rv })}
                        >
                          Start
                        </button>
                      </div>
                    ) : (
                      <span className="muted">Not queued</span>
                    )}
                  </td>
                </tr>
              );
            })}
          </tbody>
        </table>
      </div>
    </>
  );
}
