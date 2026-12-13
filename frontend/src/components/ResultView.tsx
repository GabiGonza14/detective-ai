import type { AccusationResult } from "../api";

interface Props {
  result: AccusationResult;
  hintsUsed?: number;
}

function verdictLabel(correct: boolean): string {
  return correct ? "correcto" : "incorrecto";
}

export default function ResultView({ result, hintsUsed }: Readonly<Props>) {
  const { culprit, motive, evidence, accusation, feedback, solution } = result;
  return (
    <section
      aria-label="Resultado de la acusación"
      className={culprit.correct ? "result result-solved" : "result result-unsolved"}
    >
      <h3>Resultado de la acusación</h3>
      <h4>{result.verdict}</h4>
      <p>{`Puntuación: ${String(result.score)}/100`}</p>
      {hintsUsed !== undefined && <p>{`Pistas usadas: ${String(hintsUsed)}`}</p>}

      <section aria-labelledby="result-accusation-title">
        <h4 id="result-accusation-title">Tu acusación</h4>
        <p>{`Acusaste a ${accusation.suspect_name} por: ${accusation.motive_label}`}</p>
        <p className="muted">{accusation.reasoning}</p>
      </section>

      <section aria-labelledby="result-breakdown-title">
        <h4 id="result-breakdown-title">Desglose</h4>
        <p>{`Culpable: ${verdictLabel(culprit.correct)} (${String(culprit.points)} puntos)`}</p>
        <p>{`Motivo: ${verdictLabel(motive.correct)} (${String(motive.points)} puntos)`}</p>
        <p>{`Evidencias: ${String(evidence.points)} puntos`}</p>
        <ul aria-label="Evidencias pertinentes">
          {evidence.pertinent.map((item) => (
            <li key={item.id}>{item.description}</li>
          ))}
        </ul>
        <ul aria-label="Evidencias que no sustentan la acusación">
          {evidence.not_pertinent.map((item) => (
            <li key={item.id}>{item.description}</li>
          ))}
        </ul>
      </section>

      <section aria-labelledby="result-feedback-title">
        <h4 id="result-feedback-title">Retroalimentación</h4>
        <p>{feedback.text}</p>
        {feedback.source === "fallback" && feedback.notice !== null && (
          <p role="note" className="muted">
            {feedback.notice}
          </p>
        )}
      </section>

      <section aria-labelledby="result-solution-title">
        <h4 id="result-solution-title">Solución revelada</h4>
        <p>{`Culpable: ${solution.culprit_name}`}</p>
        <p>{`Método: ${solution.method}`}</p>
        <p>{`Motivo: ${solution.motive}`}</p>
        <p>{`Hora del robo: ${solution.theft_time}`}</p>
        <ol aria-label="Cronología">
          {solution.timeline.map((line, index) => (
            <li key={`${String(index)}-${line}`}>{line}</li>
          ))}
        </ol>
      </section>
    </section>
  );
}
