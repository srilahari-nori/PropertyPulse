import { create } from "zustand";

import api, { clearTokens, getAccessToken, setTokens } from "../services/api";

/**
 * The one store in the app (per the folder structure's naming: a single
 * authStore.js, not a generic Redux-style store/ with slices). Holds who's
 * logged in and drives which UI renders (staff dashboard vs. tenant
 * portal) via user.role — see apps/accounts/serializers.py's
 * UserSerializer for the exact shape `user` takes.
 */
const useAuthStore = create((set, get) => ({
  user: null,
  isAuthenticated: false,
  // Starts true and flips to false once checkSession() (below) resolves
  // — lets App.jsx show a loading state instead of flashing the login
  // page for a moment before a valid stored session is confirmed.
  isLoading: true,

  login: async (username, password) => {
    const { data } = await api.post("/accounts/token/", { username, password });
    setTokens({ access: data.access, refresh: data.refresh });
    await get().fetchCurrentUser();
  },

  logout: () => {
    clearTokens();
    set({ user: null, isAuthenticated: false });
  },

  fetchCurrentUser: async () => {
    const { data } = await api.get("/accounts/me/");
    set({ user: data, isAuthenticated: true });
  },

  // Called once, when the app first mounts (see App.jsx). Restores a
  // session from whatever access token is already in localStorage — e.g.
  // after a page refresh — instead of forcing a fresh login every time
  // the tab reloads. If the stored token is stale (both access and
  // refresh expired), fetchCurrentUser() 401s, api.js's interceptor
  // tries a refresh and fails, and clearTokens() below cleans up.
  checkSession: async () => {
    if (!getAccessToken()) {
      set({ isLoading: false });
      return;
    }
    try {
      await get().fetchCurrentUser();
    } catch {
      clearTokens();
      set({ user: null, isAuthenticated: false });
    } finally {
      set({ isLoading: false });
    }
  },
}));

export default useAuthStore;
