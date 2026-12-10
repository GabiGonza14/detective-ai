/*
 * S4-T7 (fase Red): "Pistas usadas" en la pantalla de resultados.
 *
 * Ampliacion de `frontend/src/components/ResultView.tsx` (las pruebas de S3 en
 * ResultView.test.tsx no cambian):
 *
 *   props: { result: AccusationResult; hintsUsed?: number }
 *
 * Con `hintsUsed` definido, dentro de la region "Resultado de la acusación" se
 * muestra el texto exacto "Pistas usadas: {hintsUsed}" (tambien con 0). Sin la
 * prop no se muestra nada. `AccusationResultDto` no cambia (plan.md 4.4): el
 * dato lo aporta GameView desde el estado de pistas cargado.
 *
 * Trazabilidad: S4-AC-31 (S4-R-29, S4-BR-4). La puntuacion no depende de las pistas.
 */
import { cleanup, render, screen, within } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import ResultView from "../src/components/ResultView";
import { makeResult } from "./accusationHelpers";

afterEach(() => {
  cleanup();
});

describe("hints used in the result (S4-AC-31)", () => {
  it("test_s4t7_ac31_shows_the_number_of_hints_used_inside_the_result_region", () => {
    render(<ResultView result={makeResult()} hintsUsed={2} />);
    const region = within(screen.getByRole("region", { name: "Resultado de la acusación" }));
    expect(region.getByText("Pistas usadas: 2")).toBeTruthy();
  });

  it("test_s4t7_ac31_shows_zero_hints_used", () => {
    render(<ResultView result={makeResult()} hintsUsed={0} />);
    expect(screen.getByText("Pistas usadas: 0")).toBeTruthy();
  });

  it("test_s4t7_ac31_without_the_prop_it_does_not_mention_hints", () => {
    render(<ResultView result={makeResult()} />);
    expect(screen.queryByText(/Pistas usadas/)).toBeNull();
  });

  it("test_s4t7_ac31_same_score_is_shown_with_and_without_hints", () => {
    const { unmount } = render(<ResultView result={makeResult({ score: 80 })} hintsUsed={0} />);
    expect(screen.getByText("Puntuación: 80/100")).toBeTruthy();
    unmount();
    render(<ResultView result={makeResult({ score: 80 })} hintsUsed={3} />);
    expect(screen.getByText("Puntuación: 80/100")).toBeTruthy();
    expect(screen.getByText("Pistas usadas: 3")).toBeTruthy();
  });
});
