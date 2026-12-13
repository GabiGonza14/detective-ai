import { useEffect, useRef, useState } from "react";

import type { AccusationResult, CaseFile, Evidence } from "../api";
import AccusationForm from "./AccusationForm";
import EvidenceList from "./EvidenceList";
import InterrogationPanel from "./InterrogationPanel";
import HintPanel from "./HintPanel";
import { LEVEL_LABELS } from "./LevelSelector";
import LocationsPanel from "./LocationsPanel";
import NotesPanel from "./NotesPanel";
import ResultView from "./ResultView";
import SuspectPortrait from "./SuspectPortrait";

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

type SceneId =
  | "office"
  | "file"
  | "interrogation"
  | "locations"
  | "evidence"
  | "notebook"
  | "accusation"
  | "results";

const SCENES: ReadonlyArray<{ id: SceneId; label: string }> = [
  { id: "office", label: "Oficina" },
  { id: "file", label: "Expediente" },
  { id: "interrogation", label: "Interrogatorio" },
  { id: "locations", label: "Lugares" },
  { id: "evidence", label: "Evidencias" },
  { id: "notebook", label: "Cuaderno y pistas" },
  { id: "accusation", label: "Acusación" },
  { id: "results", label: "Resultados" },
];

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
  const closed = caseFile.closed;
  const hasResult = closed && result !== null;
  const [scene, setScene] = useState<SceneId>(hasResult ? "results" : "office");
  const [hintsUsed, setHintsUsed] = useState<number | undefined>(undefined);
  const stageRef = useRef<HTMLDivElement>(null);
  const inspectedCount = caseFile.locations.filter((l) => l.inspected).length;

  const navRef = useRef<HTMLElement>(null);
  const focusNav = useRef(false);

  useEffect(() => {
    if (stageRef.current !== null) stageRef.current.scrollTop = 0;
    if (focusNav.current) {
      focusNav.current = false;
      navRef.current?.querySelector<HTMLElement>('[aria-current="page"]')?.focus();
    }
  }, [scene]);

  const isDisabled = (id: SceneId): boolean =>
    (id === "accusation" && closed) || (id === "results" && !hasResult);

  const shortcuts: { target: SceneId; label: string; show: boolean }[] = [
    { target: "file", label: "Abrir el expediente", show: true },
    { target: "interrogation", label: "Ir a la sala de interrogatorio", show: true },
    { target: "locations", label: "Revisar el plano de los lugares", show: true },
    { target: "evidence", label: "Ver el tablero de evidencias", show: true },
    { target: "notebook", label: "Abrir el cuaderno", show: true },
    { target: "accusation", label: "Redactar la acusación", show: !closed },
    { target: "results", label: "Leer el periódico", show: hasResult },
  ];

  return (
    <article className="panel case-file case-scenes">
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
        <button type="button" className="button case-new" onClick={onNew}>
          Nueva investigación
        </button>
      </header>

      <nav
        aria-label="Escenas de la investigación"
        className="scene-nav"
        ref={navRef}
      >
        {SCENES.map(({ id, label }) => (
          <button
            key={id}
            type="button"
            className={`scene-link scene-link-${id}`}
            aria-current={scene === id ? "page" : undefined}
            disabled={isDisabled(id)}
            onClick={() => {
              setScene(id);
            }}
          >
            <span className="scene-icon" aria-hidden="true" />
            <span className="scene-label">{label}</span>
            {id === "evidence" && evidence.length > 0 && (
              <span className="scene-badge" aria-hidden="true">
                {evidence.length}
              </span>
            )}
          </button>
        ))}
      </nav>

      <div className="scene-stage" ref={stageRef}>
        <div className="scene scene-office" hidden={scene !== "office"}>
          <div className="office-desk">
            <div className="office-art" aria-hidden="true" />
            {shortcuts
              .filter((shortcut) => shortcut.show)
              .map((shortcut) => (
                <button
                  key={shortcut.target}
                  type="button"
                  className={`office-spot office-spot-${shortcut.target}`}
                  onClick={() => {
                    focusNav.current = true;
                    setScene(shortcut.target);
                  }}
                >
                  {shortcut.label}
                </button>
              ))}
          </div>
          <section className="office-summary" aria-labelledby="office-summary-title">
            <h3 id="office-summary-title">
              {closed ? "Caso cerrado" : "Caso en curso"}
            </h3>
            <p>
              Víctima: <strong>{caseFile.victim.name}</strong>
            </p>
            <p>
              Objeto robado: <strong>{caseFile.stolen_item.name}</strong>
            </p>
            <ul>
              <li>
                {`Lugares inspeccionados: ${String(inspectedCount)}/${String(caseFile.locations.length)}`}
              </li>
              <li>{`Evidencias: ${String(evidence.length)}`}</li>
            </ul>
          </section>
        </div>

        <div className="scene scene-file" hidden={scene !== "file"}>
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
                    <SuspectPortrait name={suspect.name} />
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
        </div>

        <div className="scene scene-interrogation" hidden={scene !== "interrogation"}>
          <InterrogationPanel
            gameId={caseFile.game_id}
            suspects={caseFile.suspects}
            closed={closed}
          />
        </div>

        <div className="scene scene-locations" hidden={scene !== "locations"}>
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
        </div>

        <div className="scene scene-evidence" hidden={scene !== "evidence"}>
          <section className="case-evidence">
            <h3>Evidencias descubiertas</h3>
            <EvidenceList evidence={evidence} locations={caseFile.locations} />
          </section>
        </div>

        <div className="scene scene-notebook" hidden={scene !== "notebook"}>
          <div className="case-desk">
            <NotesPanel gameId={caseFile.game_id} closed={closed} />

            <HintPanel
              gameId={caseFile.game_id}
              closed={closed}
              onChange={setHintsUsed}
            />
          </div>
        </div>

        <div className="scene scene-accusation" hidden={scene !== "accusation"}>
          <div className="accusation-desk">
            {!closed && scene === "accusation" && (
              <AccusationForm
                gameId={caseFile.game_id}
                suspects={caseFile.suspects}
                evidence={evidence}
                onResult={(accusation) => {
                  onAccused(accusation);
                  setScene("results");
                }}
                onCancel={() => {
                  setScene("office");
                }}
              />
            )}
          </div>
        </div>

        <div className="scene scene-results" hidden={scene !== "results"}>
          <div className="result-desk">
            {closed && result !== null && (
              <ResultView result={result} hintsUsed={hintsUsed} />
            )}
          </div>
        </div>
      </div>
    </article>
  );
}
