import { useState } from "react";

const initialState = {
  tenant: "",
  unit: "",
  start_date: "",
  end_date: "",
  monthly_rent: "",
  security_deposit: "0",
};

/**
 * Creates a new lease. Renewing an EXISTING lease is a deliberately
 * separate flow (see pages/Leases.jsx's renew action, hooks/useLeases.js's
 * renewLease) that hits LeaseViewSet's /renew/ action rather than this
 * form — that's what makes "historical lease records are preserved on
 * renewal" hold on the frontend too: there's no path in this UI that lets
 * someone edit an existing lease's end_date directly.
 *
 * tenants/units are passed in as props rather than fetched here, keeping
 * this a plain controlled form with no data-fetching of its own — the
 * parent page owns that.
 */
export default function LeaseForm({ tenants, units, onSubmit, isSubmitting }) {
  const [form, setForm] = useState(initialState);
  const [error, setError] = useState(null);

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError(null);
    try {
      await onSubmit(form);
      setForm(initialState);
    } catch (err) {
      setError(err.response?.data ?? "Could not create lease.");
    }
  };

  return (
    <form onSubmit={handleSubmit} className="card">
      <div className="form-group">
        <label htmlFor="tenant">Tenant</label>
        <select id="tenant" name="tenant" value={form.tenant} onChange={handleChange} required>
          <option value="">Select a tenant</option>
          {tenants.map((tenant) => (
            <option key={tenant.id} value={tenant.id}>
              {tenant.full_name}
            </option>
          ))}
        </select>
      </div>

      <div className="form-group">
        <label htmlFor="unit">Unit</label>
        <select id="unit" name="unit" value={form.unit} onChange={handleChange} required>
          <option value="">Select a unit</option>
          {units.map((unit) => (
            <option key={unit.id} value={unit.id}>
              Unit {unit.unit_number} (${unit.monthly_rent}/mo)
            </option>
          ))}
        </select>
      </div>

      <div className="grid grid-cols-2">
        <div className="form-group">
          <label htmlFor="start_date">Start date</label>
          <input
            id="start_date"
            name="start_date"
            type="date"
            value={form.start_date}
            onChange={handleChange}
            required
          />
        </div>
        <div className="form-group">
          <label htmlFor="end_date">End date</label>
          <input
            id="end_date"
            name="end_date"
            type="date"
            value={form.end_date}
            onChange={handleChange}
            required
          />
        </div>
      </div>

      <div className="grid grid-cols-2">
        <div className="form-group">
          <label htmlFor="monthly_rent">Monthly rent ($)</label>
          <input
            id="monthly_rent"
            name="monthly_rent"
            type="number"
            step="0.01"
            min="0"
            value={form.monthly_rent}
            onChange={handleChange}
            required
          />
        </div>
        <div className="form-group">
          <label htmlFor="security_deposit">Security deposit ($)</label>
          <input
            id="security_deposit"
            name="security_deposit"
            type="number"
            step="0.01"
            min="0"
            value={form.security_deposit}
            onChange={handleChange}
          />
        </div>
      </div>

      {error && (
        <p className="form-error">{typeof error === "string" ? error : JSON.stringify(error)}</p>
      )}

      <button type="submit" className="btn btn-primary" disabled={isSubmitting}>
        {isSubmitting ? "Creating…" : "Create lease"}
      </button>
    </form>
  );
}
