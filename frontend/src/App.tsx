import { useCallback, useEffect, useRef, useState } from "react";

import {
  ApiError,
  GENERIC_ERROR_MESSAGE,
  createGame,
  fetchLevels,
  getAccusation,
  getGame,
  inspectLocation,
  listEvidence,
  isNotFound,
  listGames,
} from "./api";
import type {
  AccusationResult,
  CaseFile,
  Evidence,
  GameSummary,
  Level,
} from "./api";
import CaseFileView from "./components/CaseFileView";
import ErrorView from "./components/ErrorView";
import GameList from "./components/GameList";
import GeneratingView from "./components/GeneratingView";
import LevelSelector from "./components/LevelSelector";
import { navigate, useRoute } from "./router";

const RETRYABLE_CODES: ReadonlySet<string> = new Set([
  "AI_UNAVAILABLE",
  "GENERATION_TIMEOUT",
  "GENERATION_FAILED",
  "GENERATION_IN_PROGRESS",
  "CLIENT_TIMEOUT",
  "NETWORK_ERROR",
]);

interface Failure {
  message: string;
  retryable: boolean;
}

function toFailure(error: unknown): Failure {
  if (error instanceof ApiError) {
    return { message: error.message, retryable: RETRYABLE_CODES.has(error.code) };
  }
  return { message: GENERIC_ERROR_MESSAGE, retryable: false };
}

function goHome(): void {
  navigate("/");
}

function HomeView() {
  const [levels, setLevels] = useState<Level[] | null>(null);
  const [levelsError, setLevelsError] = useState<Failure | null>(null);
  const [loadKey, setLoadKey] = useState(0);
  const [games, setGames] = useState<GameSummary[] | null>(null);
  const [gamesLoading, setGamesLoading] = useState(true);
  const [gamesError, setGamesError] = useState<string | null>(null);
  const [generating, setGenerating] = useState(false);
  const [failure, setFailure] = useState<Failure | null>(null);
  const mounted = useRef(true);
  const lastLevel = useRef<string | null>(null);

  useEffect(() => {
    mounted.current = true;
    return () => {
      mounted.current = false;
    };
  }, []);

  useEffect(() => {
    let cancelled = false;
    fetchLevels().then(
      (result) => {
        if (cancelled) return;
        setLevels(result);
        setLevelsError(null);
      },
      (error: unknown) => {
        if (cancelled) return;
        setLevelsError(toFailure(error));
      },
    );
    return () => {
      cancelled = true;
    };
  }, [loadKey]);

  useEffect(() => {
    let cancelled = false;
    // The saved list is optional: a failure leaves it hidden and never blocks the levels.
    listGames().then(
      (result) => {
        if (cancelled) return;
        setGames(result);
        setGamesLoading(false);
      },
      (error: unknown) => {
        if (cancelled) return;
        setGamesLoading(false);
        if (!isNotFound(error)) setGamesError(toFailure(error).message);
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  const start = useCallback((levelId: string) => {
    lastLevel.current = levelId;
    setFailure(null);
    setGenerating(true);
    createGame(levelId).then(
      ({ game_id }) => {
        if (!mounted.current) return;
        navigate(`/games/${encodeURIComponent(game_id)}`);
      },
      (error: unknown) => {
        if (!mounted.current) return;
        setGenerating(false);
        setFailure(toFailure(error));
      },
    );
  }, []);

  if (generating) return <GeneratingView />;

  if (failure) {
    const level = lastLevel.current;
    return (
      <ErrorView
        message={failure.message}
        onRetry={
          failure.retryable && level !== null
            ? () => {
                start(level);
              }
            : undefined
        }
        onHome={() => {
          setFailure(null);
        }}
      />
    );
  }

  if (levelsError) {
    return (
      <ErrorView
        message={levelsError.message}
        onHome={() => {
          setLevelsError(null);
          setLoadKey((key) => key + 1);
        }}
      />
    );
  }

  if (levels === null) return <GeneratingView message="Cargando niveles…" />;

  return (
    <>
      {gamesLoading && <p className="muted">Cargando investigaciones…</p>}
      {gamesError !== null && (
        <p role="alert" className="error-message">
          {gamesError}
        </p>
      )}
      {games !== null && (
        <GameList
          games={games}
          onOpen={(gameId) => {
            navigate(`/games/${encodeURIComponent(gameId)}`);
          }}
        />
      )}
      <LevelSelector levels={levels} onSelect={start} />
    </>
  );
}

interface LoadedGame {
  caseFile: CaseFile;
  evidence: Evidence[];
  result: AccusationResult | null;
}

function GameView({ gameId }: { gameId: string }) {
  const [game, setGame] = useState<LoadedGame | null>(null);
  const [failure, setFailure] = useState<Failure | null>(null);
  const [busyIds, setBusyIds] = useState<ReadonlySet<string>>(new Set());
  const [inspectError, setInspectError] = useState<string | null>(null);
  const [reloadKey, setReloadKey] = useState(0);
  const inspecting = useRef(false);

  useEffect(() => {
    let cancelled = false;
    Promise.all([getGame(gameId), listEvidence(gameId)])
      .then(async ([caseFile, discovered]) => {
        const result = caseFile.closed ? await getAccusation(gameId) : null;
        return { caseFile, evidence: discovered.evidence, result };
      })
      .then(
      (loaded) => {
        if (cancelled) return;
        setFailure(null);
        setGame(loaded);
      },
      (error: unknown) => {
        if (cancelled) return;
        setFailure(toFailure(error));
      },
    );
    return () => {
      cancelled = true;
    };
  }, [gameId, reloadKey]);

  const inspect = useCallback(
    (locationId: string) => {
      if (inspecting.current) return;
      inspecting.current = true;
      setInspectError(null);
      setBusyIds((ids) => new Set(ids).add(locationId));
      inspectLocation(gameId, locationId).then(
        (result) => {
          inspecting.current = false;
          setBusyIds((ids) => {
            const next = new Set(ids);
            next.delete(locationId);
            return next;
          });
          setGame((current) => {
            if (current === null) return current;
            const known = new Set(current.evidence.map((e) => e.id));
            return {
              ...current,
              caseFile: {
                ...current.caseFile,
                locations: current.caseFile.locations.map((l) =>
                  l.id === locationId ? { ...l, inspected: true } : l,
                ),
              },
              evidence: [
                ...current.evidence,
                ...result.evidence.filter((e) => !known.has(e.id)),
              ],
            };
          });
        },
        (error: unknown) => {
          inspecting.current = false;
          setBusyIds((ids) => {
            const next = new Set(ids);
            next.delete(locationId);
            return next;
          });
          setInspectError(toFailure(error).message);
        },
      );
    },
    [gameId],
  );

  const accused = useCallback((result: AccusationResult) => {
    setGame((current) =>
      current === null
        ? current
        : { ...current, caseFile: { ...current.caseFile, closed: true }, result },
    );
  }, []);

  if (failure) {
    return (
      <ErrorView
        message={failure.message}
        onRetry={
          failure.retryable
            ? () => {
                setFailure(null);
                setReloadKey((key) => key + 1);
              }
            : undefined
        }
        onHome={goHome}
      />
    );
  }

  if (game === null) {
    return <GeneratingView message="Cargando el expediente…" />;
  }

  return (
    <CaseFileView
      caseFile={game.caseFile}
      evidence={game.evidence}
      busyIds={busyIds}
      inspectError={inspectError}
      result={game.result}
      onInspect={inspect}
      onAccused={accused}
      onNew={goHome}
    />
  );
}

export default function App() {
  const route = useRoute();
  return (
    <main className="app">
      <header className="app-header">
        <h1>Detective AI</h1>
        <p className="tagline">Revisa el expediente, inspecciona los lugares y descubre evidencias.</p>
      </header>
      {route.name === "home" && <HomeView />}
      {route.name === "game" && (
        <GameView key={route.gameId} gameId={route.gameId} />
      )}
      {route.name === "notFound" && (
        <ErrorView message="Página no encontrada." onHome={goHome} />
      )}
    </main>
  );
}
