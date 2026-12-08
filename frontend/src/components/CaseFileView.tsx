import type { CaseFile, Evidence } from "../api";
import EvidenceList from "./EvidenceList";
import InterrogationPanel from "./InterrogationPanel";
import LocationsPanel from "./LocationsPanel";

interface Props {
  caseFile: CaseFile;
  evidence: Evidence[];
  busyIds: ReadonlySet<string>;
  inspectError: string | null;
  onInspect: (locationId: string) => void;
  onNew: () => void;
}

export default function CaseFileView({
  caseFile,
  evidence,
  busyIds,
  inspectError,
  onInspect,
  onNew,
}: Readonly<Props>) {
  return (
    <article className="panel case-file">
      <header className="case-header">
        <h2>{caseFile.title}</h2>
        <p className="meta">
          <span>Hora del hallazgo:</span> <time>{caseFile.discovery_time}</time>
        </p>
        {caseFile.origin === "template" && (
          <p className="badge">Caso por plantillas</p>
        )}
      </header>

      <section>
        <h3>Víctima</h3>
        <p>
          <strong>{caseFile.victim.name}</strong>{" "}
          <span className="muted">({caseFile.victim.relation})</span>
        </p>
        <p>{caseFile.victim.description}</p>
      </section>

      <section>
        <h3>Objeto robado</h3>
        <p>
          <strong>{caseFile.stolen_item.name}</strong>
        </p>
        <p>{caseFile.stolen_item.description}</p>
      </section>

      <section>
        <h3>Sospechosos</h3>
        <ul className="suspect-list">
          {caseFile.suspects.map((suspect) => (
            <li key={suspect.id} className="suspect-card">
              <p>
                <strong>{suspect.name}</strong>{" "}
                <span className="muted">({suspect.role})</span>
              </p>
              <p>{suspect.description}</p>
            </li>
          ))}
        </ul>
      </section>

      <InterrogationPanel
        gameId={caseFile.game_id}
        suspects={caseFile.suspects}
      />

      <section>
        <h3>Lugares</h3>
        <LocationsPanel
          locations={caseFile.locations}
          busyIds={busyIds}
          onInspect={onInspect}
        />
        {inspectError !== null && (
          <p role="alert" className="error-message">
            {inspectError}
          </p>
        )}
      </section>

      <section>
        <h3>Evidencias descubiertas</h3>
        <EvidenceList evidence={evidence} locations={caseFile.locations} />
      </section>

      <div className="actions">
        <button type="button" className="button" onClick={onNew}>
          Nueva investigación
        </button>
      </div>
    </article>
  );
}
