import type { CaseLocation } from "../api";

interface Props {
  locations: CaseLocation[];
  busyIds: ReadonlySet<string>;
  onInspect: (locationId: string) => void;
  closed?: boolean;
}

export default function LocationsPanel({
  locations,
  busyIds,
  onInspect,
  closed = false,
}: Readonly<Props>) {
  const inspectedCount = locations.filter((l) => l.inspected).length;
  return (
    <>
      <p className="muted location-counter">
        {`${String(inspectedCount)} de ${String(locations.length)} lugares inspeccionados`}
      </p>
      <ul className="location-list">
        {locations.map((location) => (
          <li key={location.id} className="location-card">
            <h4>{location.name}</h4>
            <p>{location.description}</p>
            {location.inspected ? (
              <span className="badge location-action">Inspeccionado</span>
            ) : (
              <button
                type="button"
                className="button location-action"
                disabled={closed || busyIds.size > 0}
                onClick={() => {
                  onInspect(location.id);
                }}
              >
                Inspeccionar {location.name}
              </button>
            )}
          </li>
        ))}
      </ul>
    </>
  );
}
