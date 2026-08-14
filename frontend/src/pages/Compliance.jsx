import { useCallback, useEffect, useState } from "react";

import ComplianceDocumentUpload from "../components/ComplianceDocumentUpload";
import useLeases from "../hooks/useLeases";
import api from "../services/api";

export default function Compliance() {
  const { leases } = useLeases();
  const [documents, setDocuments] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [showForm, setShowForm] = useState(false);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const fetchDocuments = useCallback(async () => {
    setIsLoading(true);
    const { data } = await api.get("/compliance/compliance-documents/");
    setDocuments(data.results ?? data);
    setIsLoading(false);
  }, []);

  useEffect(() => {
    fetchDocuments();
  }, [fetchDocuments]);

  const handleUpload = async (formData) => {
    setIsSubmitting(true);
    try {
      // ComplianceDocumentUpload already built this as multipart
      // FormData (required for the file field) — axios detects a
      // FormData body and sets the correct multipart Content-Type
      // (including the boundary) automatically; nothing extra needed here.
      await api.post("/compliance/compliance-documents/", formData);
      setShowForm(false);
      await fetchDocuments();
    } finally {
      setIsSubmitting(false);
    }
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Compliance Documents</h1>
          <p className="page-subtitle">
            Fire safety certificates, insurance policies, and inspection reports.
          </p>
        </div>
        <button type="button" className="btn btn-primary" onClick={() => setShowForm((value) => !value)}>
          {showForm ? "Cancel" : "Upload document"}
        </button>
      </div>

      {showForm && (
        <div style={{ marginBottom: "var(--space-lg)" }}>
          <ComplianceDocumentUpload leases={leases} onSubmit={handleUpload} isSubmitting={isSubmitting} />
        </div>
      )}

      {isLoading && <p>Loading documents…</p>}

      <div className="grid grid-cols-2">
        {documents.map((document) => (
          <div className="card" key={document.id}>
            <div style={{ display: "flex", justifyContent: "space-between", alignItems: "flex-start" }}>
              <div>
                <h3 style={{ textTransform: "capitalize" }}>
                  {document.document_type.replaceAll("_", " ")}
                </h3>
                <p className="page-subtitle">{document.original_filename}</p>
              </div>
              {document.expiry_date && (
                <span className="badge badge-neutral">Expires {document.expiry_date}</span>
              )}
            </div>
          </div>
        ))}
        {!isLoading && documents.length === 0 && (
          <p className="page-subtitle">No compliance documents uploaded yet.</p>
        )}
      </div>
    </div>
  );
}
