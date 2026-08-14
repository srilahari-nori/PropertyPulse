import { useState } from "react";

const PRIORITIES = ["low", "medium", "high", "urgent"];

const initialState = { unit: "", title: "", description: "", priority: "medium" };

/**
 * Tenant-facing: submits a new maintenance request. `unit` is required
 * by the backend (apps/maintenance/models.py's MaintenanceRequest), but
 * `tenant` is deliberately NOT a field in this form at all — it's
 * stamped server-side from the logged-in user
 * (TenantMaintenanceRequestViewSet.perform_create,
 * apps/maintenance/views.py), so there's no way for this form to submit
 * a request "as" a different tenant even if it tried to.
 */
export default function MaintenanceRequestForm({ units, onSubmit, isSubmitting }) {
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
      setError(err.response?.data ?? "Could not submit request.");
    }
  };

  return (
    <form onSubmit={handleSubmit} className="card">
      <div className="form-group">
        <label htmlFor="unit">Unit</label>
        <select id="unit" name="unit" value={form.unit} onChange={handleChange} required>
          <option value="">Select your unit</option>
          {units.map((unit) => (
            <option key={unit.id} value={unit.id}>
              Unit {unit.unit_number}
            </option>
          ))}
        </select>
      </div>

      <div className="form-group">
        <label htmlFor="title">Title</label>
        <input
          id="title"
          name="title"
          value={form.title}
          onChange={handleChange}
          required
          maxLength={255}
          placeholder="e.g. Leaking kitchen faucet"
        />
      </div>

      <div className="form-group">
        <label htmlFor="description">Description</label>
        <textarea
          id="description"
          name="description"
          rows={4}
          value={form.description}
          onChange={handleChange}
          required
          placeholder="What's happening, and since when?"
        />
      </div>

      <div className="form-group">
        <label htmlFor="priority">Priority</label>
        <select id="priority" name="priority" value={form.priority} onChange={handleChange}>
          {PRIORITIES.map((priority) => (
            <option key={priority} value={priority}>
              {priority[0].toUpperCase() + priority.slice(1)}
            </option>
          ))}
        </select>
      </div>

      {error && (
        <p className="form-error">{typeof error === "string" ? error : JSON.stringify(error)}</p>
      )}

      <button type="submit" className="btn btn-primary" disabled={isSubmitting}>
        {isSubmitting ? "Submitting…" : "Submit request"}
      </button>
    </form>
  );
}
