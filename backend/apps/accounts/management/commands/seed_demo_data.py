from datetime import timedelta
from decimal import Decimal

from django.conf import settings
from django.core.files.base import ContentFile
from django.core.management.base import BaseCommand
from django.utils import timezone

from apps.accounts.models import Company, User
from apps.compliance.models import ComplianceDocument
from apps.compliance.mongo_models import build_mongo_document
from apps.leases.models import Lease, LeaseDocument
from apps.maintenance.models import MaintenanceRequest
from apps.properties.models import Property, Unit
from apps.tenants.models import Tenant
from core.mongo_client import get_compliance_collection
from tasks.deadline_scanner import scan_for_expiring_deadlines

DEMO_PASSWORD = "DemoPass123!"

# Minimal real file bytes so uploads look and behave like genuine files
# (both fixtures are borrowed from tests/test_compliance.py's own pattern).
FAKE_PDF_BYTES = b"%PDF-1.4 fake pdf content for testing"
FAKE_PNG_BYTES = (
    b"\x89PNG\r\n\x1a\n\x00\x00\x00\rIHDR\x00\x00\x00\x01\x00\x00\x00\x01"
    b"\x08\x02\x00\x00\x00\x90wS\xde\x00\x00\x00\x0cIDATx\x9cc\xf8\xcf\xc0"
    b"\x00\x00\x03\x01\x01\x00\x18\xdd\x8d\xb0\x00\x00\x00\x00IEND\xaeB`\x82"
)


class Command(BaseCommand):
    help = "Populates the database with realistic multi-company demo/test data. Safe to re-run."

    def handle(self, *args, **options):
        today = timezone.localdate()

        companies = self._seed_companies()
        units = self._seed_properties_and_units(companies)
        tenants = self._seed_tenants(companies)
        leases = self._seed_leases(companies, tenants, units, today)
        self._seed_lease_documents(leases)
        self._seed_compliance_documents(leases, today)
        self._seed_maintenance_requests(companies, tenants, units)

        result = scan_for_expiring_deadlines()
        self.stdout.write(
            self.style.SUCCESS(
                f"Deadline scan created {result['notifications_created']} notification(s)."
            )
        )
        self.stdout.write(self.style.SUCCESS("Demo data seeded successfully."))
        self.stdout.write(
            f"Demo logins (password '{DEMO_PASSWORD}' for all): "
            "staff_demo, staff_blueharbor, jordan.lee, priya.shah"
        )

    # -- companies & staff --------------------------------------------------

    def _seed_companies(self):
        acme, _ = Company.objects.get_or_create(
            slug="acme-property-management",
            defaults={
                "name": "Acme Property Management",
                "contact_email": "ops@acmepm.example.com",
            },
        )
        blue_harbor, _ = Company.objects.get_or_create(
            slug="blue-harbor-realty",
            defaults={
                "name": "Blue Harbor Realty",
                "contact_email": "ops@blueharborrealty.example.com",
            },
        )

        self._get_or_create_user(acme, "staff_demo", User.Role.STAFF)
        self._get_or_create_user(blue_harbor, "staff_blueharbor", User.Role.STAFF)

        return {"acme": acme, "blue_harbor": blue_harbor}

    def _get_or_create_user(self, company, username, role):
        user, created = User.objects.get_or_create(
            username=username,
            defaults={"company": company, "role": role, "email": f"{username}@example.com"},
        )
        if created:
            user.set_password(DEMO_PASSWORD)
            user.save()
        return user

    # -- properties & units ---------------------------------------------------

    def _seed_properties_and_units(self, companies):
        acme, blue_harbor = companies["acme"], companies["blue_harbor"]

        sunset, _ = Property.all_objects.get_or_create(
            company=acme,
            name="Sunset Apartments",
            defaults=dict(
                property_type=Property.PropertyType.RESIDENTIAL,
                address_line1="123 Main St",
                city="Austin",
                state="TX",
                postal_code="78701",
            ),
        )
        acme_plaza, _ = Property.all_objects.get_or_create(
            company=acme,
            name="Acme Business Plaza",
            defaults=dict(
                property_type=Property.PropertyType.COMMERCIAL,
                address_line1="500 Congress Ave",
                city="Austin",
                state="TX",
                postal_code="78701",
            ),
        )
        harbor_view, _ = Property.all_objects.get_or_create(
            company=blue_harbor,
            name="Harbor View Residences",
            defaults=dict(
                property_type=Property.PropertyType.RESIDENTIAL,
                address_line1="88 Bayshore Dr",
                city="Tampa",
                state="FL",
                postal_code="33602",
            ),
        )
        mixed_commons, _ = Property.all_objects.get_or_create(
            company=blue_harbor,
            name="Blue Harbor Mixed Commons",
            defaults=dict(
                property_type=Property.PropertyType.MIXED_USE,
                address_line1="12 Harborwalk Blvd",
                city="Tampa",
                state="FL",
                postal_code="33602",
            ),
        )

        unit_specs = [
            (sunset, "101", 1, Decimal("1.0"), 750, Decimal("1200.00"), Unit.Status.OCCUPIED),
            (sunset, "102", 2, Decimal("1.5"), 1050, Decimal("1650.00"), Unit.Status.VACANT),
            (sunset, "103", 0, Decimal("1.0"), 480, Decimal("950.00"), Unit.Status.UNDER_MAINTENANCE),
            (acme_plaza, "Suite 100", 0, Decimal("1.0"), 2200, Decimal("3200.00"), Unit.Status.OCCUPIED),
            (acme_plaza, "Suite 200", 0, Decimal("2.0"), 3100, Decimal("4100.00"), Unit.Status.VACANT),
            (harbor_view, "201", 2, Decimal("2.0"), 1150, Decimal("1800.00"), Unit.Status.OCCUPIED),
            (harbor_view, "202", 1, Decimal("1.0"), 800, Decimal("1350.00"), Unit.Status.VACANT),
            (harbor_view, "203", 3, Decimal("2.5"), 1450, Decimal("2200.00"), Unit.Status.UNDER_MAINTENANCE),
            (mixed_commons, "G1", 0, Decimal("1.0"), 1900, Decimal("2600.00"), Unit.Status.OCCUPIED),
            (mixed_commons, "G2", 0, Decimal("1.0"), 1750, Decimal("2400.00"), Unit.Status.VACANT),
        ]

        units = {}
        for property_, unit_number, bedrooms, bathrooms, sqft, rent, status in unit_specs:
            unit, _ = Unit.all_objects.get_or_create(
                company=property_.company,
                property=property_,
                unit_number=unit_number,
                defaults=dict(
                    bedrooms=bedrooms,
                    bathrooms=bathrooms,
                    square_feet=sqft,
                    monthly_rent=rent,
                    status=status,
                ),
            )
            units[(property_.name, unit_number)] = unit

        return units

    # -- tenants --------------------------------------------------------------

    def _seed_tenants(self, companies):
        acme, blue_harbor = companies["acme"], companies["blue_harbor"]

        jordan_user = self._get_or_create_user(acme, "jordan.lee", User.Role.TENANT)
        jordan, _ = Tenant.all_objects.get_or_create(
            company=acme,
            first_name="Jordan",
            last_name="Lee",
            defaults=dict(
                email="jordan.lee@example.com",
                phone="512-555-0134",
                emergency_contact_name="Alex Lee",
                emergency_contact_phone="512-555-0199",
            ),
        )
        if jordan.user_id is None:
            jordan.user = jordan_user
            jordan.save()

        morgan, _ = Tenant.all_objects.get_or_create(
            company=acme,
            first_name="Morgan",
            last_name="Diaz",
            defaults=dict(email="morgan.diaz@example.com", phone="512-555-0177"),
        )

        priya_user = self._get_or_create_user(blue_harbor, "priya.shah", User.Role.TENANT)
        priya, _ = Tenant.all_objects.get_or_create(
            company=blue_harbor,
            first_name="Priya",
            last_name="Shah",
            defaults=dict(
                email="priya.shah@example.com",
                phone="813-555-0112",
                emergency_contact_name="Raj Shah",
                emergency_contact_phone="813-555-0199",
            ),
        )
        if priya.user_id is None:
            priya.user = priya_user
            priya.save()

        sam, _ = Tenant.all_objects.get_or_create(
            company=blue_harbor,
            first_name="Sam",
            last_name="Okafor",
            defaults=dict(email="sam.okafor@example.com", phone="813-555-0156"),
        )

        taylor, _ = Tenant.all_objects.get_or_create(
            company=acme,
            first_name="Taylor",
            last_name="Brooks",
            defaults=dict(email="taylor.brooks@example.com", phone="512-555-0198"),
        )

        riley, _ = Tenant.all_objects.get_or_create(
            company=blue_harbor,
            first_name="Riley",
            last_name="Chen",
            defaults=dict(email="riley.chen@example.com", phone="813-555-0187"),
        )

        return {
            "jordan": jordan,
            "morgan": morgan,
            "priya": priya,
            "sam": sam,
            "taylor": taylor,
            "riley": riley,
        }

    # -- leases -----------------------------------------------------------------

    def _seed_leases(self, companies, tenants, units, today):
        acme, blue_harbor = companies["acme"], companies["blue_harbor"]
        jordan, morgan, priya, sam = tenants["jordan"], tenants["morgan"], tenants["priya"], tenants["sam"]
        taylor = tenants["taylor"]

        active_lease, created = Lease.all_objects.get_or_create(
            company=acme,
            tenant=jordan,
            unit=units[("Sunset Apartments", "101")],
            start_date=today - timedelta(days=200),
            defaults=dict(
                end_date=today + timedelta(days=20),
                monthly_rent=Decimal("1200.00"),
                security_deposit=Decimal("1200.00"),
                status=Lease.Status.ACTIVE,
            ),
        )
        if created:
            # Second save() call, on top of the create() above, gives this
            # lease's simple_history table more than one snapshot row.
            active_lease.notes = "Tenant confirmed renewal intent; rent verified at lease signing."
            active_lease.save()

        expired_lease, _ = Lease.all_objects.get_or_create(
            company=acme,
            tenant=morgan,
            unit=units[("Sunset Apartments", "102")],
            start_date=today - timedelta(days=400),
            defaults=dict(
                end_date=today - timedelta(days=30),
                monthly_rent=Decimal("1650.00"),
                security_deposit=Decimal("1650.00"),
                status=Lease.Status.EXPIRED,
            ),
        )

        terminated_lease, _ = Lease.all_objects.get_or_create(
            company=acme,
            tenant=jordan,
            unit=units[("Acme Business Plaza", "Suite 100")],
            start_date=today - timedelta(days=300),
            defaults=dict(
                end_date=today + timedelta(days=100),
                monthly_rent=Decimal("3200.00"),
                security_deposit=Decimal("3200.00"),
                status=Lease.Status.TERMINATED,
            ),
        )

        renewal_original, _ = Lease.all_objects.get_or_create(
            company=blue_harbor,
            tenant=priya,
            unit=units[("Harbor View Residences", "201")],
            start_date=today - timedelta(days=400),
            defaults=dict(
                end_date=today - timedelta(days=35),
                monthly_rent=Decimal("1750.00"),
                security_deposit=Decimal("1750.00"),
                status=Lease.Status.ACTIVE,
            ),
        )
        renewed_lease = Lease.all_objects.filter(renewed_from=renewal_original).first()
        if renewed_lease is None:
            # Mirrors LeaseViewSet.renew() (apps/leases/views.py) exactly:
            # a new Lease row for the new term, the old one marked RENEWED,
            # its own start/end/rent left untouched.
            renewed_lease = Lease.all_objects.create(
                company=renewal_original.company,
                tenant=renewal_original.tenant,
                unit=renewal_original.unit,
                start_date=renewal_original.end_date,
                end_date=today + timedelta(days=300),
                monthly_rent=Decimal("1800.00"),
                security_deposit=renewal_original.security_deposit,
                status=Lease.Status.ACTIVE,
                renewed_from=renewal_original,
            )
            renewal_original.status = Lease.Status.RENEWED
            renewal_original.save()

        harbor_expired, _ = Lease.all_objects.get_or_create(
            company=blue_harbor,
            tenant=sam,
            unit=units[("Harbor View Residences", "202")],
            start_date=today - timedelta(days=400),
            defaults=dict(
                end_date=today - timedelta(days=60),
                monthly_rent=Decimal("1350.00"),
                security_deposit=Decimal("1350.00"),
                status=Lease.Status.EXPIRED,
            ),
        )

        harbor_terminated, _ = Lease.all_objects.get_or_create(
            company=blue_harbor,
            tenant=priya,
            unit=units[("Blue Harbor Mixed Commons", "G1")],
            start_date=today - timedelta(days=250),
            defaults=dict(
                end_date=today + timedelta(days=150),
                monthly_rent=Decimal("2600.00"),
                security_deposit=Decimal("2600.00"),
                status=Lease.Status.TERMINATED,
            ),
        )

        taylor_terminated, _ = Lease.all_objects.get_or_create(
            company=acme,
            tenant=taylor,
            unit=units[("Acme Business Plaza", "Suite 200")],
            start_date=today - timedelta(days=180),
            defaults=dict(
                end_date=today + timedelta(days=60),
                monthly_rent=Decimal("4100.00"),
                security_deposit=Decimal("4100.00"),
                status=Lease.Status.TERMINATED,
            ),
        )

        return {
            "active": active_lease,
            "expired": expired_lease,
            "terminated": terminated_lease,
            "renewal_original": renewal_original,
            "renewed": renewed_lease,
            "harbor_expired": harbor_expired,
            "harbor_terminated": harbor_terminated,
            "taylor_terminated": taylor_terminated,
        }

    # -- lease documents --------------------------------------------------------

    def _seed_lease_documents(self, leases):
        for key, lease in leases.items():
            filename = f"{key}_signed_lease.pdf"
            LeaseDocument.all_objects.get_or_create(
                company=lease.company,
                lease=lease,
                category=LeaseDocument.Category.SIGNED_LEASE,
                defaults=dict(
                    file=ContentFile(FAKE_PDF_BYTES, name=filename),
                    original_filename=filename,
                    content_type="application/pdf",
                    file_size=len(FAKE_PDF_BYTES),
                ),
            )

    # -- compliance documents -----------------------------------------------------

    def _seed_compliance_documents(self, leases, today):
        cutoff_days = settings.COMPLIANCE_DEADLINE_DAYS
        within = timedelta(days=max(cutoff_days - 15, 1))
        outside = timedelta(days=cutoff_days + 150)

        fire_safety_lease = leases["active"]
        insurance_lease = leases["renewed"]
        inspection_lease = leases["expired"]

        fire_safety_specs = [
            (today + within, "FSC-2026-0142", "pass", "Annual inspection passed; extinguishers recharged."),
            (today + outside, "FSC-2026-0201", "pass", "Routine annual recheck, no issues found."),
            (
                today - timedelta(days=20),
                "FSC-2025-0099",
                "conditional",
                "Conditional pass pending sprinkler head replacement; re-inspection overdue.",
            ),
        ]
        for due, certificate_number, pass_fail, notes in fire_safety_specs:
            self._create_compliance_document(
                lease=fire_safety_lease,
                document_type=ComplianceDocument.DocumentType.FIRE_SAFETY_CERTIFICATE,
                expiry_date=due,
                extra_fields={
                    "inspection_date": (due - timedelta(days=365)).isoformat(),
                    "inspector_name": "Redline Fire Safety Inc.",
                    "certificate_number": certificate_number,
                    "next_inspection_due": due.isoformat(),
                    "pass_fail": pass_fail,
                    "notes": notes,
                },
                filename=f"{certificate_number}.pdf",
            )

        insurance_specs = [
            (today + within, "INS-88213", Decimal("2500000.00"), ["general_liability", "property_damage"]),
            (today + outside, "INS-88540", Decimal("1750000.00"), ["general_liability", "flood"]),
            (today - timedelta(days=45), "INS-87990", Decimal("2000000.00"), ["general_liability"]),
        ]
        for policy_end, policy_number, coverage_amount, coverage_types in insurance_specs:
            self._create_compliance_document(
                lease=insurance_lease,
                document_type=ComplianceDocument.DocumentType.INSURANCE_POLICY,
                expiry_date=policy_end,
                extra_fields={
                    "policy_number": policy_number,
                    "insurer": "Meridian Mutual Insurance",
                    "coverage_amount": str(coverage_amount),
                    "policy_start": (policy_end - timedelta(days=365)).isoformat(),
                    "policy_end": policy_end.isoformat(),
                    "coverage_types": coverage_types,
                },
                filename=f"{policy_number}.pdf",
            )

        inspection_specs = [
            (
                today + within,
                "INSP-4471",
                "satisfactory",
                [
                    {"area": "HVAC", "condition": "fair", "notes": "Filter due for replacement."},
                    {"area": "Plumbing", "condition": "good", "notes": ""},
                ],
            ),
            (
                today + outside,
                "INSP-5502",
                "good",
                [{"area": "Electrical", "condition": "good", "notes": "No issues found."}],
            ),
            (
                today - timedelta(days=10),
                "INSP-3390",
                "needs_attention",
                [
                    {
                        "area": "Roof",
                        "condition": "poor",
                        "notes": "Visible water intrusion near northeast corner.",
                    },
                    {"area": "Foundation", "condition": "fair", "notes": "Minor cracking, monitor."},
                ],
            ),
        ]
        for follow_up_due, inspector_id, overall_rating, findings in inspection_specs:
            self._create_compliance_document(
                lease=inspection_lease,
                document_type=ComplianceDocument.DocumentType.INSPECTION_REPORT,
                expiry_date=follow_up_due,
                extra_fields={
                    "inspector_id": inspector_id,
                    "inspection_date": (follow_up_due - timedelta(days=30)).isoformat(),
                    "findings": findings,
                    "overall_rating": overall_rating,
                    "follow_up_required": True,
                    "follow_up_due": follow_up_due.isoformat(),
                },
                filename=f"{inspector_id}.png",
            )

    def _create_compliance_document(self, lease, document_type, expiry_date, extra_fields, filename):
        # No natural key MongoDB itself can dedupe on, so idempotency is
        # enforced from the Postgres side: if a row for this (lease, type,
        # expiry_date) already exists, skip both writes entirely rather
        # than inserting an orphaned duplicate into Mongo.
        already_seeded = ComplianceDocument.all_objects.filter(
            lease=lease, document_type=document_type, expiry_date=expiry_date
        ).exists()
        if already_seeded:
            return

        mongo_document, _ = build_mongo_document(
            document_type, lease_id=lease.id, company_id=lease.company_id, extra_fields=extra_fields
        )
        inserted = get_compliance_collection().insert_one(mongo_document)

        is_pdf = filename.endswith(".pdf")
        file_bytes = FAKE_PDF_BYTES if is_pdf else FAKE_PNG_BYTES
        content_type = "application/pdf" if is_pdf else "image/png"

        ComplianceDocument.all_objects.create(
            company=lease.company,
            lease=lease,
            document_type=document_type,
            file=ContentFile(file_bytes, name=filename),
            original_filename=filename,
            content_type=content_type,
            file_size=len(file_bytes),
            expiry_date=expiry_date,
            mongo_document_id=str(inserted.inserted_id),
        )

    # -- maintenance requests -----------------------------------------------------

    def _seed_maintenance_requests(self, companies, tenants, units):
        acme = companies["acme"]
        jordan = tenants["jordan"]
        unit = units[("Sunset Apartments", "101")]
        staff = User.objects.get(username="staff_demo")

        specs = [
            ("Leaking kitchen faucet", MaintenanceRequest.Priority.LOW,
             MaintenanceRequest.Status.SUBMITTED, None, None),
            ("Broken thermostat", MaintenanceRequest.Priority.MEDIUM,
             MaintenanceRequest.Status.ACKNOWLEDGED, staff, None),
            ("AC unit not cooling", MaintenanceRequest.Priority.HIGH,
             MaintenanceRequest.Status.IN_PROGRESS, staff, None),
            ("Gas smell in hallway", MaintenanceRequest.Priority.URGENT,
             MaintenanceRequest.Status.COMPLETED, staff, timezone.now() - timedelta(days=2)),
            ("Squeaky door hinge", MaintenanceRequest.Priority.LOW,
             MaintenanceRequest.Status.CANCELLED, None, None),
        ]
        for title, priority, status, assigned_to, resolved_at in specs:
            MaintenanceRequest.all_objects.get_or_create(
                company=acme,
                tenant=jordan,
                unit=unit,
                title=title,
                defaults=dict(
                    description=f"Reported by {jordan.full_name}: {title.lower()}.",
                    priority=priority,
                    status=status,
                    assigned_to=assigned_to,
                    resolved_at=resolved_at,
                ),
            )
