import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetchJson } from "../api/client";
import type { CoverLetter, Paginated } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

export function CoverLettersPage() {
  const qc = useQueryClient();
  const { data, error, isLoading } = useQuery({
    queryKey: ["cover-letters"],
    queryFn: () => apiFetchJson<Paginated<CoverLetter>>("/api/cover-letters?limit=50"),
  });

  const [title, setTitle] = useState("");
  const [body, setBody] = useState("");
  const [roleHint, setRoleHint] = useState("");
  const [coHint, setCoHint] = useState("");
  const [editingId, setEditingId] = useState<string | null>(null);

  const create = useMutation({
    mutationFn: () =>
      apiFetchJson<CoverLetter>("/api/cover-letters", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          body_markdown: body,
          target_role_hint: roleHint || undefined,
          target_company_hint: coHint || undefined,
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["cover-letters"] });
      setTitle("");
      setBody("");
      setRoleHint("");
      setCoHint("");
    },
  });

  const saveEdit = useMutation({
    mutationFn: () => {
      if (!editingId) throw new Error("missing id");
      return apiFetchJson<CoverLetter>(`/api/cover-letters/${editingId}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          title,
          body_markdown: body,
          target_role_hint: roleHint || undefined,
          target_company_hint: coHint || undefined,
        }),
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["cover-letters"] });
      setEditingId(null);
      setTitle("");
      setBody("");
      setRoleHint("");
      setCoHint("");
    },
  });

  const del = useMutation({
    mutationFn: (id: string) =>
      apiFetchJson<{ deleted: boolean }>(`/api/cover-letters/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["cover-letters"] }),
  });

  if (isLoading) return <p className="muted">Loading cover letters…</p>;
  if (error) return <ErrorDisplay error={error} />;

  return (
    <>
      <h2>Cover letters</h2>
      <div className="panel">
        <h3 style={{ marginTop: 0 }}>{editingId ? "Edit cover letter" : "Create cover letter"}</h3>
        {(create.isError || saveEdit.isError) && <ErrorDisplay error={create.error || saveEdit.error} />}
        <label className="field" style={{ width: "100%" }}>
          Title
          <input value={title} onChange={(e) => setTitle(e.target.value)} />
        </label>
        <label className="field" style={{ width: "100%" }}>
          Body (markdown)
          <textarea rows={8} value={body} onChange={(e) => setBody(e.target.value)} />
        </label>
        <div className="row">
          <label className="field">
            Role hint
            <input value={roleHint} onChange={(e) => setRoleHint(e.target.value)} />
          </label>
          <label className="field">
            Company hint
            <input value={coHint} onChange={(e) => setCoHint(e.target.value)} />
          </label>
        </div>
        {editingId ? (
          <button type="button" className="btn btn-primary" disabled={saveEdit.isPending} onClick={() => saveEdit.mutate()}>
            Save
          </button>
        ) : (
          <button type="button" className="btn btn-primary" disabled={create.isPending} onClick={() => create.mutate()}>
            Create
          </button>
        )}{" "}
        {editingId ? (
          <button
            type="button"
            className="btn"
            onClick={() => {
              setEditingId(null);
              setTitle("");
              setBody("");
              setRoleHint("");
              setCoHint("");
            }}
          >
            Cancel edit
          </button>
        ) : null}
      </div>

      <div className="panel">
        <table className="data">
          <thead>
            <tr>
              <th>Title</th>
              <th>Hints</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(data?.items ?? []).map((c) => (
              <tr key={c.id}>
                <td>{c.title}</td>
                <td className="muted">
                  {c.target_role_hint || "—"} / {c.target_company_hint || "—"}
                </td>
                <td>
                  <button
                    type="button"
                    className="btn"
                    onClick={() => {
                      setEditingId(c.id);
                      setTitle(c.title);
                      setBody(c.body_markdown);
                      setRoleHint(c.target_role_hint ?? "");
                      setCoHint(c.target_company_hint ?? "");
                    }}
                  >
                    Edit
                  </button>{" "}
                  <button type="button" className="btn btn-danger" disabled={del.isPending} onClick={() => del.mutate(c.id)}>
                    Archive
                  </button>
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
