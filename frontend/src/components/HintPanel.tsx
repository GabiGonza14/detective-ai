import { useEffect, useRef, useState } from "react";
import type { CSSProperties } from "react";

import {
  ApiError,
  GENERIC_ERROR_MESSAGE,
  isNotFound,
  listHints,
  requestHint,
} from "../api";
import type { HintsState } from "../api";

interface Props {
  gameId: string;
  closed?: boolean;
  onChange?: (hintsUsed: number) => void;
}

type Load = "loading" | "ready" | "failed" | "hidden";

function errorMessage(error: unknown): string {
  return error instanceof ApiError ? error.message : GENERIC_ERROR_MESSAGE;
}

export default function HintPanel({
  gameId,
  closed = false,
  onChange,
}: Readonly<Props>) {
  const [load, setLoad] = useState<Load>("loading");
  const [state, setState] = useState<HintsState>({
    hints: [],
    limit: 0,
    remaining: 0,
  });
  const [error, setError] = useState<string | null>(null);
  const [busy, setBusy] = useState(false);
  const [closedLocally, setClosedLocally] = useState(false);
  const inFlight = useRef(false);
  const onChangeRef = useRef(onChange);
  onChangeRef.current = onChange;

  useEffect(() => {
    let cancelled = false;
    listHints(gameId).then(
      (result) => {
        if (cancelled) return;
        setState(result);
        setLoad("ready");
        onChangeRef.current?.(result.hints.length);
      },
      (error_: unknown) => {
        if (cancelled) return;
        if (isNotFound(error_)) {
          setLoad("hidden");
          return;
        }
        setError(errorMessage(error_));
        setLoad("failed");
      },
    );
    return () => {
      cancelled = true;
    };
  }, [gameId]);

  function ask() {
    if (inFlight.current || closed || state.remaining <= 0) return;
    inFlight.current = true;
    setBusy(true);
    setError(null);
    requestHint(gameId)
      .then((hint) => {
        const hints = [...state.hints, { index: hint.index, text: hint.text }];
        setState({ ...state, hints, remaining: hint.remaining });
        onChangeRef.current?.(hints.length);
      })
      .catch(async (error_: unknown) => {
        setError(errorMessage(error_));
        if (error_ instanceof ApiError && error_.code === "GAME_CLOSED") {
          setClosedLocally(true);
        }
        if (
          error_ instanceof ApiError &&
          (error_.code === "HINT_LIMIT_REACHED" ||
            error_.code === "GAME_CLOSED")
        ) {
          // The counter was stale: reload it and keep the 409 message.
          try {
            const fresh = await listHints(gameId);
            setState(fresh);
            onChangeRef.current?.(fresh.hints.length);
          } catch {
            // Keep the current state and the 409 message.
          }
        }
      })
      .finally(() => {
        inFlight.current = false;
        setBusy(false);
      });
  }

  if (load === "hidden") return null;

  const hints = [...state.hints].sort((a, b) => a.index - b.index);
  const noHintsLevel = state.limit === 0;
  // Drives the decorative counter of used hint slots on the envelope.
  const meter = {
    "--hints-used": hints.length,
    "--hints-limit": state.limit,
  } as CSSProperties;

  return (
    <section aria-label="Pistas" className="hint-panel" style={meter}>
      <h3>Pistas</h3>
      {load === "loading" && <p className="muted">Cargando pistas…</p>}
      {load === "ready" && noHintsLevel && (
        <p className="muted">Este nivel no tiene pistas</p>
      )}
      {load === "ready" && !noHintsLevel && hints.length === 0 && (
        <p className="muted">Todavía no has pedido pistas.</p>
      )}
      {load === "ready" && hints.length > 0 && (
        <ol aria-label="Pistas obtenidas">
          {hints.map((hint) => (
            <li key={hint.index}>{hint.text}</li>
          ))}
        </ol>
      )}
      {load === "ready" && !closed && !closedLocally && !noHintsLevel && (
        <button
          type="button"
          className="button"
          disabled={busy || state.remaining <= 0}
          onClick={ask}
        >
          {`Pedir pista (${String(state.remaining)} restantes)`}
        </button>
      )}
      {error !== null && (
        <p role="alert" className="error-message">
          {error}
        </p>
      )}
    </section>
  );
}
