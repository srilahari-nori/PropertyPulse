import DeadlineAlert from "../components/DeadlineAlert";
import useAuth from "../hooks/useAuth";
import useNotifications from "../hooks/useNotifications";
import useProperties from "../hooks/useProperties";

const STAMP_MONTHS = ["JAN", "FEB", "MAR", "APR", "MAY", "JUN", "JUL", "AUG", "SEP", "OCT", "NOV", "DEC"];

function todayStamp() {
  const now = new Date();
  return `${STAMP_MONTHS[now.getMonth()]}\n${String(now.getDate()).padStart(2, "0")}`;
}

export default function Dashboard() {
  const { user } = useAuth();
  const { dashboardSummary, isLoading: notificationsLoading } = useNotifications();
  const { properties, isLoading: propertiesLoading } = useProperties();

  return (
    <div>
      <div className="page-header">
        <div>
          <h1 className="page-title">Welcome back, {user?.first_name || user?.username}</h1>
          <p className="page-subtitle">{user?.company?.name}</p>
        </div>
        <div className="date-stamp">
          AS OF
          <br />
          {todayStamp()}
        </div>
      </div>

      <div className="stat-row">
        <div className="stat">
          <p className="stat-label">Properties</p>
          <p className="stat-value">{propertiesLoading ? "…" : properties.length}</p>
        </div>
        <div className="stat">
          <p className="stat-label">Expiring leases</p>
          <p className="stat-value">{notificationsLoading ? "…" : dashboardSummary?.expiring_leases?.length ?? 0}</p>
        </div>
        <div className="stat">
          <p className="stat-label">Expiring documents</p>
          <p className="stat-value">
            {notificationsLoading ? "…" : dashboardSummary?.expiring_documents?.length ?? 0}
          </p>
        </div>
      </div>

      {/* dashboardSummary comes from a Redis cache read
          (apps/notifications/views.py's DashboardSummaryView), written
          once daily by tasks/deadline_scanner.py — this page load never
          triggers a live aggregate query over every lease/document,
          regardless of how much data the company has. */}
      {notificationsLoading ? <p>Loading deadlines…</p> : <DeadlineAlert summary={dashboardSummary} />}
    </div>
  );
}
