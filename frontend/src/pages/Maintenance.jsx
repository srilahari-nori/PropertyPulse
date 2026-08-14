import { useCallback, useEffect, useMemo, useState } from "react";

import MaintenanceRequestForm from "../components/MaintenanceRequestForm";
import useAuth from "../hooks/useAuth";
import api from "../services/api";

const PRIORITY_BADGE = { low: "badge-neutral", medium: "badge-neutral", high: "badge-warning", urgent: "badge-danger" };
const STATUS_OPTIONS = ["submitted", "acknowledged", "in_progress", "completed", "cancelled"];

/**
 * One page, two entirely different views depending on role — mirrors the
 * backend's own split into TenantMaintenanceRequestViewSet
 * (/maintenance/my-requests/) and StaffMaintenanceRequestViewSet
 * (/maintenance/requests/), apps/maintenance/views.py. A tenant's browser
 * never even requests the staff endpoint, and vice versa.
 */
export default function Maintenance() {
  const { isStaff } = useAuth();
  const [requests, setRequests] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [isSubmitting, setIsSubmitting] = useState(false);

  const listUrl = isStaff ? "/maintenance/requests/" : "/maintenance/my-requests/";

  const fetchRequests = useCallback(async () => {
    setIsLoading(true);
    const { data } = await api.get(listUrl);
    setRequests(data.results ?? data);
    setIsLoading(false);
  }, [listUrl]);

  useEffect(() => {
    fetchRequests();
  }, [fetchRequests]);

  // KNOWN LIMITATION, stated plainly rather than worked around with
  // fabricated data: there is no "my units" or "my active lease"
  // endpoint a tenant can call. LeaseViewSet is staff-only
  // (core/permissions.py's IsStaffUser), and Tenant has no direct `unit`
  // field — occupancy only exists via Lease (see apps/tenants/models.py's
  // Tenant docstring). So the unit dropdown below is derived from
  // whichever units appear in the tenant's OWN past requests, which is
  // legitimately scoped to just their data via the my-requests endpoint.
  // A tenant with zero prior requests sees an empty dropdown and a note
  // asking them to contact staff for their first one, rather than this
  // page silently inventing a unit that isn't really theirs.
  const knownUnits = useMemo(() => {
    const seen = new Map();
    requests.forEach((request) => {
      if (request.unit && !seen.has(request.unit)) {
        seen.set(request.unit, { id: request.unit, unit_number: `#${request.unit}` });
      }
    });
    return Array.from(seen.values());
  }, [requests]);

  const handleSubmitRequest = async (payload) => {
    setIsSubmitting(true);
    try {
      await api.post("/maintenance/my-requests/", payload);
      await fetchRequests();
    } finally {
      setIsSubmitting(false);
    }
  };

  const handleStatusChange = async (requestId, status) => {
    await api.patch(`/maintenance/requests/${requestId}/`, { status });
    await fetchRequests();
  };

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">{isStaff ? "Maintenance Requests" : "My Requests"}</h1>
          <p className="page-subtitle">
            {isStaff
              ? "Every request across your company's units."
              : "Submit and track your own requests."}
          </p>
        </div>
      </div>

      {!isStaff &&
        (knownUnits.length > 0 ? (
          <div style={{ marginBottom: "var(--space-lg)" }}>
            <MaintenanceRequestForm
              units={knownUnits}
              onSubmit={handleSubmitRequest}
              isSubmitting={isSubmitting}
            />
          </div>
        ) : (
          !isLoading && (
            <div className="card" style={{ marginBottom: "var(--space-lg)" }}>
              <p className="page-subtitle">
                Contact your property manager to file your first maintenance request — after that,
                your unit will be remembered here.
              </p>
            </div>
          )
        ))}

      {isLoading && <p>Loading requests…</p>}

      <div className="card">
        <table>
          <thead>
            <tr>
              <th>Title</th>
              <th>Priority</th>
              <th>Status</th>
              <th>Submitted</th>
            </tr>
          </thead>
          <tbody>
            {requests.map((request) => (
              <tr key={request.id}>
                <td>{request.title}</td>
                <td>
                  <span className={`badge ${PRIORITY_BADGE[request.priority]}`}>{request.priority}</span>
                </td>
                <td>
                  {isStaff ? (
                    <select
                      value={request.status}
                      onChange={(event) => handleStatusChange(request.id, event.target.value)}
                    >
                      {STATUS_OPTIONS.map((status) => (
                        <option key={status} value={status}>
                          {status.replaceAll("_", " ")}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <span className="badge badge-neutral">{request.status.replaceAll("_", " ")}</span>
                  )}
                </td>
                <td className="num">{new Date(request.created_at).toLocaleDateString()}</td>
              </tr>
            ))}
            {!isLoading && requests.length === 0 && (
              <tr>
                <td colSpan={4} className="page-subtitle">
                  No requests yet.
                </td>
              </tr>
            )}
          </tbody>
        </table>
      </div>
    </div>
  );
}
