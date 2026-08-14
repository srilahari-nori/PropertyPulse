import useAuthStore from "../store/authStore";

/**
 * Thin selector layer over store/authStore.js. Components import THIS,
 * not the store directly, for two reasons: (1) selecting individual
 * fields (state => state.user) means a component only re-renders when
 * that specific field changes, not on every store update — reading the
 * whole store object would re-render on any change anywhere in it; (2)
 * isStaff/isTenant are derived here from user.role rather than stored
 * redundantly in the store — they're just a read of a field that
 * already exists, matching apps/accounts/models.py's User.Role choices.
 */
export default function useAuth() {
  const user = useAuthStore((state) => state.user);
  const isAuthenticated = useAuthStore((state) => state.isAuthenticated);
  const isLoading = useAuthStore((state) => state.isLoading);
  const login = useAuthStore((state) => state.login);
  const logout = useAuthStore((state) => state.logout);
  const checkSession = useAuthStore((state) => state.checkSession);

  return {
    user,
    isAuthenticated,
    isLoading,
    // Superusers don't carry role="staff" (accounts/models.py's User
    // has no role at all set meaningfully for them), but if one ever
    // did hit the React app rather than /admin/, treating them as staff
    // here avoids a confusing dead end.
    isStaff: user?.role === "staff" || Boolean(user?.is_superuser),
    isTenant: user?.role === "tenant",
    login,
    logout,
    checkSession,
  };
}
