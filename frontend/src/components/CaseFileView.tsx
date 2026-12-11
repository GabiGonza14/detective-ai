import { useState } from "react";

import type { AccusationResult, CaseFile, Evidence } from "../api";
import AccusationForm from "./AccusationForm";
import EvidenceList from "./EvidenceList";
import InterrogationPanel from "./InterrogationPanel";
import HintPanel from "./HintPanel";
import { LEVEL_LABELS } from "./LevelSelector";
import LocationsPanel from "./LocationsPanel";
import NotesPanel from "./NotesPanel";
import ResultView from "./ResultView";

interface Props {
  caseFile: CaseFile;
  evidence: Evidence[];
  busyIds: ReadonlySet<string>;
  inspectError: string | null;
  result: AccusationResult | null;
  onInspect: (locationId: string) => void;
  onAccused: (result: AccusationResult) => void;
  onNew: () => void;
}

export default function CaseFileView({
  caseFile,
  evidence,
  busyIds,
  inspectError,
  result,
  onInspect,
  onAccused,
  onNew,
}: Readonly<Props>) {
  const [accusing, setAccusing] = useState(false);
  const [hintsUsed, setHintsUsed] = useState<number | undefined>(undefined);
  const closed = caseFile.closed;
  return (
    <article className="panel case-file">
      <header className="case-header">
        <h2>{caseFile.title}</h2>
        <p className="meta">
          <span>Hora del hallazgo:</span> <time>{caseFile.discovery_time}</time>
        </p>
        {caseFile.level !== undefined && (
          <p className="meta">{`Nivel: ${LEVEL_LABELS[caseFile.level] ?? caseFile.level}`}</p>
        )}
        {caseFile.origin === "template" && (
          <p className="badge">Caso por plantillas</p>
        )}
      </header>

      {closed && result !== null && (
        <ResultView result={result} hintsUsed={hintsUsed} />
      )}

      <div className="case-board case-board-people">
        <section className="case-victim">
          <h3>Víctima</h3>
          <p>
            <strong>{caseFile.victim.name}</strong>{" "}
            <span className="muted">({caseFile.victim.relation})</span>
          </p>
          <p>{caseFile.victim.description}</p>
        </section>

        <section className="case-item">
          <h3>Objeto robado</h3>
          <p>
            <strong>{caseFile.stolen_item.name}</strong>
          </p>
          <p>{caseFile.stolen_item.description}</p>
        </section>

        <section className="case-suspects">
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
      </div>

      <InterrogationPanel
        gameId={caseFile.game_id}
        suspects={caseFile.suspects}
        closed={closed}
      />

      <div className="case-desk">
        <NotesPanel gameId={caseFile.game_id} closed={closed} />

        <HintPanel
          gameId={caseFile.game_id}
          closed={closed}
          onChange={setHintsUsed}
        />
      </div>

      <div className="case-board case-board-field">
        <section className="case-locations">
          <h3>Lugares</h3>
          {closed && (
            <p className="muted">
              La investigación está cerrada: ya no se pueden inspeccionar lugares.
            </p>
          )}
          <LocationsPanel
            locations={caseFile.locations}
            busyIds={busyIds}
            onInspect={onInspect}
            closed={closed}
          />
          {inspectError !== null && (
            <p role="alert" className="error-message">
              {inspectError}
            </p>
          )}
        </section>

        <section className="case-evidence">
          <h3>Evidencias descubiertas</h3>
          <EvidenceList evidence={evidence} locations={caseFile.locations} />
        </section>
      </div>

      {!closed && accusing && (
        <AccusationForm
          gameId={caseFile.game_id}
          suspects={caseFile.suspects}
          evidence={evidence}
          onResult={onAccused}
          onCancel={() => {
            setAccusing(false);
          }}
        />
      )}

      <div className="actions">
        {!closed && !accusing && (
          <button
            type="button"
            className="button primary"
            onClick={() => {
              setAccusing(true);
            }}
          >
            Acusar
          </button>
        )}
        <button type="button" className="button" onClick={onNew}>
          Nueva investigación
        </button>
      </div>
    </article>
  );
}
