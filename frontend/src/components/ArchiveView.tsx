import { useEffect, useState } from "react";
import type { MouseEvent } from "react";

import { ApiError, GENERIC_ERROR_MESSAGE, isNotFound, listGames } from "../api";
import type { GameSummary } from "../api";
import { navigate } from "../router";
import GameList from "./GameList";

interface Props {
  onNavigate: (event: MouseEvent<HTMLAnchorElement>) => void;
}

function countLabel(count: number): string {
  return count === 1 ? "1 expediente" : `${String(count)} expedientes`;
}

/** Case archive page: the saved investigations, apart from the main menu. */
export default function ArchiveView({ onNavigate }: Readonly<Props>) {
  const [games, setGames] = useState<GameSummary[] | null>(null);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    let cancelled = false;
    listGames().then(
      (result) => {
        if (cancelled) return;
        setGames(result);
        setLoading(false);
      },
      (failure: unknown) => {
        if (cancelled) return;
        setLoading(false);
        if (!isNotFound(failure)) {
          setError(failure instanceof ApiError ? failure.message : GENERIC_ERROR_MESSAGE);
        }
      },
    );
    return () => {
      cancelled = true;
    };
  }, []);

  return (
    <div className="archive">
      <header className="archive-header">
        <h2>Archivo de casos</h2>
        {games !== null && <p className="archive-count">{countLabel(games.length)}</p>}
        <a className="archive-new" href="/" onClick={onNavigate}>
          Nuevo caso
        </a>
      </header>
      <div className="archive-body">
        <div className="archive-drawer">
          {loading && <p className="muted">Cargando investigaciones…</p>}
          {error !== null && (
            <p role="alert" className="error-message">
              {error}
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
        </div>
        <div className="archive-cabinet" aria-hidden="true" />
      </div>
    </div>
  );
}
