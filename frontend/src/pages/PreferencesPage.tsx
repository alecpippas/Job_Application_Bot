import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useEffect } from "react";
import { apiFetchJson } from "../api/client";
import type { JobPreference } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

function linesToList(s: string): string[] {
  return s
    .split(/\n|,/)
    .map((x) => x.trim())
    .filter(Boolean);
}

/** Backend accepts these enums for PATCH /api/job-preferences (may differ from discovery intent remote_preference). */
const REMOTE_JOB_PREF = ["any", "remote_only", "onsite_only"] as const;

export function PreferencesPage() {
  const qc = useQueryClient();
  const { data, error, isLoading } = useQuery({
    queryKey: ["job-preferences"],
    queryFn: () => apiFetchJson<JobPreference>("/api/job-preferences"),
  });

  const [titles, setTitles] = useState("");
  const [locs, setLocs] = useState("");
  const [remote, setRemote] = useState<string>("any");
  const [emp, setEmp] = useState("");
  const [salaryMin, setSalaryMin] = useState("");
  const [currency, setCurrency] = useState("");
  const [inc, setInc] = useState("");
  const [exc, setExc] = useState("");

  useEffect(() => {
    if (!data) return;
    setTitles(data.preferred_titles.join("\n"));
    setLocs(data.preferred_locations.join("\n"));
    setRemote(data.remote_preference || "any");
    setEmp(data.employment_types.join("\n"));
    setSalaryMin(data.salary_min != null ? String(data.salary_min) : "");
    setCurrency(data.salary_currency ?? "");
    setInc(data.include_keywords.join("\n"));
    setExc(data.exclude_keywords.join("\n"));
  }, [data]);

  const save = useMutation({
    mutationFn: () =>
      apiFetchJson<JobPreference>("/api/job-preferences", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          preferred_titles: linesToList(titles),
          preferred_locations: linesToList(locs),
          remote_preference: remote,
          employment_types: linesToList(emp),
          salary_min: salaryMin === "" ? undefined : Number(salaryMin),
          salary_currency: currency || undefined,
          include_keywords: linesToList(inc),
          exclude_keywords: linesToList(exc),
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["job-preferences"] }),
  });

  if (isLoading) return <p className="muted">Loading preferences…</p>;
  if (error) return <ErrorDisplay error={error} />;

  return (
    <>
      <h2>Job preferences</h2>
      {save.isError && <ErrorDisplay error={save.error} />}
      {save.isSuccess && <p className="success-hint">Saved.</p>}
      <div className="panel">
        <p className="muted">
          <code>remote_preference</code> for this resource uses backend values{" "}
          <code>any | remote_only | onsite_only</code>. Discovery intent uses <code>any | remote | onsite</code> per{" "}
          <code>API_CONTRACTS.md</code>—treat as separate enums.
        </p>
        <label className="field" style={{ width: "100%" }}>
          Preferred titles (comma or newline separated)
          <textarea rows={3} value={titles} onChange={(e) => setTitles(e.target.value)} />
        </label>
        <label className="field" style={{ width: "100%" }}>
          Preferred locations
          <textarea rows={2} value={locs} onChange={(e) => setLocs(e.target.value)} />
        </label>
        <label className="field">
          Remote preference
          <select value={remote} onChange={(e) => setRemote(e.target.value)}>
            {REMOTE_JOB_PREF.map((v) => (
              <option key={v} value={v}>
                {v}
              </option>
            ))}
          </select>
        </label>
        <label className="field" style={{ width: "100%" }}>
          Employment types
          <textarea rows={2} value={emp} onChange={(e) => setEmp(e.target.value)} />
        </label>
        <div className="row">
          <label className="field">
            Salary min
            <input value={salaryMin} onChange={(e) => setSalaryMin(e.target.value)} />
          </label>
          <label className="field">
            Currency
            <input value={currency} onChange={(e) => setCurrency(e.target.value)} placeholder="USD" />
          </label>
        </div>
        <label className="field" style={{ width: "100%" }}>
          Include keywords
          <textarea rows={2} value={inc} onChange={(e) => setInc(e.target.value)} />
        </label>
        <label className="field" style={{ width: "100%" }}>
          Exclude keywords
          <textarea rows={2} value={exc} onChange={(e) => setExc(e.target.value)} />
        </label>
        <button type="button" className="btn btn-primary" onClick={() => save.mutate()} disabled={save.isPending}>
          Save preferences
        </button>
      </div>
    </>
  );
}
