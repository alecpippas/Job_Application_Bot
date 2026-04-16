import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetchJson, apiUpload } from "../api/client";
import type { Paginated, Resume } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

export function ResumesPage() {
  const qc = useQueryClient();
  const { data, error, isLoading } = useQuery({
    queryKey: ["resumes"],
    queryFn: () => apiFetchJson<Paginated<Resume>>("/api/resumes?limit=50"),
  });

  const [name, setName] = useState("Primary");
  const [file, setFile] = useState<File | null>(null);
  const [setDefault, setSetDefault] = useState(true);

  const upload = useMutation({
    mutationFn: async () => {
      if (!file) throw new Error("Choose a file");
      const fd = new FormData();
      fd.append("file", file);
      fd.append("resume_name", name);
      fd.append("set_default", String(setDefault));
      await apiUpload("/api/resumes/upload", fd);
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["resumes"] });
      setFile(null);
    },
  });

  const selectVersion = useMutation({
    mutationFn: ({ resumeId, versionId }: { resumeId: string; versionId: string }) =>
      apiFetchJson<{ resume_id: string; is_default: boolean }>(`/api/resumes/${resumeId}/select-version`, {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({ resume_version_id: versionId }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["resumes"] }),
  });

  if (isLoading) return <p className="muted">Loading resumes…</p>;
  if (error) return <ErrorDisplay error={error} />;

  return (
    <>
      <h2>Resumes</h2>
      <div className="panel">
        <h3 style={{ marginTop: 0 }}>Upload</h3>
        {upload.isError && <ErrorDisplay error={upload.error} />}
        {upload.isSuccess && <p className="success-hint">Upload complete.</p>}
        <div className="row" style={{ alignItems: "flex-end" }}>
          <label className="field">
            Resume name
            <input value={name} onChange={(e) => setName(e.target.value)} />
          </label>
          <label className="field">
            File (PDF / DOCX)
            <input type="file" accept=".pdf,.docx,application/pdf" onChange={(e) => setFile(e.target.files?.[0] ?? null)} />
          </label>
          <label className="field" style={{ flexDirection: "row", alignItems: "center" }}>
            <input type="checkbox" checked={setDefault} onChange={(e) => setSetDefault(e.target.checked)} />
            Set default
          </label>
          <button type="button" className="btn btn-primary" disabled={upload.isPending} onClick={() => upload.mutate()}>
            Upload
          </button>
        </div>
      </div>

      <div className="panel">
        <table className="data">
          <thead>
            <tr>
              <th>Name</th>
              <th>Default</th>
              <th>Latest version</th>
              <th>Actions</th>
            </tr>
          </thead>
          <tbody>
            {(data?.items ?? []).map((r) => (
              <tr key={r.id}>
                <td>{r.name}</td>
                <td>{r.is_default ? "yes" : "no"}</td>
                <td>
                  {r.latest_version ? (
                    <>
                      v{r.latest_version.version_number} — {r.latest_version.file_name}
                      <span className="muted"> ({r.latest_version.id})</span>
                    </>
                  ) : (
                    "—"
                  )}
                </td>
                <td>
                  {r.latest_version ? (
                    <button
                      type="button"
                      className="btn"
                      disabled={selectVersion.isPending}
                      onClick={() => selectVersion.mutate({ resumeId: r.id, versionId: r.latest_version!.id })}
                    >
                      Make default version
                    </button>
                  ) : null}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
