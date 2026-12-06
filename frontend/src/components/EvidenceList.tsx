import type { CaseLocation, Evidence } from "../api";

interface Props {
  evidence: Evidence[];
  locations: CaseLocation[];
}

export default function EvidenceList({ evidence, locations }: Readonly<Props>) {
  if (evidence.length === 0) {
    return <p className="muted">Todavía no has descubierto evidencias.</p>;
  }
  const names = new Map(locations.map((l) => [l.id, l.name]));
  return (
    <ol className="evidence-list">
      {evidence.map((item, index) => (
        <li key={item.id} className="evidence-card">
          <strong className="evidence-label">{`Evidencia ${String(index + 1)}`}</strong>
          <p>{item.description}</p>
          <small className="muted">
            Lugar: {names.get(item.location_id) ?? "desconocido"}
          </small>
        </li>
      ))}
    </ol>
  );
}
