import { useState } from "react";

// Mirrors apps/compliance/mongo_models.py's three dataclasses field for
// field, including which fields are actually required — FireSafetyCertificate,
// InsurancePolicy, and InspectionReport all have SOME optional fields
// (notes, coverage_types, findings, overall_rating, follow_up_*), which
// this table deliberately reflects rather than marking everything
// required, so the client-side validation matches the server-side reality.
const DOCUMENT_TYPE_FIELDS = {
  fire_safety_certificate: [
    { name: "inspection_date", label: "Inspection date", type: "date", required: true },
    { name: "inspector_name", label: "Inspector name", type: "text", required: true },
    { name: "certificate_number", label: "Certificate number", type: "text", required: true },
    { name: "next_inspection_due", label: "Next inspection due", type: "date", required: true },
    {
      name: "pass_fail",
      label: "Result",
      type: "select",
      options: ["pass", "fail", "conditional"],
      required: true,
    },
  ],
  insurance_policy: [
    { name: "policy_number", label: "Policy number", type: "text", required: true },
    { name: "insurer", label: "Insurer", type: "text", required: true },
    { name: "coverage_amount", label: "Coverage amount ($)", type: "number", required: true },
    { name: "policy_start", label: "Policy start", type: "date", required: true },
    { name: "policy_end", label: "Policy end", type: "date", required: true },
  ],
  inspection_report: [
    { name: "inspector_id", label: "Inspector ID", type: "text", required: true },
    { name: "inspection_date", label: "Inspection date", type: "date", required: true },
    { name: "overall_rating", label: "Overall rating", type: "text", required: false },
    { name: "follow_up_required", label: "Follow-up required", type: "checkbox", required: false },
    { name: "follow_up_due", label: "Follow-up due", type: "date", required: false },
  ],
};

const DOCUMENT_TYPE_LABELS = {
  fire_safety_certificate: "Fire Safety Certificate",
  insurance_policy: "Insurance Policy",
  inspection_report: "Inspection Report",
};

/**
 * The one form in the app that has to track a backend schema field for
 * field: which inputs render depends entirely on the chosen
 * document_type, matching apps/compliance/mongo_models.py's three
 * dataclasses exactly. Kept as a lookup table (DOCUMENT_TYPE_FIELDS)
 * rather than three separate form components, so adding a fourth
 * document type later is a data change here, not a new component — but
 * it DOES mean this file and mongo_models.py have to be kept in sync by
 * hand; there's no shared schema source generating both sides.
 */
export default function ComplianceDocumentUpload({ leases, onSubmit, isSubmitting }) {
  const [documentType, setDocumentType] = useState("fire_safety_certificate");
  const [leaseId, setLeaseId] = useState("");
  const [file, setFile] = useState(null);
  const [extraFields, setExtraFields] = useState({});
  const [error, setError] = useState(null);

  const fields = DOCUMENT_TYPE_FIELDS[documentType];

  const handleTypeChange = (event) => {
    setDocumentType(event.target.value);
    // Switching type invalidates whatever was typed for the old one —
    // e.g. a "policy_number" value has no meaning once the type becomes
    // fire_safety_certificate.
    setExtraFields({});
  };

  const handleFieldChange = (name, value) => {
    setExtraFields((current) => ({ ...current, [name]: value }));
  };

  const handleSubmit = async (event) => {
    event.preventDefault();
    setError(null);

    if (!file) {
      setError("Please choose a file to upload.");
      return;
    }

    // multipart/form-data, required because of the file — and
    // extra_fields sent as a JSON-encoded STRING, not a nested object.
    // This matches apps/compliance/serializers.py's
    // JSONStringOrDictField exactly, which exists specifically because
    // multipart has no native way to encode a nested object; sending a
    // real dict here would fail validation server-side.
    const formData = new FormData();
    formData.append("lease", leaseId);
    formData.append("document_type", documentType);
    formData.append("file", file);
    formData.append("extra_fields", JSON.stringify(extraFields));

    try {
      await onSubmit(formData);
      setFile(null);
      setExtraFields({});
    } catch (err) {
      setError(err.response?.data ?? "Could not upload document.");
    }
  };

  return (
    <form onSubmit={handleSubmit} className="card">
      <div className="form-group">
        <label htmlFor="lease">Lease</label>
        <select id="lease" value={leaseId} onChange={(event) => setLeaseId(event.target.value)} required>
          <option value="">Select a lease</option>
          {leases.map((lease) => (
            <option key={lease.id} value={lease.id}>
              Lease #{lease.id} — {lease.start_date} to {lease.end_date}
            </option>
          ))}
        </select>
      </div>

      <div className="form-group">
        <label htmlFor="document_type">Document type</label>
        <select id="document_type" value={documentType} onChange={handleTypeChange}>
          {Object.entries(DOCUMENT_TYPE_LABELS).map(([value, label]) => (
            <option key={value} value={value}>
              {label}
            </option>
          ))}
        </select>
      </div>

      {fields.map((field) => (
        <div className="form-group" key={field.name}>
          <label htmlFor={field.name}>{field.label}</label>
          {field.type === "select" ? (
            <select
              id={field.name}
              value={extraFields[field.name] ?? ""}
              onChange={(event) => handleFieldChange(field.name, event.target.value)}
              required={field.required}
            >
              <option value="">Select…</option>
              {field.options.map((option) => (
                <option key={option} value={option}>
                  {option}
                </option>
              ))}
            </select>
          ) : field.type === "checkbox" ? (
            <input
              id={field.name}
              type="checkbox"
              checked={Boolean(extraFields[field.name])}
              onChange={(event) => handleFieldChange(field.name, event.target.checked)}
              style={{ width: "auto" }}
            />
          ) : (
            <input
              id={field.name}
              type={field.type}
              value={extraFields[field.name] ?? ""}
              onChange={(event) => handleFieldChange(field.name, event.target.value)}
              required={field.required}
            />
          )}
        </div>
      ))}

      <div className="form-group">
        <label htmlFor="file">Document file (PDF, JPEG, or PNG)</label>
        <input
          id="file"
          type="file"
          accept="application/pdf,image/jpeg,image/png"
          onChange={(event) => setFile(event.target.files[0] ?? null)}
          required
        />
      </div>

      {error && (
        <p className="form-error">{typeof error === "string" ? error : JSON.stringify(error)}</p>
      )}

      <button type="submit" className="btn btn-primary" disabled={isSubmitting}>
        {isSubmitting ? "Uploading…" : "Upload document"}
      </button>
    </form>
  );
}
