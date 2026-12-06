import type { Level } from "../api";

interface Props {
  levels: Level[];
  onSelect: (levelId: string) => void;
}

export default function LevelSelector({ levels, onSelect }: Readonly<Props>) {
  return (
    <section aria-labelledby="levels-heading" className="panel">
      <h2 id="levels-heading">Elige la dificultad</h2>
      <ul className="level-list">
        {levels.map((level) => (
          <li key={level.id}>
            <button
              type="button"
              className="level-button"
              disabled={!level.available}
              onClick={() => {
                onSelect(level.id);
              }}
            >
              <span className="level-label">{level.label}</span>
              {!level.available && (
                <span className="level-note">Próximamente</span>
              )}
            </button>
          </li>
        ))}
      </ul>
    </section>
  );
}
