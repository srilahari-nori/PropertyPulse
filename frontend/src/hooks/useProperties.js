import { useCallback, useEffect, useState } from "react";

import api from "../services/api";

/**
 * Fetches and manages the property list for the staff Properties page.
 * Talks to apps/properties/views.py's PropertyViewSet, mounted at
 * /api/properties/properties/ (propertypulse/urls.py's "api/properties/"
 * prefix + the app's own router registering "properties"). Already
 * scoped to the logged-in user's own company by CompanyScopedViewMixin
 * server-side — this hook never filters by company itself, it just
 * reflects whatever the API returns.
 */
export default function useProperties() {
  const [properties, setProperties] = useState([]);
  const [isLoading, setIsLoading] = useState(true);
  const [error, setError] = useState(null);

  const fetchProperties = useCallback(async () => {
    setIsLoading(true);
    setError(null);
    try {
      const { data } = await api.get("/properties/properties/");
      // DRF's PageNumberPagination (settings/base.py's REST_FRAMEWORK)
      // wraps list responses as {count, next, previous, results} — the
      // ?? data fallback keeps this working against an unpaginated
      // response too (e.g. in a future test or a different endpoint
      // shape) without a separate code path.
      setProperties(data.results ?? data);
    } catch (err) {
      setError(err);
    } finally {
      setIsLoading(false);
    }
  }, []);

  useEffect(() => {
    fetchProperties();
  }, [fetchProperties]);

  const createProperty = useCallback(
    async (payload) => {
      const { data } = await api.post("/properties/properties/", payload);
      // Refetches the whole list rather than locally appending the new
      // row — simpler to reason about and keeps this hook correct even
      // if the list is filtered/sorted server-side later.
      await fetchProperties();
      return data;
    },
    [fetchProperties]
  );

  return { properties, isLoading, error, refetch: fetchProperties, createProperty };
}
