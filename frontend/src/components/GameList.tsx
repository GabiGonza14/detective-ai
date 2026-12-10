import { useId } from "react";

import type { GameSummary } from "../api";
import { LEVEL_LABELS } from "./LevelSelector";

interface Props {
  games: GameSummary[];
  onOpen: (gameId: string) => void;
}

export default function GameList({ games, onOpen }: Readonly<Props>) {
  const prefix = useId();
  return (
    <section aria-label="Tus investigaciones" className="panel">
      <h2>Tus investigaciones</h2>
      {games.length === 0 ? (
        <p className="muted">
          Todavía no tienes investigaciones. Elige un nivel para empezar.
        </p>
      ) : (
        <ul aria-label="Investigaciones guardadas" className="game-list">
          {games.map((game, index) => (
            <li key={game.game_id}>
              <button
                type="button"
                className="game-row"
                aria-labelledby={`${prefix}-title-${String(index)}`}
                aria-describedby={`${prefix}-info-${String(index)}`}
                onClick={() => {
                  onOpen(game.game_id);
                }}
              >
                <span
                  id={`${prefix}-title-${String(index)}`}
                  className="game-title"
                >
                  {game.title}
                </span>{" "}
                <span id={`${prefix}-info-${String(index)}`}>
                <span className="muted">
                  {`Nivel: ${LEVEL_LABELS[game.level] ?? game.level}`}
                </span>{" "}
                <span className="muted">
                  {new Date(game.created_at).toLocaleDateString("es-ES")}
                </span>{" "}
                <span>{game.closed ? "Cerrada" : "Abierta"}</span>
                {game.closed && (
                  <>
                    {" "}
                    <span>{`Veredicto: ${game.verdict ?? ""}`}</span>{" "}
                    <span>{`Puntuación: ${String(game.score ?? 0)}/100`}</span>{" "}
                    <span>{`Pistas usadas: ${String(game.hints_used)}`}</span>
                  </>
                )}
                </span>
              </button>
            </li>
          ))}
        </ul>
      )}
    </section>
  );
}
