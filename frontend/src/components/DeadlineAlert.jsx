function daysUntil(dateString) {
  const diffMs = new Date(dateString) - new Date();
  return Math.ceil(diffMs / (1000 * 60 * 60 * 24));
}

function DeadlineValue({ days }) {
  if (days < 0) {
    // The one truly urgent state in this list gets the rotated
    // past-due stamp — everything else stays plain ledger text, so the
    // stamp keeps its meaning instead of becoming decoration.
    return (
      <span className="stamp">
        Past
        <br />
        due
      </span>
    );
  }
  return <span className={`deadline-value${days <= 7 ? " due-soon" : ""}`}>{days}d left</span>;
}

function DeadlineRow({ label, meta, dateString }) {
  const days = daysUntil(dateString);
  return (
    <li className="deadline-item">
      <span>
        {label}
        {meta && <span className="meta">{meta}</span>}
      </span>
      <DeadlineValue days={days} />
    </li>
  );
}

/**
 * Renders the pre-computed dashboard deadline summary from
 * useNotifications' dashboardSummary — sourced from
 * apps/notifications/views.py's DashboardSummaryView, a Redis cache read
 * written by tasks/deadline_scanner.py, not a live database query. This
 * component never fetches anything itself; it's purely presentational
 * over whatever summary object its parent page passes in.
 */
export default function DeadlineAlert({ summary }) {
  const hasNoDeadlines =
    !summary ||
    ((summary.expiring_leases?.length ?? 0) === 0 && (summary.expiring_documents?.length ?? 0) === 0);

  if (hasNoDeadlines) {
    return (
      <div className="card">
        <p className="page-subtitle">No upcoming deadlines in the current window.</p>
      </div>
    );
  }

  return (
    <div className="card">
      <p className="stat-label" style={{ marginBottom: "var(--space-sm)" }}>
        Upcoming deadlines
      </p>
      <ul className="deadline-list">
        {summary.expiring_leases.map((lease) => (
          <DeadlineRow
            key={`lease-${lease.lease_id}`}
            label={`Lease — ${lease.tenant}`}
            meta={lease.unit}
            dateString={lease.end_date}
          />
        ))}
        {summary.expiring_documents.map((doc) => (
          <DeadlineRow
            key={`doc-${doc.document_id}`}
            label={`${doc.document_type.replaceAll("_", " ")} — ${doc.tenant}`}
            meta={null}
            dateString={doc.expiry_date}
          />
        ))}
      </ul>
    </div>
  );
}
