/*
 * S4-T7 (fase Red): selector de nivel con descripciones.
 *
 * Interfaz impuesta a `frontend/src/components/LevelSelector.tsx` (las props no
 * cambian: { levels: Level[]; onSelect(levelId) }) mas una exportacion nombrada:
 *
 *   export const LEVEL_DESCRIPTIONS: Readonly<Record<string, string>>
 *     // claves "easy", "medium", "hard"; textos de plan.md 5.5
 *
 * Contrato visible: cada nivel muestra su descripcion (texto propio, desde la
 * constante). Los niveles con `available = false` muestran "Próximamente" y su
 * boton esta deshabilitado; el clic en ellos no llama a onSelect. El nivel
 * disponible (Fácil) es seleccionable y llama a onSelect("easy").
 *
 * Trazabilidad: S4-AC-15 (S4-R-13).
 */
import { cleanup, fireEvent, render, screen } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import LevelSelector, { LEVEL_DESCRIPTIONS } from "../src/components/LevelSelector";
import { LEVELS } from "./helpers";

const EASY = "Tres sospechosos cooperativos, evidencias directas y hasta 3 pistas.";
const MEDIUM =
  "Cuatro sospechosos, evidencias distractoras, coartadas falsas y 1 pista.";
const HARD =
  "Cinco sospechosos, evidencias indirectas, testimonios contradictorios, sospechosos evasivos y sin pistas.";

afterEach(() => {
  cleanup();
});

const button = (name: RegExp) => screen.getByRole("button", { name }) as HTMLButtonElement;

describe("level descriptions (S4-AC-15)", () => {
  it("test_s4t7_ac15_level_descriptions_constant_has_the_three_texts", () => {
    expect(LEVEL_DESCRIPTIONS.easy).toBe(EASY);
    expect(LEVEL_DESCRIPTIONS.medium).toBe(MEDIUM);
    expect(LEVEL_DESCRIPTIONS.hard).toBe(HARD);
  });

  it("test_s4t7_ac15_each_level_shows_its_description", () => {
    render(<LevelSelector levels={LEVELS} onSelect={() => undefined} />);
    expect(screen.getByText(EASY)).toBeTruthy();
    expect(screen.getByText(MEDIUM)).toBeTruthy();
    expect(screen.getByText(HARD)).toBeTruthy();
  });

  it("test_s4t7_ac15_a_level_without_a_known_description_still_renders", () => {
    render(
      <LevelSelector
        levels={[{ id: "legendary", label: "Legendario", available: false }]}
        onSelect={() => undefined}
      />,
    );
    expect(screen.getByText("Legendario")).toBeTruthy();
    expect(screen.getByText("Próximamente")).toBeTruthy();
  });
});

describe("availability (S4-AC-15)", () => {
  it("test_s4t7_ac15_easy_is_available_and_selectable", () => {
    const onSelect = vi.fn();
    render(<LevelSelector levels={LEVELS} onSelect={onSelect} />);
    const easy = button(/Fácil/);
    expect(easy.disabled).toBe(false);
    fireEvent.click(easy);
    expect(onSelect).toHaveBeenCalledTimes(1);
    expect(onSelect).toHaveBeenCalledWith("easy");
  });

  it("test_s4t7_ac15_medium_and_hard_are_disabled_and_marked_proximamente", () => {
    render(<LevelSelector levels={LEVELS} onSelect={() => undefined} />);
    expect(button(/Medio/).disabled).toBe(true);
    expect(button(/Difícil/).disabled).toBe(true);
    expect(screen.getAllByText("Próximamente")).toHaveLength(2);
  });

  it("test_s4t7_ac15_clicking_unavailable_levels_does_not_select", () => {
    const onSelect = vi.fn();
    render(<LevelSelector levels={LEVELS} onSelect={onSelect} />);
    fireEvent.click(button(/Medio/));
    fireEvent.click(button(/Difícil/));
    expect(onSelect).not.toHaveBeenCalled();
  });

  it("test_s4t7_ac15_with_medium_available_only_hard_is_proximamente", () => {
    const levels = LEVELS.map((l) => (l.id === "medium" ? { ...l, available: true } : l));
    render(<LevelSelector levels={levels} onSelect={() => undefined} />);
    expect(button(/Medio/).disabled).toBe(false);
    expect(button(/Difícil/).disabled).toBe(true);
    expect(screen.getAllByText("Próximamente")).toHaveLength(1);
  });

  it("test_s4t7_ac15_available_levels_do_not_show_proximamente", () => {
    render(
      <LevelSelector
        levels={[{ id: "easy", label: "Fácil", available: true }]}
        onSelect={() => undefined}
      />,
    );
    expect(screen.queryByText("Próximamente")).toBeNull();
  });
});
