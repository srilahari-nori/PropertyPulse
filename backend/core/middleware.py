from core.managers import clear_current_company, set_bypass_company_scoping, set_current_company


class CurrentCompanyMiddleware:
    """
    Covers the Django admin / session-authenticated surface only.

    JWT-authenticated API requests are NOT handled here — by the time this
    middleware runs, request.user is still AnonymousUser for those requests,
    because DRF resolves the JWT user later, inside the view's own dispatch
    cycle. That surface is scoped instead by CompanyScopedViewMixin in
    core/mixins.py. This middleware exists specifically so that superusers
    hitting /admin/ get an unscoped queryset instead of an empty one.
    """

    def __init__(self, get_response):
        self.get_response = get_response

    def __call__(self, request):
        user = getattr(request, "user", None)

        if user is not None and user.is_authenticated:
            if user.is_superuser:
                # Documented design choice: the Django admin is a
                # superuser-only, cross-company back-office tool. Regular
                # company staff never log into /admin/ — they use the
                # React frontend, authenticated via JWT and scoped to
                # their own company by CompanyScopedViewMixin instead.
                set_bypass_company_scoping()
            elif getattr(user, "company_id", None):
                set_current_company(user.company)
            else:
                clear_current_company()
        else:
            clear_current_company()

        try:
            response = self.get_response(request)
        finally:
            # Always clear, even if a view raised — this thread will be
            # reused for an unrelated request/user next.
            clear_current_company()

        return response
