import { useInfiniteQuery, useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useMemo, useState } from "react";
import { Link, useParams } from "react-router-dom";
import { ApiError, apiFetchJson } from "../api/client";
import type {
  ApplicationRun,
  ArtifactMeta,
  ManualTask,
  Paginated,
  RunEventProjection,
} from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";
import { useRunEventStream } from "../hooks/useRunEventStream";

function statusClass(s: string) {
  if (s === "queued") return "queued";
  if (s === "running") return "running";
  if (s === "paused") return "paused";
  if (s === "submitted") return "submitted";
  if (s === "failed") return "failed";
  if (s === "cancelled") return "cancelled";
  return "";
}

function ArtifactButton({ artifactId }: { artifactId: string }) {
  const open = async () => {
    const meta = await apiFetchJson<ArtifactMeta>(`/api/artifacts/${artifactId}`);
    window.open(meta.download_url, "_blank", "noopener,noreferrer");
  };
  return (
    <button type="button" className="btn" style={{ marginRight: "0.35rem" }} onClick={() => void open()}>
      {artifactId.slice(0, 14)}…
    </button>
  );
}

function mergeEvents(replay: RunEventProjection[], live: RunEventProjection[]): RunEventProjection[] {
  const map = new Map<string, RunEventProjection>();
  for (const e of replay) map.set(e.event_id, e);
  for (const e of live) map.set(e.event_id, e);
  return [...map.values()].sort((a, b) => a.occurred_at.localeCompare(b.occurred_at));
}

export function RunDetailPage() {
  const { runId } = useParams<{ runId: string }>();
  const qc = useQueryClient();
  const [resolveNote, setResolveNote] = useState("");
  const [resolutionType, setResolutionType] = useState("operator_ack");

  const runQuery = useQuery({
    queryKey: ["run", runId],
    queryFn: () => apiFetchJson<ApplicationRun>(`/api/application-runs/${runId}`),
    enabled: Boolean(runId),
    refetchInterval: (q) => {
      const s = q.state.data?.status;
      return s === "queued" || s === "running" || s === "paused" ? 3000 : false;
    },
  });

  const tasksQuery = useQuery({
    queryKey: ["manual-tasks", "run", runId],
    queryFn: () =>
      apiFetchJson<Paginated<ManualTask>>(`/api/manual-tasks?run_id=${encodeURIComponent(runId!)}&limit=50`),
    enabled: Boolean(runId),
    refetchInterval: 8000,
  });

  const eventsQuery = useInfiniteQuery({
    queryKey: ["run-events", runId],
    initialPageParam: undefined as string | undefined,
    enabled: Boolean(runId),
    queryFn: async ({ pageParam }) => {
      const qs = new URLSearchParams({ limit: "100" });
      if (pageParam) qs.set("cursor", pageParam);
      return apiFetchJson<Paginated<RunEventProjection>>(`/api/application-runs/${runId}/events?${qs}`);
    },
    getNextPageParam: (last) => last.next_cursor ?? undefined,
  });

  const replayEvents = eventsQuery.data?.pages.flatMap((p) => p.items) ?? [];
  const streamOn = Boolean(runId) && ["queued", "running", "paused"].includes(runQuery.data?.status ?? "");
  const { liveEvents, connected } = useRunEventStream(runId, streamOn);
  const timeline = useMemo(() => mergeEvents(replayEvents, liveEvents), [replayEvents, liveEvents]);

  const pauseMut = useMutation({
    mutationFn: () =>
      apiFetchJson<{ run_id: string; status: string }>(`/api/application-runs/${runId}/pause`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({}),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["run", runId] });
      qc.invalidateQueries({ queryKey: ["runs"] });
    },
  });

  const resumeMut = useMutation({
    mutationFn: () =>
      apiFetchJson<{ run_id: string; status: string }>(`/api/application-runs/${runId}/resume`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ manual_resolution_note: resolveNote || undefined }),
      }),
    onSuccess: () => {
      setResolveNote("");
      qc.invalidateQueries({ queryKey: ["run", runId] });
      qc.invalidateQueries({ queryKey: ["runs"] });
      qc.invalidateQueries({ queryKey: ["manual-tasks", "run", runId] });
    },
  });

  const cancelMut = useMutation({
    mutationFn: () =>
      apiFetchJson<{ run_id: string; status: string }>(`/api/application-runs/${runId}/cancel`, {
        method: "POST",
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["run", runId] });
      qc.invalidateQueries({ queryKey: ["runs"] });
    },
  });

  const resolveTaskMut = useMutation({
    mutationFn: ({ taskId }: { taskId: string }) =>
      apiFetchJson<{ manual_task: ManualTask; run_id: string }>(`/api/manual-tasks/${taskId}/resolve`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          resolution_type: resolutionType,
          note: resolveNote || undefined,
        }),
      }),
    onSuccess: () => {
      setResolveNote("");
      qc.invalidateQueries({ queryKey: ["manual-tasks", "run", runId] });
      qc.invalidateQueries({ queryKey: ["run", runId] });
    },
  });

  if (!runId) return <p className="muted">Missing run id</p>;
  if (runQuery.isLoading) return <p className="muted">Loading run…</p>;
  if (runQuery.error) return <ErrorDisplay error={runQuery.error} />;

  const run = runQuery.data!;

  const resumeBlocked =
    resumeMut.error instanceof ApiError && resumeMut.error.code === "MANUAL_TASKS_UNRESOLVED";

  return (
    <>
      <p>
        <Link to="/runs">← Runs</Link>
      </p>
      <h2>Run {run.id}</h2>

      <div className="panel">
        <p>
          <span className={`badge ${statusClass(run.status)}`}>{run.status}</span>
          {run.status === "queued" && run.pause_reason == null && (
            <span className="muted" style={{ marginLeft: "0.75rem" }}>
              Re-queued runs wait for the worker (normal after resume per D1).
            </span>
          )}
        </p>
        <p className="row">
          <span>
            <strong>Application</strong> <Link to={`/applications/${run.application_id}`}>{run.application_id}</Link>
          </span>
          <span>
            <strong>Job</strong> {run.job_id}
          </span>
          <span>
            <strong>Resume version</strong> {run.resume_version_id}
          </span>
        </p>
        {(run.pause_reason || run.failure_code) && (
          <p className="muted">
            pause_reason: {run.pause_reason ?? "—"} · failure_code: {run.failure_code ?? "—"}
          </p>
        )}
        <p className="muted">
          User-initiated pause may not emit <code>run_paused</code> (D2)—this view polls GET run and shows{" "}
          <code>state_transitioned</code> in the timeline without assuming a fixed payload shape (D3).
        </p>
        <div className="row" style={{ marginTop: "0.75rem" }}>
          <button type="button" className="btn" disabled={pauseMut.isPending || run.status !== "running"} onClick={() => pauseMut.mutate()}>
            Pause
          </button>
          <button
            type="button"
            className="btn btn-primary"
            disabled={resumeMut.isPending || run.status !== "paused"}
            onClick={() => resumeMut.mutate()}
          >
            Resume
          </button>
          <button
            type="button"
            className="btn btn-danger"
            disabled={cancelMut.isPending || ["submitted", "failed", "cancelled"].includes(run.status)}
            onClick={() => cancelMut.mutate()}
          >
            Cancel
          </button>
        </div>
        {(pauseMut.isError || resumeMut.isError || cancelMut.isError) && (
          <ErrorDisplay error={pauseMut.error || resumeMut.error || cancelMut.error} />
        )}
        {resumeBlocked && (
          <p className="error">
            MANUAL_TASKS_UNRESOLVED — resolve open manual tasks below before resuming.
          </p>
        )}
        {resumeMut.isSuccess && run.status === "queued" && (
          <p className="success-hint">Resume accepted; run is queued for the worker again.</p>
        )}
      </div>

      <div className="panel">
        <h3 style={{ marginTop: 0 }}>Manual tasks</h3>
        <p className="muted">
          <code>resolution_type</code> is required by the API; allowed values are not enumerated in{" "}
          <code>API_CONTRACTS.md</code> (contract gap)—use a short label meaningful to your process.
        </p>
        <label className="field">
          resolution_type
          <input value={resolutionType} onChange={(e) => setResolutionType(e.target.value)} />
        </label>
        <label className="field" style={{ width: "100%" }}>
          Note (optional, sent on resume as manual_resolution_note or on resolve as note)
          <textarea rows={2} value={resolveNote} onChange={(e) => setResolveNote(e.target.value)} />
        </label>
        <table className="data">
          <thead>
            <tr>
              <th>Task</th>
              <th>Type</th>
              <th>Status</th>
              <th>Instructions</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(tasksQuery.data?.items ?? []).map((t) => (
              <tr key={t.id}>
                <td>{t.id}</td>
                <td>
                  {t.task_type}
                  <div className="muted">{t.reason_code}</div>
                </td>
                <td>{t.status}</td>
                <td style={{ maxWidth: "280px" }}>{t.instructions}</td>
                <td>
                  {t.status === "open" || t.status === "in_progress" ? (
                    <button
                      type="button"
                      className="btn btn-primary"
                      disabled={resolveTaskMut.isPending}
                      onClick={() => resolveTaskMut.mutate({ taskId: t.id })}
                    >
                      Resolve
                    </button>
                  ) : (
                    <span className="muted">—</span>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>

      <div className="panel">
        <h3 style={{ marginTop: 0 }}>Live events</h3>
        <p className="muted">
          SSE <code>run_event</code> stream: {connected ? "connected" : "connecting / idle"} · Replay uses opaque{" "}
          <code>cursor</code> (load more). <code>llm_decision_made</code> may be absent (D6).
        </p>
        <div className="timeline">
          {timeline.map((ev) => (
            <div key={ev.event_id} className="timeline-row">
              <div>
                <strong>{ev.event_name}</strong>{" "}
                <span className="muted">
                  {ev.occurred_at} · {ev.severity} · {ev.producer}
                </span>
              </div>
              {ev.error_code && <div className="muted">error_code: {ev.error_code}</div>}
              {ev.artifact_ids?.length ? (
                <div style={{ marginTop: "0.25rem" }}>
                  {ev.artifact_ids.map((id) => (
                    <ArtifactButton key={id} artifactId={id} />
                  ))}
                </div>
              ) : null}
              <details>
                <summary className="muted">payload</summary>
                <pre>{JSON.stringify(ev.payload, null, 2)}</pre>
              </details>
            </div>
          ))}
        </div>
        {eventsQuery.hasNextPage ? (
          <button
            type="button"
            className="btn"
            style={{ marginTop: "0.5rem" }}
            disabled={eventsQuery.isFetchingNextPage}
            onClick={() => eventsQuery.fetchNextPage()}
          >
            Load more events
          </button>
        ) : null}
      </div>
    </>
  );
}
