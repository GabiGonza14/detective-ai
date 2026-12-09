/*
 * S3-T13 (fase Red): pruebas de la pantalla de resultados.
 *
 * Interfaz impuesta al futuro `frontend/src/components/ResultView.tsx`:
 *
 *   export default function ResultView(props: {
 *     result: AccusationResult;   // AccusationResultDto (src/api.ts)
 *   }): JSX.Element
 *
 * Es puramente presentacional: no llama a la API ni a la IA. Muestra siempre
 * `verdict` y `score` tal como llegan de la evaluacion determinista (P-1).
 *
 * Contrato de accesibilidad y textos (espanol):
 *   - <section aria-label="Resultado de la acusación"> (role region) con
 *     <h3>Resultado de la acusación</h3>.
 *   - <h4>{verdict}</h4> (p. ej. "Caso resuelto") y el texto exacto
 *     "Puntuación: {score}/100".
 *   - Region "Desglose" (<section aria-labelledby> de un <h4>Desglose</h4>):
 *       "Culpable: correcto ({points} puntos)" | "Culpable: incorrecto ({points} puntos)"
 *       "Motivo: correcto ({points} puntos)"   | "Motivo: incorrecto ({points} puntos)"
 *       "Evidencias: {points} puntos"
 *       <ul aria-label="Evidencias pertinentes"> con un <li> por descripcion
 *       <ul aria-label="Evidencias que no sustentan la acusación"> idem
 *   - Region "Retroalimentación" (<h4>Retroalimentación</h4>) con feedback.text.
 *     Si feedback.source === "fallback": se muestra ademas feedback.notice en un
 *     elemento role="note". Si es "llm": no hay role="note" ni aviso.
 *   - Region "Solución revelada" (<h4>Solución revelada</h4>) con texto legible:
 *       "Culpable: {culprit_name}", "Método: {method}", "Motivo: {motive}",
 *       "Hora del robo: {theft_time}" y <ol aria-label="Cronología"> con un
 *       <li> por linea de `timeline`, en orden.
 *
 * Trazabilidad: S3-AC-18 (revelacion), S3-AC-13 (aviso del fallback),
 * S3-R-30 (pantalla de resultados), S3-R-9/P-1 (veredicto y puntuacion).
 */
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import ResultView from "../src/components/ResultView";
import { ALL_EVIDENCE, NOTICE, SOLUTION, makeResult } from "./accusationHelpers";

afterEach(() => {
  cleanup();
});

const region = (name: string) => within(screen.getByRole("region", { name }));

describe("verdict and score (S3-R-30, P-1)", () => {
  it("test_s3t13_ac18_shows_title_verdict_and_score", () => {
    render(<ResultView result={makeResult({ verdict: "Caso resuelto", score: 80 })} />);
    expect(
      screen.getByRole("heading", { level: 3, name: "Resultado de la acusación" }),
    ).toBeTruthy();
    expect(screen.getByRole("heading", { level: 4, name: "Caso resuelto" })).toBeTruthy();
    expect(screen.getByText("Puntuación: 80/100")).toBeTruthy();
  });

  it("test_s3t13_ac18_shows_unsolved_verdict_literally_from_the_dto", () => {
    render(<ResultView result={makeResult({ verdict: "Caso no resuelto", score: 30 })} />);
    expect(screen.getByRole("heading", { level: 4, name: "Caso no resuelto" })).toBeTruthy();
    expect(screen.getByText("Puntuación: 30/100")).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Caso resuelto" })).toBeNull();
  });
});

describe("breakdown (S3-R-30)", () => {
  it("test_s3t13_ac18_breakdown_shows_culprit_motive_and_evidence_points", () => {
    render(<ResultView result={makeResult()} />);
    const breakdown = region("Desglose");
    expect(breakdown.getByText("Culpable: correcto (40 puntos)")).toBeTruthy();
    expect(breakdown.getByText("Motivo: incorrecto (0 puntos)")).toBeTruthy();
    expect(breakdown.getByText("Evidencias: 20 puntos")).toBeTruthy();
  });

  it("test_s3t13_ac18_breakdown_marks_a_wrong_culprit_and_a_right_motive", () => {
    const result = makeResult();
    const wrong = {
      ...result,
      culprit: { correct: false, points: 0 },
      motive: { correct: true, points: 30 },
    };
    render(<ResultView result={wrong} />);
    const breakdown = region("Desglose");
    expect(breakdown.getByText("Culpable: incorrecto (0 puntos)")).toBeTruthy();
    expect(breakdown.getByText("Motivo: correcto (30 puntos)")).toBeTruthy();
  });

  it("test_s3t13_ac18_lists_pertinent_and_not_pertinent_evidence_separately", () => {
    render(<ResultView result={makeResult()} />);
    const pertinent = within(
      screen.getByRole("list", { name: "Evidencias pertinentes" }),
    );
    const notPertinent = within(
      screen.getByRole("list", { name: "Evidencias que no sustentan la acusación" }),
    );
    expect(pertinent.getAllByRole("listitem")).toHaveLength(2);
    expect(pertinent.getByText(ALL_EVIDENCE[0].description)).toBeTruthy();
    expect(pertinent.getByText(ALL_EVIDENCE[2].description)).toBeTruthy();
    expect(notPertinent.getAllByRole("listitem")).toHaveLength(1);
    expect(notPertinent.getByText(ALL_EVIDENCE[4].description)).toBeTruthy();
    expect(pertinent.queryByText(ALL_EVIDENCE[4].description)).toBeNull();
    expect(notPertinent.queryByText(ALL_EVIDENCE[0].description)).toBeNull();
  });
});

describe("feedback (S3-R-30, S3-AC-13)", () => {
  it("test_s3t13_ac18_shows_llm_feedback_without_notice", () => {
    const result = makeResult({ feedbackSource: "llm", feedbackText: "Buen análisis de las huellas." });
    render(<ResultView result={result} />);
    expect(region("Retroalimentación").getByText("Buen análisis de las huellas.")).toBeTruthy();
    expect(screen.queryByRole("note")).toBeNull();
    expect(screen.queryByText(NOTICE)).toBeNull();
  });

  it("test_s3t13_ac13_fallback_feedback_shows_the_minimal_text_and_the_notice", () => {
    const result = makeResult({ feedbackSource: "fallback", feedbackText: "Resumen automático del resultado." });
    render(<ResultView result={result} />);
    const feedback = region("Retroalimentación");
    expect(feedback.getByText("Resumen automático del resultado.")).toBeTruthy();
    const note = screen.getByRole("note");
    expect(note.textContent).toBe(NOTICE);
    expect(within(screen.getByRole("region", { name: "Retroalimentación" })).getByRole("note")).toBe(note);
  });

  it("test_s3t13_ac13_fallback_still_reveals_the_solution_and_the_score", () => {
    render(<ResultView result={makeResult({ feedbackSource: "fallback", score: 80 })} />);
    expect(screen.getByText("Puntuación: 80/100")).toBeTruthy();
    expect(region("Solución revelada").getByText(SOLUTION.method, { exact: false })).toBeTruthy();
  });
});

describe("revealed solution (S3-AC-18, S3-R-18)", () => {
  it("test_s3t13_ac18_reveals_culprit_method_motive_and_theft_time", () => {
    render(<ResultView result={makeResult()} />);
    const text = screen.getByRole("region", { name: "Solución revelada" }).textContent ?? "";
    expect(text).toMatch(new RegExp(`Culpable:\\s*${SOLUTION.culprit_name}`));
    expect(text).toContain(`Método: ${SOLUTION.method}`);
    expect(text).toContain(`Motivo: ${SOLUTION.motive}`);
    expect(text).toContain(`Hora del robo: ${SOLUTION.theft_time}`);
  });

  it("test_s3t13_ac18_reveals_the_timeline_in_order_as_readable_text", () => {
    render(<ResultView result={makeResult()} />);
    const timeline = within(screen.getByRole("list", { name: "Cronología" }));
    const items = timeline.getAllByRole("listitem").map((li) => li.textContent);
    expect(items).toEqual(SOLUTION.timeline);
  });

  it("test_s3t13_ac18_does_not_render_internal_identifiers", () => {
    render(<ResultView result={makeResult()} />);
    const html = document.body.innerHTML;
    expect(html).not.toMatch(/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/);
    expect(html).not.toMatch(/motive_[a-z_]+/);
  });
});
