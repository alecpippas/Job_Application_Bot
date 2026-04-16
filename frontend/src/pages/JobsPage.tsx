import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetchJson } from "../api/client";
import type { Job, Paginated, Resume } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

export function JobsPage() {
  const qc = useQueryClient();
  const [q, setQ] = useState("");
  const [minScore, setMinScore] = useState("");

  const { data: resumes } = useQuery({
    queryKey: ["resumes"],
    queryFn: () => apiFetchJson<Paginated<Resume>>("/api/resumes?limit=50"),
  });

  const defaultResumeVersionId = (() => {
    const def = resumes?.items.find((r) => r.is_default);
    const pick = def ?? resumes?.items[0];
    return pick?.latest_version?.id ?? "";
  })();

  const [queueVersion, setQueueVersion] = useState("");

  const inf = useInfiniteQuery({
    queryKey: ["jobs", q, minScore],
    initialPageParam: undefined as string | undefined,
    queryFn: async ({ pageParam }) => {
      const qs = new URLSearchParams({ limit: "40", sort: "score_desc" });
      if (q) qs.set("q", q);
      if (minScore) qs.set("min_score", minScore);
      if (pageParam) qs.set("cursor", pageParam);
      return apiFetchJson<Paginated<Job>>(`/api/jobs?${qs}`);
    },
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });

  const jobs = inf.data?.pages.flatMap((p) => p.items) ?? [];

  const queue = useMutation({
    mutationFn: ({ jobId }: { jobId: string }) => {
      const rv = queueVersion || defaultResumeVersionId;
      return apiFetchJson<{ application_id: string; status: string }>(`/api/jobs/${jobId}/queue`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify(rv ? { resume_version_id: rv } : {}),
      });
    },
    onSuccess: () => qc.invalidateQueries({ queryKey: ["applications"] }),
  });

  if (inf.isLoading) return <p className="muted">Loading jobs…</p>;
  if (inf.error) return <ErrorDisplay error={inf.error} />;

  return (
    <>
      <h2>Jobs</h2>
      <div className="panel">
        <div className="row">
          <label className="field">
            Search
            <input value={q} onChange={(e) => setQ(e.target.value)} placeholder="title / company" />
          </label>
          <label className="field">
            Min score
            <input value={minScore} onChange={(e) => setMinScore(e.target.value)} />
          </label>
          <label className="field">
            Resume version for queue (optional)
            <select value={queueVersion} onChange={(e) => setQueueVersion(e.target.value)}>
              <option value="">Default: {defaultResumeVersionId || "none"}</option>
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
          </label>
          <button type="button" className="btn" onClick={() => inf.refetch()}>
            Refetch
          </button>
        </div>
        <p className="muted">Changing search/score refetches from the first page.</p>
        {queue.isError && <ErrorDisplay error={queue.error} />}
      </div>

      <div className="panel" style={{ overflowX: "auto" }}>
        <table className="data">
          <thead>
            <tr>
              <th>Title</th>
              <th>Company</th>
              <th>Location</th>
              <th>Score</th>
              <th>Queue</th>
            </tr>
          </thead>
          <tbody>
            {jobs.map((j) => (
              <tr key={j.id}>
                <td>
                  <a href={j.canonical_url} target="_blank" rel="noreferrer">
                    {j.title}
                  </a>
                  <div className="muted">{j.id}</div>
                </td>
                <td>{j.company_name}</td>
                <td>
                  {j.location_text}
                  {j.is_remote ? <span className="badge">remote</span> : null}
                </td>
                <td>{j.ranking ? j.ranking.score.toFixed(2) : "—"}</td>
                <td>
                  <button
                    type="button"
                    className="btn btn-primary"
                    disabled={queue.isPending}
                    onClick={() => queue.mutate({ jobId: j.id })}
                  >
                    Queue
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
        {inf.hasNextPage ? (
          <button type="button" className="btn" disabled={inf.isFetchingNextPage} onClick={() => inf.fetchNextPage()}>
            {inf.isFetchingNextPage ? "Loading…" : "Load more"}
          </button>
        ) : null}
      </div>
    </>
  );
}
