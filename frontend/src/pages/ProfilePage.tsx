import { useMutation, useQuery, useQueryClient } from "@tanstack/react-query";
import { useState, useEffect } from "react";
import { apiFetchJson } from "../api/client";
import type { Paginated, PortalAccountMeta, Profile } from "../api/types";
import { ErrorDisplay } from "../components/ErrorDisplay";

export function ProfilePage() {
  const qc = useQueryClient();
  const { data, error, isLoading } = useQuery({
    queryKey: ["profile"],
    queryFn: () => apiFetchJson<Profile>("/api/profile"),
  });

  const { data: portals } = useQuery({
    queryKey: ["portal-accounts-meta"],
    queryFn: () => apiFetchJson<Paginated<PortalAccountMeta>>("/api/portal-accounts/meta?limit=50"),
  });

  const [form, setForm] = useState({
    full_name: "",
    email: "",
    phone: "",
    location_city: "",
    location_region: "",
    location_country: "",
    linkedin_url: "",
    portfolio_url: "",
    work_authorization: "",
    requires_sponsorship: false,
  });

  useEffect(() => {
    if (!data) return;
    setForm({
      full_name: data.full_name ?? "",
      email: data.email ?? "",
      phone: data.phone ?? "",
      location_city: data.location?.city ?? "",
      location_region: data.location?.region ?? "",
      location_country: data.location?.country ?? "",
      linkedin_url: data.linkedin_url ?? "",
      portfolio_url: data.portfolio_url ?? "",
      work_authorization: data.work_authorization ?? "",
      requires_sponsorship: Boolean(data.requires_sponsorship),
    });
  }, [data]);

  const save = useMutation({
    mutationFn: () =>
      apiFetchJson<Profile>("/api/profile", {
        method: "PATCH",
        headers: { "Content-Type": "application/json" },
        body: JSON.stringify({
          full_name: form.full_name || undefined,
          email: form.email || undefined,
          phone: form.phone || undefined,
          location_city: form.location_city || undefined,
          location_region: form.location_region || undefined,
          location_country: form.location_country || undefined,
          linkedin_url: form.linkedin_url || undefined,
          portfolio_url: form.portfolio_url || undefined,
          work_authorization: form.work_authorization || undefined,
          requires_sponsorship: form.requires_sponsorship,
        }),
      }),
    onSuccess: () => qc.invalidateQueries({ queryKey: ["profile"] }),
  });

  if (isLoading) return <p className="muted">Loading profile…</p>;
  if (error) return <ErrorDisplay error={error} />;

  return (
    <>
      <h2>Profile</h2>
      {save.isError && <ErrorDisplay error={save.error} />}
      {save.isSuccess && <p className="success-hint">Saved.</p>}
      <div className="panel">
        <div className="row" style={{ flexDirection: "column", alignItems: "stretch" }}>
          <label className="field">
            Full name
            <input value={form.full_name} onChange={(e) => setForm((f) => ({ ...f, full_name: e.target.value }))} />
          </label>
          <label className="field">
            Email
            <input value={form.email} onChange={(e) => setForm((f) => ({ ...f, email: e.target.value }))} />
          </label>
          <label className="field">
            Phone
            <input value={form.phone} onChange={(e) => setForm((f) => ({ ...f, phone: e.target.value }))} />
          </label>
          <label className="field">
            Location city
            <input
              value={form.location_city}
              onChange={(e) => setForm((f) => ({ ...f, location_city: e.target.value }))}
            />
          </label>
          <label className="field">
            Location region
            <input
              value={form.location_region}
              onChange={(e) => setForm((f) => ({ ...f, location_region: e.target.value }))}
            />
          </label>
          <label className="field">
            Location country
            <input
              value={form.location_country}
              onChange={(e) => setForm((f) => ({ ...f, location_country: e.target.value }))}
            />
          </label>
          <label className="field">
            LinkedIn URL
            <input
              value={form.linkedin_url}
              onChange={(e) => setForm((f) => ({ ...f, linkedin_url: e.target.value }))}
            />
          </label>
          <label className="field">
            Portfolio URL
            <input
              value={form.portfolio_url}
              onChange={(e) => setForm((f) => ({ ...f, portfolio_url: e.target.value }))}
            />
          </label>
          <label className="field">
            Work authorization
            <input
              value={form.work_authorization}
              onChange={(e) => setForm((f) => ({ ...f, work_authorization: e.target.value }))}
            />
          </label>
          <label className="field" style={{ flexDirection: "row", alignItems: "center", gap: "0.5rem" }}>
            <input
              type="checkbox"
              checked={form.requires_sponsorship}
              onChange={(e) => setForm((f) => ({ ...f, requires_sponsorship: e.target.checked }))}
            />
            Requires sponsorship
          </label>
        </div>
        <p className="muted" style={{ marginTop: "0.75rem" }}>
          PATCH uses <code>location_city</code>, <code>location_region</code>, <code>location_country</code> (serialized
          names per backend); GET returns nested <code>location</code> per API resource shape.
        </p>
        <button type="button" className="btn btn-primary" onClick={() => save.mutate()} disabled={save.isPending}>
          Save profile
        </button>
      </div>

      <h3>Portal accounts (metadata)</h3>
      <div className="panel">
        <p className="muted">Non-secret portal metadata from local config. Credentials stay in local files only.</p>
        <table className="data">
          <thead>
            <tr>
              <th>Portal</th>
              <th>Label</th>
              <th>Login hint</th>
              <th>Session</th>
            </tr>
          </thead>
          <tbody>
            {(portals?.items ?? []).map((p) => (
              <tr key={p.id}>
                <td>{p.portal_key}</td>
                <td>{p.account_label}</td>
                <td>{p.login_identifier_hint}</td>
                <td>{p.session_status}</td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </>
  );
}
