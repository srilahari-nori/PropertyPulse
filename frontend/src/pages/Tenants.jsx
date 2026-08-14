import { useCallback, useEffect, useState } from "react";

import TenantTable from "../components/TenantTable";
import api from "../services/api";

const initialForm = { first_name: "", last_name: "", email: "", phone: "" };

/**
 * No dedicated hooks/useTenants.js exists in this project — only
 * useProperties, useLeases, useNotifications, and useAuth do (per the
 * folder structure). This page fetches its own data directly through
 * services/api.js instead, following the same shape the hooks use
 * internally, just not extracted into a separate file since only this
 * one page needs tenant data.
 */
export default function Tenants() {
  const [tenants, setTenants] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(initialForm);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const fetchTenants = useCallback(async () => {
    setIsLoading(true);
    const { data } = await api.get("/tenants/tenants/");
    setTenants(data.results ?? data);
    setIsLoading(false);
  }, []);

  useEffect(() => {
    fetchTenants();
  }, [fetchTenants]);

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setIsSubmitting(true);
    try {
      await api.post("/tenants/tenants/", form);
      setForm(initialForm);
      setShowForm(false);
      await fetchTenants();
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Tenants</h1>
          <p className="page-subtitle">Everyone renting from your company.</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setShowForm((value) => !value)}>
          {showForm ? "Cancel" : "Add tenant"}
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="card" style={{ marginBottom: "var(--space-lg)" }}>
          <div className="grid grid-cols-2">
            <div className="form-group">
              <label htmlFor="first_name">First name</label>
              <input
                id="first_name"
                name="first_name"
                value={form.first_name}
                onChange={handleChange}
                required
              />
            </div>
            <div className="form-group">
              <label htmlFor="last_name">Last name</label>
              <input id="last_name" name="last_name" value={form.last_name} onChange={handleChange} required />
            </div>
          </div>
          <div className="grid grid-cols-2">
            <div className="form-group">
              <label htmlFor="email">Email</label>
              <input id="email" name="email" type="email" value={form.email} onChange={handleChange} required />
            </div>
            <div className="form-group">
              <label htmlFor="phone">Phone</label>
              <input id="phone" name="phone" value={form.phone} onChange={handleChange} />
            </div>
          </div>
          <button type="submit" className="btn btn-primary" disabled={isSubmitting}>
            {isSubmitting ? "Saving…" : "Save tenant"}
          </button>
        </form>
      )}

      {isLoading ? (
        <p>Loading tenants…</p>
      ) : (
        <div className="card">
          <TenantTable tenants={tenants} />
        </div>
      )}
    </div>
  );
}
