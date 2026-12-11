import type { Level } from "../api";

interface Props {
  levels: Level[];
  onSelect: (levelId: string) => void;
}

export const LEVEL_LABELS: Readonly<Record<string, string>> = {
  easy: "Fácil",
  medium: "Medio",
  hard: "Difícil",
};

export const LEVEL_DESCRIPTIONS: Readonly<Record<string, string>> = {
  easy: "Tres sospechosos cooperativos, evidencias directas y hasta 3 pistas.",
  medium:
    "Cuatro sospechosos, evidencias distractoras, coartadas falsas y 1 pista.",
  hard: "Cinco sospechosos, evidencias indirectas, testimonios contradictorios, sospechosos evasivos y sin pistas.",
};

export default function LevelSelector({ levels, onSelect }: Readonly<Props>) {
  return (
    <section aria-labelledby="levels-heading" className="panel">
      <h2 id="levels-heading">Elige la dificultad</h2>
      <ul className="level-list">
        {levels.map((level) => {
          const description = (
            LEVEL_DESCRIPTIONS as Record<string, string | undefined>
          )[level.id];
          return (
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
              {description !== undefined && (
                <span className="level-description">{description}</span>
              )}
              {level.available ? (
                <span className="level-hint" aria-hidden="true">
                  ▸ Pulsa para abrir
                </span>
              ) : (
                <span className="level-note">Próximamente</span>
              )}
            </button>
          </li>
          );
        })}
      </ul>
    </section>
  );
}
