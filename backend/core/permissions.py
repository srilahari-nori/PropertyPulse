from rest_framework.permissions import SAFE_METHODS, BasePermission

# String values here must match apps.accounts.models.User.Role's choices,
# defined in the next step. Referenced as plain strings (not imported)
# to avoid a circular import: accounts/models.py's CompanyScoped-based
# models don't need to import this file, but plenty of app-level views
# import both accounts models and these permission classes together.
STAFF_ROLE = "staff"
TENANT_ROLE = "tenant"


class IsStaffUser(BasePermission):
    """
    Property-management company staff only: full CRUD on properties,
    units, tenants, leases, and compliance documents. Superusers count as
    staff everywhere the API is concerned, even though their normal
    surface is the admin, not the API — this just prevents a confusing
    403 if a superuser ever calls the API directly (e.g. for support).
    """

    message = "Only property-management staff can perform this action."

    def has_permission(self, request, view):
        user = request.user
        return bool(
            user
            and user.is_authenticated
            and (user.is_superuser or getattr(user, "role", None) == STAFF_ROLE)
        )


class IsTenantUser(BasePermission):
    """Restricts an endpoint to authenticated users with the tenant role."""

    def has_permission(self, request, view):
        user = request.user
        return bool(user and user.is_authenticated and getattr(user, "role", None) == TENANT_ROLE)


class IsOwnerTenantOrStaff(BasePermission):
    """
    Object-level check for tenant-owned resources (maintenance requests,
    a tenant's own lease). Staff can access any object already returned
    by the (queryset-scoped) manager. A tenant may only access an object
    whose `tenant.user` is themself — never another tenant's data, even
    within the same company. This runs AFTER queryset-level company
    scoping (core/managers.py) has already excluded other companies
    entirely — this is the finer-grained layer within one company.
    """

    def has_object_permission(self, request, view, obj):
        user = request.user
        if user.is_superuser or getattr(user, "role", None) == STAFF_ROLE:
            return True
        tenant = getattr(obj, "tenant", None)
        return tenant is not None and getattr(tenant, "user_id", None) == user.id


class ReadOnlyForTenant(BasePermission):
    """
    Tenants get read-only access (their own lease, their compliance
    documents); staff get full read/write. Combine with
    IsOwnerTenantOrStaff at the object level when the endpoint also needs
    to stop tenant A from reading tenant B's records within one company.
    """

    def has_permission(self, request, view):
        user = request.user
        if not (user and user.is_authenticated):
            return False
        if request.method in SAFE_METHODS:
            return True
        return user.is_superuser or getattr(user, "role", None) == STAFF_ROLE
