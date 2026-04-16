import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetchJson } from "../api/client";
import type { DiscoveryIntent, DiscoveryRun } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

export function DiscoveryPage() {
  const qc = useQueryClient();
  const [runId, setRunId] = useState<string | null>(null);

  const [mode, setMode] = useState<DiscoveryIntent["mode"]>("full");
  const [strategy, setStrategy] = useState<DiscoveryIntent["resolution_strategy"]>("hybrid");
  const [keywords, setKeywords] = useState("software engineer\npython");
  const [locations, setLocations] = useState("Remote\nSan Francisco");
  const [targets, setTargets] = useState("");
  const [remote, setRemote] = useState<DiscoveryIntent["remote_preference"]>("any");
  const [maxCompanies, setMaxCompanies] = useState("20");
  const [maxPerBoard, setMaxPerBoard] = useState("100");
  const [dryRun, setDryRun] = useState(false);

  const start = useMutation({
    mutationFn: async () => {
      const kw = keywords
        .split(/\n|,/)
        .map((s) => s.trim())
        .filter(Boolean);
      const loc = locations
        .split(/\n|,/)
        .map((s) => s.trim())
        .filter(Boolean);
      const tc = targets
        .split(/\n/)
        .map((line) => line.trim())
        .filter(Boolean)
        .map((line) => {
          const parts = line.split("|").map((p) => p.trim());
          return {
            name: parts[0] || undefined,
            domain: parts[1] || undefined,
            careers_url_hint: parts[2] || undefined,
          };
        });
      const intent: DiscoveryIntent = {
        mode,
        resolution_strategy: strategy,
        keywords: kw,
        locations: loc,
        target_companies: tc,
        remote_preference: remote,
        max_companies: Number(maxCompanies) || 20,
        max_jobs_per_board: Number(maxPerBoard) || 100,
      };
      const res = await apiFetchJson<{ discovery_run_id: string; status: string }>("/api/discovery-runs", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ intent, dry_run: dryRun }),
      });
      return res.discovery_run_id;
    },
    onSuccess: (id) => {
      setRunId(id);
      qc.invalidateQueries({ queryKey: ["discovery-run", id] });
    },
  });

  const progress = useQuery({
    queryKey: ["discovery-run", runId],
    queryFn: () => apiFetchJson<DiscoveryRun>(`/api/discovery-runs/${runId}`),
    enabled: Boolean(runId),
    refetchInterval: (q) => {
      const s = q.state.data?.status;
      return s && s !== "completed" && s !== "failed" ? 2000 : false;
    },
  });

  return (
    <>
      <h2>Discovery</h2>
      <div className="panel">
        <p className="muted">
          POST <code>/api/discovery-runs</code> with an <code>intent</code> object per <code>API_CONTRACTS.md</code>.
          Target companies optional field uses lines of <code>name|domain|careers_url_hint</code>.
        </p>
        {start.isError && <ErrorDisplay error={start.error} />}
        <div className="row">
          <label className="field">
            Mode
            <select value={mode} onChange={(e) => setMode(e.target.value as DiscoveryIntent["mode"])}>
              <option value="full">full</option>
              <option value="incremental">incremental</option>
            </select>
          </label>
          <label className="field">
            Resolution strategy
            <select
              value={strategy}
              onChange={(e) => setStrategy(e.target.value as DiscoveryIntent["resolution_strategy"])}
            >
              <option value="hybrid">hybrid</option>
              <option value="search_only">search_only</option>
              <option value="static_seeds_only">static_seeds_only</option>
            </select>
          </label>
          <label className="field">
            Remote (intent)
            <select
              value={remote}
              onChange={(e) => setRemote(e.target.value as DiscoveryIntent["remote_preference"])}
            >
              <option value="any">any</option>
              <option value="remote">remote</option>
              <option value="onsite">onsite</option>
            </select>
          </label>
        </div>
        <label className="field" style={{ width: "100%" }}>
          Keywords (newline or comma)
          <textarea rows={3} value={keywords} onChange={(e) => setKeywords(e.target.value)} />
        </label>
        <label className="field" style={{ width: "100%" }}>
          Locations
          <textarea rows={2} value={locations} onChange={(e) => setLocations(e.target.value)} />
        </label>
        <label className="field" style={{ width: "100%" }}>
          Target companies (optional, one per line: name|domain|careers_url)
          <textarea rows={3} value={targets} onChange={(e) => setTargets(e.target.value)} />
        </label>
        <div className="row">
          <label className="field">
            max_companies
            <input value={maxCompanies} onChange={(e) => setMaxCompanies(e.target.value)} />
          </label>
          <label className="field">
            max_jobs_per_board
            <input value={maxPerBoard} onChange={(e) => setMaxPerBoard(e.target.value)} />
          </label>
          <label className="field" style={{ flexDirection: "row", alignItems: "center" }}>
            <input type="checkbox" checked={dryRun} onChange={(e) => setDryRun(e.target.checked)} />
            dry_run
          </label>
        </div>
        <button type="button" className="btn btn-primary" disabled={start.isPending} onClick={() => start.mutate()}>
          Start discovery run
        </button>
      </div>

      {runId && (
        <div className="panel">
          <h3 style={{ marginTop: 0 }}>Run {runId}</h3>
          {progress.isError && <ErrorDisplay error={progress.error} />}
          {progress.data && (
            <>
              <p>
                <span className={`badge ${progress.data.status}`}>{progress.data.status}</span> phase{" "}
                <code>{progress.data.phase}</code>
                {progress.data.sub_phase ? (
                  <>
                    {" "}
                    / <code>{progress.data.sub_phase}</code>
                  </>
                ) : null}
              </p>
              <p className="muted">
                Companies: {progress.data.companies_resolved}/{progress.data.companies_targeted} · Boards:{" "}
                {progress.data.boards_resolved} · Jobs created: {progress.data.jobs_created} · seen:{" "}
                {progress.data.jobs_seen}
              </p>
              {progress.data.error_code && <p className="error">{progress.data.error_code}</p>}
              {progress.data.intent_summary && (
                <details>
                  <summary>Intent summary (redacted)</summary>
                  <pre style={{ fontSize: "0.75rem", overflow: "auto" }}>
                    {JSON.stringify(progress.data.intent_summary, null, 2)}
                  </pre>
                </details>
              )}
            </>
          )}
        </div>
      )}
    </>
  );
}
