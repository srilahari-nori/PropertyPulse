import { Link } from "react-router-dom";

export default function PropertyCard({ property }) {
  return (
    <Link to={`/properties/${property.id}`} className="card card-link">
      <h3>{property.name}</h3>
      <p className="page-subtitle">
        {property.address_line1}, {property.city}, {property.state}
      </p>
      <div
        style={{
          display: "flex",
          justifyContent: "space-between",
          alignItems: "center",
          marginTop: "var(--space-md)",
        }}
      >
        <span className="badge badge-neutral" style={{ textTransform: "capitalize" }}>
          {property.property_type?.replaceAll("_", " ")}
        </span>
        <span className="page-subtitle">{property.unit_count ?? 0} units</span>
      </div>
    </Link>
  );
}
