import { useCallback, useEffect, useState } from "react";

import api from "../services/api";

/**
 * Covers both surfaces apps/notifications exposes: the notification list
 * itself, and the pre-computed dashboard deadline summary
 * (apps/notifications/views.py's DashboardSummaryView) — a fast Redis
 * cache read written by tasks/deadline_scanner.py, not a live database
 * query, per the spec's caching architecture. Used by
 * components/DeadlineAlert.jsx and pages/Dashboard.jsx.
 */
export default function useNotifications() {
  const [notifications, setNotifications] = useState([]);
  const [dashboardSummary, setDashboardSummary] = useState(null);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchNotifications = useCallback(async () => {
    const { data } = await api.get("/notifications/notifications/");
    setNotifications(data.results ?? data);
  }, []);

  const fetchDashboardSummary = useCallback(async () => {
    const { data } = await api.get("/notifications/dashboard-summary/");
    setDashboardSummary(data);
  }, []);

  useEffect(() => {
    setIsLoading(true);
    setError(null);
    Promise.all([fetchNotifications(), fetchDashboardSummary()])
      .catch(setError)
      .finally(() => setIsLoading(false));
  }, [fetchNotifications, fetchDashboardSummary]);

  const markAsRead = useCallback(async (notificationId) => {
    // is_read is the ONLY field NotificationSerializer allows writing
    // (apps/notifications/serializers.py) — sending anything else here
    // would just be silently ignored server-side, but this only ever
    // sends is_read anyway.
    await api.patch(`/notifications/notifications/${notificationId}/`, { is_read: true });
    // Optimistic local update rather than a full refetch — flipping one
    // boolean on one row doesn't need to re-fetch the whole list.
    setNotifications((current) =>
      current.map((notification) =>
        notification.id === notificationId ? { ...notification, is_read: true } : notification
      )
    );
  }, []);

  return {
    notifications,
    dashboardSummary,
    isLoading,
    error,
    refetch: fetchNotifications,
    markAsRead,
  };
}
