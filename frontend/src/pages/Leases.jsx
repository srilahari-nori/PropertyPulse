import { useCallback, useEffect, useMemo, useState } from "react";

import LeaseForm from "../components/LeaseForm";
import useLeases from "../hooks/useLeases";
import api from "../services/api";

const STATUS_BADGE = {
  active: "badge-success",
  expired: "badge-danger",
  terminated: "badge-neutral",
  renewed: "badge-neutral",
};

export default function Leases() {
  const { leases, isLoading, error, createLease, renewLease } = useLeases();
  const [tenants, setTenants] = useState([]);
  const [units, setUnits] = useState([]);
  const [showForm, setShowForm] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);
  const [renewingId, setRenewingId] = useState(null);

  // Fetched once for the create-lease form's dropdowns AND reused below
  // to show friendly names in the lease table — LeaseSerializer's list
  // view (apps/leases/serializers.py) deliberately returns tenant/unit
  // as plain IDs, not nested objects, to keep the list endpoint light;
  // this page resolves those IDs to names locally instead of requesting
  // LeaseDetailSerializer's heavier nested shape for every row.
  const fetchFormOptions = useCallback(async () => {
    const [tenantsResponse, unitsResponse] = await Promise.all([
      api.get("/tenants/tenants/"),
      api.get("/properties/units/"),
    ]);
    setTenants(tenantsResponse.data.results ?? tenantsResponse.data);
    setUnits(unitsResponse.data.results ?? unitsResponse.data);
  }, []);

  useEffect(() => {
    fetchFormOptions();
  }, [fetchFormOptions]);

  const tenantsById = useMemo(() => Object.fromEntries(tenants.map((t) => [t.id, t])), [tenants]);
  const unitsById = useMemo(() => Object.fromEntries(units.map((u) => [u.id, u])), [units]);

  const handleCreate = async (payload) => {
    setIsSubmitting(true);
    try {
      await createLease(payload);
      setShowForm(false);
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleRenew = async (leaseId) => {
    const endDate = window.prompt("New end date for the renewed lease (YYYY-MM-DD):");
    if (!endDate) return;
    setRenewingId(leaseId);
    try {
      await renewLease(leaseId, { end_date: endDate });
    } finally {
      setRenewingId(null);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Leases</h1>
          <p className="page-subtitle">Current and historical lease terms.</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setShowForm((value) => !value)}>
          {showForm ? "Cancel" : "New lease"}
        </button>
      </div>

      {showForm && (
        <div style={{ marginBottom: "var(--space-lg)" }}>
          <LeaseForm tenants={tenants} units={units} onSubmit={handleCreate} isSubmitting={isSubmitting} />
        </div>
      )}

      {isLoading && <p>Loading leases…</p>}
      {error && <p className="form-error">Could not load leases.</p>}

      <div className="card">
        <table>
          <thead>
            <tr>
              <th>Tenant</th>
              <th>Unit</th>
              <th>Term</th>
              <th>Rent</th>
              <th>Status</th>
              <th></th>
            </tr>
          </thead>
          <tbody>
            {leases.map((lease) => (
              <tr key={lease.id}>
                <td>{tenantsById[lease.tenant]?.full_name ?? `Tenant #${lease.tenant}`}</td>
                <td>
                  {unitsById[lease.unit] ? `Unit ${unitsById[lease.unit].unit_number}` : `Unit #${lease.unit}`}
                </td>
                <td className="num">
                  {lease.start_date} – {lease.end_date}
                </td>
                <td className="num">${lease.monthly_rent}</td>
                <td>
                  <span className={`badge ${STATUS_BADGE[lease.status] ?? "badge-neutral"}`}>
                    {lease.status}
                  </span>
                </td>
                <td>
                  {/* Renewal creates a NEW lease row (renewLease hits
                      LeaseViewSet's /renew/ action) — there is
                      deliberately no "edit" control here that would let
                      someone mutate an existing lease's own end_date. */}
                  {lease.status === "active" && (
                    <button
                      type="button"
                      className="btn btn-secondary"
                      onClick={() => handleRenew(lease.id)}
                      disabled={renewingId === lease.id}
                    >
                      {renewingId === lease.id ? "Renewing…" : "Renew"}
                    </button>
                  )}
                </td>
              </tr>
            ))}
          </tbody>
        </table>
      </div>
    </div>
  );
}
