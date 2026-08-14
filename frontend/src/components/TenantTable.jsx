export default function TenantTable({ tenants }) {
  if (tenants.length === 0) {
    return <p className="page-subtitle">No tenants yet.</p>;
  }

  return (
    <table>
      <thead>
        <tr>
          <th>Name</th>
          <th>Email</th>
          <th>Phone</th>
          <th>Portal access</th>
        </tr>
      </thead>
      <tbody>
        {tenants.map((tenant) => (
          <tr key={tenant.id}>
            <td>{tenant.full_name}</td>
            <td>{tenant.email}</td>
            <td>{tenant.phone || "—"}</td>
            <td>
              {/* tenant.user is null unless a login account has been
                  granted (apps/tenants/models.py's Tenant.user) — this
                  is the ONLY place that fact is surfaced in the UI. */}
              <span className={`badge ${tenant.user ? "badge-success" : "badge-neutral"}`}>
                {tenant.user ? "Enabled" : "Not enabled"}
              </span>
            </td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}
