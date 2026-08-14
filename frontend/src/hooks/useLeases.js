import { useCallback, useEffect, useState } from "react";

import api from "../services/api";

/**
 * Manages the lease list plus the two write operations LeaseForm.jsx and
 * the lease detail page need: creating a lease, and renewing one. Talks
 * to apps/leases/views.py's LeaseViewSet at /api/leases/leases/.
 */
export default function useLeases() {
  const [leases, setLeases] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchLeases = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const { data } = await api.get("/leases/leases/");
      setLeases(data.results ?? data);
    } catch (err) {
      setError(err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchLeases();
  }, [fetchLeases]);

  const createLease = useCallback(
    async (payload) => {
      const { data } = await api.post("/leases/leases/", payload);
      await fetchLeases();
      return data;
    },
    [fetchLeases]
  );

  const renewLease = useCallback(
    async (leaseId, renewalData) => {
      // Hits LeaseViewSet.renew() — creates a NEW lease row rather than
      // editing this one in place, per Lease.renewed_from's docstring
      // (apps/leases/models.py): "historical lease records must be
      // preserved on renewal, never overwritten." renewalData is
      // {end_date, start_date?, monthly_rent?} — see LeaseForm.jsx for
      // the form that builds it.
      const { data } = await api.post(`/leases/leases/${leaseId}/renew/`, renewalData);
      await fetchLeases();
      return data;
    },
    [fetchLeases]
  );

  return { leases, isLoading, error, refetch: fetchLeases, createLease, renewLease };
}
