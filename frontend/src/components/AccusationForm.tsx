import { useEffect, useRef, useState } from "react";
import type { FormEvent } from "react";

import {
  ApiError,
  GENERIC_ERROR_MESSAGE,
  fetchMotives,
  getAccusation,
  submitAccusation,
} from "../api";
import type { AccusationResult, Evidence, Motive, Suspect } from "../api";
import SuspectPortrait from "./SuspectPortrait";

const MAX_EVIDENCE = 5;
const MAX_REASONING_LENGTH = 1000;

interface Props {
  gameId: string;
  suspects: Suspect[];
  evidence: Evidence[];
  onResult: (result: AccusationResult) => void;
  onCancel: () => void;
}

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR_MESSAGE;
}

export default function AccusationForm({
  gameId,
  suspects,
  evidence,
  onResult,
  onCancel,
}: Readonly<Props>) {
  const [motives, setMotives] = useState<Motive[] | null>(null);
  const [motivesError, setMotivesError] = useState<string | null>(null);
  const [suspectId, setSuspectId] = useState("");
  const [motiveId, setMotiveId] = useState("");
  const [selected, setSelected] = useState<ReadonlySet<string>>(new Set());
  const [reasoning, setReasoning] = useState("");
  const [confirmed, setConfirmed] = useState(false);
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const inFlight = useRef(false);

  useEffect(() => {
    let cancelled = false;
    fetchMotives().then(
      (list) => {
        if (!cancelled) setMotives(list);
      },
      (error_: unknown) => {
        if (!cancelled) setMotivesError(errorMessage(error_));
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  const complete =
    suspectId !== "" &&
    motiveId !== "" &&
    selected.size >= 1 &&
    reasoning.trim() !== "" &&
    confirmed;
  const canSubmit = complete && !submitting;

  function toggleEvidence(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) {
        next.delete(id);
      } else if (next.size < MAX_EVIDENCE) {
        next.add(id);
      }
      return next;
    });
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (!canSubmit || inFlight.current) return;
    inFlight.current = true;
    setError(null);
    setSubmitting(true);
    submitAccusation(gameId, {
      suspect_id: suspectId,
      motive_id: motiveId,
      evidence_ids: [...selected],
      reasoning: reasoning.trim(),
    })
      .catch((error_: unknown) => {
        if (error_ instanceof ApiError && error_.code === "GAME_CLOSED") {
          return getAccusation(gameId);
        }
        throw error_;
      })
      .then(
        (result) => {
          onResult(result);
        },
        (error_: unknown) => {
          inFlight.current = false;
          setSubmitting(false);
          setError(errorMessage(error_));
        },
      );
  }

  return (
    <form
      aria-label="Acusación final"
      className="accusation-form"
      onSubmit={submit}
    >
      <h3>Acusación final</h3>

      <fieldset>
        <legend>Culpable</legend>
        {suspects.map((suspect) => (
          <label key={suspect.id} className="accusation-option">
            <input
              type="radio"
              name="accusation-suspect"
              value={suspect.id}
              checked={suspectId === suspect.id}
              onChange={() => {
                setSuspectId(suspect.id);
              }}
            />
            <SuspectPortrait name={suspect.name} />
            {suspect.name}
          </label>
        ))}
      </fieldset>

      <div>
        <label htmlFor="accusation-motive">Motivo</label>
        <select
          id="accusation-motive"
          value={motiveId}
          onChange={(event) => {
            setMotiveId(event.target.value);
          }}
        >
          <option value="">Elige un motivo</option>
          {(motives ?? []).map((motive) => (
            <option key={motive.id} value={motive.id}>
              {motive.label}
            </option>
          ))}
        </select>
        {motives === null && motivesError === null && (
          <p className="muted">Cargando los motivos…</p>
        )}
        {motivesError !== null && (
          <p role="alert" className="error-message">
            {motivesError}
          </p>
        )}
      </div>

      <fieldset>
        <legend>{`Evidencias que sustentan tu acusación (máximo ${String(MAX_EVIDENCE)})`}</legend>
        {evidence.map((item) => {
          const checked = selected.has(item.id);
          return (
            <label key={item.id} className="accusation-option">
              <input
                type="checkbox"
                checked={checked}
                disabled={!checked && selected.size >= MAX_EVIDENCE}
                onChange={() => {
                  toggleEvidence(item.id);
                }}
              />
              {item.description}
            </label>
          );
        })}
      </fieldset>
      {evidence.length === 0 && (
        <output className="muted">
          Todavía no has descubierto evidencias. Inspecciona lugares para poder
          sustentar tu acusación.
        </output>
      )}

      <div>
        <label htmlFor="accusation-reasoning">Tu razonamiento</label>
        <textarea
          id="accusation-reasoning"
          rows={5}
          maxLength={MAX_REASONING_LENGTH}
          value={reasoning}
          onChange={(event) => {
            setReasoning(event.target.value);
          }}
        />
        <p className="muted">{`${String(reasoning.length)}/${String(MAX_REASONING_LENGTH)}`}</p>
      </div>

      <label className="accusation-option">
        <input
          type="checkbox"
          checked={confirmed}
          onChange={(event) => {
            setConfirmed(event.target.checked);
          }}
        />
        <span> Entiendo que mi acusación es única e irreversible.</span>
      </label>

      {submitting && (
        <output className="muted">Evaluando tu acusación…</output>
      )}

      {error !== null && (
        <p role="alert" className="error-message">
          {error}
        </p>
      )}

      <div className="actions">
        <button type="submit" className="button primary" disabled={!canSubmit}>
          Presentar acusación
        </button>
        <button type="button" className="button" onClick={onCancel}>
          Cancelar
        </button>
      </div>
    </form>
  );
}
