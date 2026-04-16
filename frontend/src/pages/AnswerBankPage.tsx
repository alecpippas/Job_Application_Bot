import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState } from "react";
import { apiFetchJson } from "../api/client";
import type { AnswerBankEntry, Paginated } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

export function AnswerBankPage() {
  const qc = useQueryClient();
  const { data, error, isLoading } = useQuery({
    queryKey: ["answer-bank"],
    queryFn: () => apiFetchJson<Paginated<AnswerBankEntry>>("/api/answer-bank?limit=100"),
  });

  const [editing, setEditing] = useState<AnswerBankEntry | null>(null);
  const [qKey, setQKey] = useState("");
  const [qText, setQText] = useState("");
  const [aText, setAText] = useState("");

  const create = useMutation({
    mutationFn: () =>
      apiFetchJson<AnswerBankEntry>("/api/answer-bank", {
        method: "POST",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question_key: qKey,
          question_text: qText,
          answer_text: aText,
          answer_format: "plain",
          source: "user",
        }),
      }),
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["answer-bank"] });
      setQKey("");
      setQText("");
      setAText("");
    },
  });

  const patch = useMutation({
    mutationFn: () => {
      if (!editing) throw new Error("No row");
      return apiFetchJson<AnswerBankEntry>(`/api/answer-bank/${editing.id}`, {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          question_key: editing.question_key,
          question_text: qText,
          answer_text: aText,
          answer_format: editing.answer_format ?? "plain",
          source: editing.source ?? "user",
          confidence: editing.confidence,
        }),
      });
    },
    onSuccess: () => {
      qc.invalidateQueries({ queryKey: ["answer-bank"] });
      setEditing(null);
    },
  });

  const del = useMutation({
    mutationFn: (id: string) =>
      apiFetchJson<{ deleted: boolean }>(`/api/answer-bank/${id}`, { method: "DELETE" }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["answer-bank"] }),
  });

  if (isLoading) return <p className="muted">Loading answer bank…</p>;
  if (error) return <ErrorDisplay error={error} />;

  return (
    <>
      <h2>Answer bank</h2>
      <div className="panel">
        <h3 style={{ marginTop: 0 }}>{editing ? `Edit ${editing.question_key}` : "New entry"}</h3>
        {(create.isError || patch.isError) && <ErrorDisplay error={create.error || patch.error} />}
        {!editing ? (
          <>
            <label className="field" style={{ width: "100%" }}>
              Question key
              <input value={qKey} onChange={(e) => setQKey(e.target.value)} />
            </label>
            <label className="field" style={{ width: "100%" }}>
              Question text
              <textarea rows={2} value={qText} onChange={(e) => setQText(e.target.value)} />
            </label>
            <label className="field" style={{ width: "100%" }}>
              Answer text
              <textarea rows={4} value={aText} onChange={(e) => setAText(e.target.value)} />
            </label>
            <button type="button" className="btn btn-primary" disabled={create.isPending} onClick={() => create.mutate()}>
              Create
            </button>
          </>
        ) : (
          <>
            <p className="muted">Key: {editing.question_key}</p>
            <label className="field" style={{ width: "100%" }}>
              Question text
              <textarea rows={2} value={qText} onChange={(e) => setQText(e.target.value)} />
            </label>
            <label className="field" style={{ width: "100%" }}>
              Answer text
              <textarea rows={4} value={aText} onChange={(e) => setAText(e.target.value)} />
            </label>
            <div className="row">
              <button type="button" className="btn btn-primary" disabled={patch.isPending} onClick={() => patch.mutate()}>
                Save
              </button>
              <button
                type="button"
                className="btn"
                onClick={() => {
                  setEditing(null);
                  setQText("");
                  setAText("");
                }}
              >
                Cancel
              </button>
            </div>
          </>
        )}
      </div>

      <div className="panel">
        <table className="data">
          <thead>
            <tr>
              <th>Key</th>
              <th>Question</th>
              <th>Answer (preview)</th>
              <th />
            </tr>
          </thead>
          <tbody>
            {(data?.items ?? []).map((a) => (
              <tr key={a.id}>
                <td>{a.question_key}</td>
                <td>{a.question_text.slice(0, 80)}{a.question_text.length > 80 ? "…" : ""}</td>
                <td>{a.answer_text.slice(0, 80)}{a.answer_text.length > 80 ? "…" : ""}</td>
                <td>
                  <button
                    type="button"
                    className="btn"
                    onClick={() => {
                      setEditing(a);
                      setQText(a.question_text);
                      setAText(a.answer_text);
                    }}
                  >
                    Edit
                  </button>{" "}
                  <button type="button" className="btn btn-danger" disabled={del.isPending} onClick={() => del.mutate(a.id)}>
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
