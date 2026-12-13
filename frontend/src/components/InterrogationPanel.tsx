import { useRef, useState } from "react";
import type { FormEvent } from "react";

import {
  ApiError,
  GENERIC_ERROR_MESSAGE,
  getConversation,
  sendMessage,
} from "../api";
import type { ConversationTurn, Suspect } from "../api";
import SuspectPortrait from "./SuspectPortrait";

const MAX_MESSAGE_LENGTH = 500;

interface Props {
  gameId: string;
  suspects: Suspect[];
  closed?: boolean;
}

interface History {
  turns: ConversationTurn[];
  turnLimit: number;
  turnsRemaining: number;
}

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR_MESSAGE;
}

function byIndex(turns: ConversationTurn[]): ConversationTurn[] {
  return [...turns].sort((a, b) => a.index - b.index);
}

export default function InterrogationPanel({
  gameId,
  suspects,
  closed = false,
}: Readonly<Props>) {
  const [selectedId, setSelectedId] = useState<string | null>(null);
  const [histories, setHistories] = useState<Record<string, History>>({});
  const [drafts, setDrafts] = useState<Record<string, string>>({});
  const [errors, setErrors] = useState<Record<string, string | null>>({});
  const [sending, setSending] = useState<Record<string, boolean>>({});
  const [loading, setLoading] = useState<Record<string, boolean>>({});
  const inFlight = useRef<Set<string>>(new Set());

  const selected = suspects.find((s) => s.id === selectedId) ?? null;

  function setError(id: string, message: string | null) {
    setErrors((prev) => ({ ...prev, [id]: message }));
  }

  function select(id: string) {
    setSelectedId(id);
    if (histories[id] !== undefined || inFlight.current.has(`load:${id}`)) {
      return;
    }
    inFlight.current.add(`load:${id}`);
    setError(id, null);
    setLoading((prev) => ({ ...prev, [id]: true }));
    getConversation(gameId, id)
      .then((conversation) => {
        setHistories((prev) => ({
          ...prev,
          [id]: {
            turns: byIndex(conversation.turns),
            turnLimit: conversation.turn_limit,
            turnsRemaining: conversation.turns_remaining,
          },
        }));
      })
      .catch((error: unknown) => {
        setError(id, errorMessage(error));
      })
      .finally(() => {
        inFlight.current.delete(`load:${id}`);
        setLoading((prev) => ({ ...prev, [id]: false }));
      });
  }

  function anySendInFlight(): boolean {
    return [...inFlight.current].some((key) => key.startsWith("send:"));
  }

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (selected === null) return;
    const id = selected.id;
    const history = histories[id];
    const message = drafts[id] ?? "";
    if (
      closed ||
      history === undefined ||
      history.turnsRemaining <= 0 ||
      message.trim() === "" ||
      anySendInFlight()
    ) {
      return;
    }
    inFlight.current.add(`send:${id}`);
    setError(id, null);
    setSending((prev) => ({ ...prev, [id]: true }));
    sendMessage(gameId, id, message)
      .then((turn) => {
        setHistories((prev) => {
          const current = prev[id];
          if (current === undefined) return prev;
          return {
            ...prev,
            [id]: {
              ...current,
              turns: byIndex([
                ...current.turns,
                {
                  index: turn.index,
                  player_message: turn.player_message,
                  suspect_reply: turn.suspect_reply,
                },
              ]),
              turnsRemaining: turn.turns_remaining,
            },
          };
        });
        setDrafts((prev) => ({ ...prev, [id]: "" }));
      })
      .catch((error: unknown) => {
        setError(id, errorMessage(error));
      })
      .finally(() => {
        inFlight.current.delete(`send:${id}`);
        setSending((prev) => ({ ...prev, [id]: false }));
      });
  }

  const history = selected === null ? undefined : histories[selected.id];
  const draft = selected === null ? "" : (drafts[selected.id] ?? "");
  const isSending = selected !== null && sending[selected.id] === true;
  const isLoading = selected !== null && loading[selected.id] === true;
  const error = selected === null ? null : (errors[selected.id] ?? null);
  const limitReached = history !== undefined && history.turnsRemaining <= 0;
  const anySending = Object.values(sending).some(Boolean);
  const busySuspect = suspects.find((s) => sending[s.id] === true);
  const otherBusy =
    busySuspect !== undefined && busySuspect.id !== selected?.id
      ? busySuspect
      : undefined;
  const canSend =
    !closed &&
    history !== undefined &&
    !limitReached &&
    !anySending &&
    draft.trim() !== "";

  return (
    <section aria-label="Interrogatorio" className="interrogation">
      <h3>Interrogatorio</h3>
      {closed && (
        <p className="muted">
          La investigación está cerrada: ya no se pueden enviar mensajes.
        </p>
      )}
      <ul className="interrogation-suspects">
        {suspects.map((suspect) => (
          <li key={suspect.id}>
            <button
              type="button"
              className="button interrogation-suspect"
              aria-pressed={suspect.id === selectedId}
              onClick={() => {
                select(suspect.id);
              }}
            >
              <strong>{suspect.name}</strong>
              <span className="muted"> {suspect.role}</span>
            </button>
          </li>
        ))}
      </ul>

      <div
        className="interrogation-room"
        aria-hidden="true"
        data-name={selected?.name}
        data-role={selected?.role}
      >
        {selected !== null && <SuspectPortrait name={selected.name} />}
      </div>

      {selected !== null && (
        <div className="interrogation-conversation">
          <div className="transcript">
            {isLoading && (
              <output className="muted">Cargando la conversación…</output>
            )}

            {history !== undefined && (
              <>
                <ol
                  aria-label={`Conversación con ${selected.name}`}
                  className="conversation"
                >
                  {history.turns.map((turn) => (
                    <li key={turn.index} className="conversation-turn">
                      <p className="turn-player">
                        <span className="evidence-label">Tú</span>
                        {turn.player_message}
                      </p>
                      <p className="turn-suspect">
                        <span className="evidence-label">{selected.name}</span>
                        {turn.suspect_reply}
                      </p>
                    </li>
                  ))}
                </ol>
                {history.turns.length === 0 && (
                  <p className="muted">
                    Todavía no has hecho preguntas a este sospechoso.
                  </p>
                )}
                <p className="meta">
                  {`Preguntas restantes: ${history.turnsRemaining}`}
                </p>
              </>
            )}

            {limitReached && (
              <p className="muted">
                {`Has alcanzado el máximo de ${history.turnLimit} preguntas a este sospechoso. Su conversación sigue disponible.`}
              </p>
            )}
          </div>

          {history !== undefined && (
            <form onSubmit={submit} className="interrogation-form">
              <label htmlFor="interrogation-message">Tu pregunta</label>
              <textarea
                id="interrogation-message"
                rows={3}
                maxLength={MAX_MESSAGE_LENGTH}
                value={draft}
                onChange={(event) => {
                  const value = event.target.value;
                  setDrafts((prev) => ({ ...prev, [selected.id]: value }));
                }}
              />
              <p className="muted">{`${draft.length}/${MAX_MESSAGE_LENGTH}`}</p>
              <div className="actions">
                <button
                  type="submit"
                  className="button primary"
                  disabled={!canSend}
                >
                  Enviar pregunta
                </button>
              </div>
            </form>
          )}

          {isSending && (
            <output className="muted">Esperando la respuesta…</output>
          )}

          {otherBusy !== undefined && (
            <output className="muted">
              {`Hay un interrogatorio en curso con ${otherBusy.name}. Espera su respuesta para enviar otra pregunta.`}
            </output>
          )}

          {error !== null && (
            <p role="alert" className="error-message">
              {error}
            </p>
          )}
        </div>
      )}
    </section>
  );
}
