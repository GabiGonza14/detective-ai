import { useCallback, useEffect, useRef, useState } from "react";
import type { MouseEvent } from "react";

import {
  ApiError,
  GENERIC_ERROR_MESSAGE,
  createGame,
  fetchLevels,
  getAccusation,
  getGame,
  inspectLocation,
  listEvidence,
  listGames,
} from "./api";
import type {
  AccusationResult,
  CaseFile,
  Evidence,
  Level,
} from "./api";
import ArchiveView from "./components/ArchiveView";
import CaseFileView from "./components/CaseFileView";
import ErrorView from "./components/ErrorView";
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

/** In-app links keep their href and navigate without reloading the page. */
function followLink(event: MouseEvent<HTMLAnchorElement>): void {
  if (event.button !== 0 || event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
  event.preventDefault();
  navigate(event.currentTarget.getAttribute("href") ?? "/");
}

function HomeView() {
  const [levels, setLevels] = useState<Level[] | null>(null);
  const [levelsError, setLevelsError] = useState<Failure | null>(null);
  const [loadKey, setLoadKey] = useState(0);
  const [gameCount, setGameCount] = useState<number | null>(null);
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
    // Only the count for the menu: a failure hides it and never blocks the levels.
    listGames().then(
      (result) => {
        if (!cancelled) setGameCount(result.length);
      },
      () => undefined,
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
    <div className="home">
      <nav aria-label="Menú principal" className="home-menu">
        <a className="home-menu-new" href="#levels-heading">
          Nuevo caso{" "}
          <span className="home-menu-sub">Abrir un expediente</span>
        </a>
        <a className="home-menu-archive" href="/archive" onClick={followLink}>
          Archivo de casos
          {gameCount !== null && (
            <>
              {" "}
              <span className="home-count">{String(gameCount)}</span>
            </>
          )}
        </a>
      </nav>
      <div className="home-scene" aria-hidden="true" />
      <div className="home-desk">
        <LevelSelector levels={levels} onSelect={start} />
      </div>
      <p className="home-footer">IA local · los casos y personajes son ficticios</p>
    </div>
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
    <main className={`app app-${route.name}`}>
      <header className="app-header">
        <h1>
          <span className="title-main">Detective</span>{" "}
          <span className="title-ai">AI</span>
        </h1>
        <p className="tagline">Casos de robo ficticios. Interroga, deduce, acusa.</p>
      </header>
      {route.name === "home" && <HomeView />}
      {route.name === "archive" && <ArchiveView onNavigate={followLink} />}
      {route.name === "game" && (
        <GameView key={route.gameId} gameId={route.gameId} />
      )}
      {route.name === "notFound" && (
        <ErrorView message="Página no encontrada." onHome={goHome} />
      )}
    </main>
  );
}
