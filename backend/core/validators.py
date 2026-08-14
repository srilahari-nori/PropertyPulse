import os
import uuid

import magic
from django.conf import settings
from django.core.exceptions import ValidationError


def validate_upload_file(uploaded_file):
    """
    Shared validation for every file upload in the project — lease PDFs
    (apps/leases) and compliance certificates (apps/compliance) both use
    this exact function, so the security rules can't drift between the
    two upload paths. Two checks:

    1. Size, against settings.MAX_UPLOAD_SIZE_MB (configurable via env).
    2. REAL content type, sniffed from the file's actual bytes via
       python-magic/libmagic — never trusted from the filename extension
       or the client-supplied Content-Type header, either of which a
       malicious upload could lie about (e.g. renaming a script to
       "cert.pdf" or setting Content-Type: application/pdf on a non-PDF).
    """
    max_bytes = settings.MAX_UPLOAD_SIZE_MB * 1024 * 1024
    if uploaded_file.size > max_bytes:
        raise ValidationError(
            f"File too large ({uploaded_file.size / (1024 * 1024):.1f} MB). "
            f"Maximum allowed is {settings.MAX_UPLOAD_SIZE_MB} MB."
        )

    # Read just enough bytes to sniff the type, then rewind — whatever
    # reads the file next (Django's storage backend, saving it to disk)
    # still needs to read it from the start.
    file_head = uploaded_file.read(2048)
    uploaded_file.seek(0)
    detected_type = magic.from_buffer(file_head, mime=True)

    if detected_type not in settings.ALLOWED_UPLOAD_CONTENT_TYPES:
        raise ValidationError(
            f"Unsupported file type '{detected_type}'. Allowed types: "
            f"{', '.join(settings.ALLOWED_UPLOAD_CONTENT_TYPES)}."
        )


def sanitize_filename(filename):
    """
    Strips directory components and anything but a safe character set
    from a client-supplied filename before it's used to build a path on
    disk. Closes the classic path-traversal bypass — a filename like
    "../../../etc/passwd" or "..\\..\\config" trying to make Django write
    outside the intended upload directory. os.path.basename() alone
    handles the directory-traversal part; the character whitelist after
    it additionally strips anything else that could be exploited or just
    cause cross-filesystem problems (null bytes, control characters).
    """
    filename = os.path.basename(filename)
    safe_chars = "-_. ()"
    cleaned = "".join(c for c in filename if c.isalnum() or c in safe_chars)
    return cleaned.strip() or "unnamed_file"


def build_upload_path(instance, filename, subdirectory):
    """
    Shared upload_to logic, parameterised by subdirectory so both
    LeaseDocument and ComplianceDocument use the identical scheme:

        media/<subdirectory>/<company_id>/<uuid>_<sanitized-filename>

    The uuid4 prefix prevents filename collisions (two different tenants
    both uploading a file called "lease.pdf" would otherwise overwrite
    each other on disk) without needing to reject legitimate duplicate
    names. The company_id segment mirrors the database-level tenant
    isolation onto the filesystem layout too, purely for operational
    clarity (e.g. an ops engineer browsing the media volume can see the
    boundary directly) — it is NOT itself a security control; the actual
    isolation is still enforced by TenantAwareManager at the database
    layer, same as everywhere else.
    """
    safe_name = sanitize_filename(filename)
    return f"{subdirectory}/{instance.company_id}/{uuid.uuid4().hex}_{safe_name}"
