import { useState } from "react";

import PropertyCard from "../components/PropertyCard";
import useProperties from "../hooks/useProperties";

const initialForm = {
  name: "",
  property_type: "residential",
  address_line1: "",
  address_line2: "",
  city: "",
  state: "",
  postal_code: "",
  country: "United States",
};

export default function Properties() {
  const { properties, isLoading, error, createProperty } = useProperties();
  const [showForm, setShowForm] = useState(false);
  const [form, setForm] = useState(initialForm);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const handleChange = (event) => {
    const { name, value } = event.target;
    setForm((current) => ({ ...current, [name]: value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setIsSubmitting(true);
    try {
      await createProperty(form);
      setForm(initialForm);
      setShowForm(false);
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Properties</h1>
          <p className="page-subtitle">Every property your company manages.</p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setShowForm((value) => !value)}>
          {showForm ? "Cancel" : "Add property"}
        </button>
      </div>

      {showForm && (
        <form onSubmit={handleSubmit} className="card" style={{ marginBottom: "var(--space-lg)" }}>
          <div className="grid grid-cols-2">
            <div className="form-group">
              <label htmlFor="name">Name</label>
              <input id="name" name="name" value={form.name} onChange={handleChange} required />
            </div>
            <div className="form-group">
              <label htmlFor="property_type">Type</label>
              <select id="property_type" name="property_type" value={form.property_type} onChange={handleChange}>
                <option value="residential">Residential</option>
                <option value="commercial">Commercial</option>
                <option value="mixed_use">Mixed Use</option>
              </select>
            </div>
          </div>

          <div className="form-group">
            <label htmlFor="address_line1">Address</label>
            <input
              id="address_line1"
              name="address_line1"
              value={form.address_line1}
              onChange={handleChange}
              required
            />
          </div>

          <div className="grid grid-cols-3">
            <div className="form-group">
              <label htmlFor="city">City</label>
              <input id="city" name="city" value={form.city} onChange={handleChange} required />
            </div>
            <div className="form-group">
              <label htmlFor="state">State</label>
              <input id="state" name="state" value={form.state} onChange={handleChange} required />
            </div>
            <div className="form-group">
              <label htmlFor="postal_code">Postal code</label>
              <input
                id="postal_code"
                name="postal_code"
                value={form.postal_code}
                onChange={handleChange}
                required
              />
            </div>
          </div>

          <button type="submit" className="btn btn-primary" disabled={isSubmitting}>
            {isSubmitting ? "Saving…" : "Save property"}
          </button>
        </form>
      )}

      {isLoading && <p>Loading properties…</p>}
      {error && <p className="form-error">Could not load properties.</p>}

      <div className="grid grid-cols-3">
        {properties.map((property) => (
          <PropertyCard key={property.id} property={property} />
        ))}
      </div>
    </div>
  );
}
