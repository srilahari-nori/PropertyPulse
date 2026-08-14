from django.contrib.auth.models import AbstractUser, UserManager
from django.db import models

from core.mixins import TimeStampedModel


class Company(TimeStampedModel):
    """
    A property-management company using PropertyPulse — the tenant in
    "multi-tenant". Every CompanyScoped model elsewhere in the project
    (Property, Lease, MaintenanceRequest, ...) has a `company` FK pointing
    here; this is the row that FK ultimately isolates data by.

    Company itself is NOT company-scoped (there's no "company of a
    company") — it inherits TimeStampedModel directly for the audit
    fields, not CompanyScoped. Created and managed exclusively by
    superusers via the admin — see CompanyAdmin in admin.py.
    """

    name = models.CharField(max_length=255)
    slug = models.SlugField(max_length=255, unique=True)
    contact_email = models.EmailField(blank=True)
    is_active = models.BooleanField(default=True)

    class Meta:
        ordering = ["name"]
        verbose_name_plural = "companies"

    def __str__(self):
        return self.name


class User(AbstractUser, TimeStampedModel):
    """
    Custom user model (required to be in place before the first migration —
    see AUTH_USER_MODEL in settings/base.py). Extends Django's AbstractUser
    rather than replacing it, so the built-in auth system (password
    hashing, permissions, is_staff/is_superuser, admin login) keeps working
    unchanged; we're only adding the two fields multi-tenancy needs.

    Deliberately does NOT inherit CompanyScoped, and deliberately keeps
    Django's default UserManager instead of TenantAwareManager. Reason:
    logging in means looking a user up by username BEFORE any company is
    known — that's what authentication IS. If User.objects were scoped by
    "the current company", there would be no way to find a user to log
    them in in the first place. Anywhere the project needs "users in my
    company" (e.g. an admin listing staff), it filters explicitly with
    .filter(company=...) rather than relying on automatic scoping.
    """

    class Role(models.TextChoices):
        STAFF = "staff", "Staff"
        TENANT = "tenant", "Tenant"

    company = models.ForeignKey(
        Company,
        on_delete=models.CASCADE,
        null=True,
        blank=True,
        related_name="users",
        help_text="Null only for superusers, who operate across all companies via the admin.",
    )
    role = models.CharField(max_length=10, choices=Role.choices, default=Role.STAFF)

    objects = UserManager()

    class Meta:
        constraints = [
            # Enforced at the database level, not just in application code:
            # a non-superuser row can never be saved without a company.
            models.CheckConstraint(
                condition=models.Q(is_superuser=True) | models.Q(company__isnull=False),
                name="non_superuser_must_have_company",
            )
        ]

    def __str__(self):
        return self.username
