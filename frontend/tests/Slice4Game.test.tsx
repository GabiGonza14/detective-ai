/*
 * S4-T7 (fase Red): expediente con nivel, notas y pistas (a traves de <App />).
 *
 * Interfaz impuesta, solo lo visible (como CaseFileView.test.tsx):
 *
 *   CaseFile (src/api.ts) gana `level: string`.
 *   CaseFileView muestra "Nivel: Fácil|Medio|Difícil" en la cabecera y embebe
 *     <NotesPanel gameId closed> y <HintPanel gameId closed onChange>.
 *   GameView carga notas y pistas al abrir (GET .../notes y GET .../hints, una
 *     vez por carga), sin llamar a la IA ni a otras rutas nuevas.
 *   Partida cerrada: ResultView recibe `hintsUsed` = numero de pistas cargadas.
 *
 * Trazabilidad: S4-AC-10 (restaurar), S4-AC-11 (cerrada en solo lectura),
 * S4-AC-15 (nivel visible), S4-AC-28, S4-AC-31, S4-AC-33 y proteccion de la
 * solucion antes del cierre (S4-AC-8, S3-AC-17).
 */
import { cleanup, fireEvent, render, screen, within } from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import { SOLUTION } from "./accusationHelpers";
import {
  GAME_ID,
  HINT_TEXTS,
  TITLE,
  callsTo,
  installSlice4Api,
  makeNote,
} from "./slice4Helpers";
import type { Slice4Options } from "./slice4Helpers";
import { goToScene } from "./sceneHelpers";

beforeEach(() => {
  window.history.replaceState(null, "", `/games/${GAME_ID}`);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

async function openApp(options: Slice4Options = {}) {
  const api = installSlice4Api(options);
  render(<App />);
  await screen.findByRole("heading", { level: 2, name: TITLE });
  return api;
}

const N1 = makeNote(1, "Lucía dice que estuvo en el despacho");
const RESULT_REGION = "Resultado de la acusación";

describe("level in the case file (S4-AC-15)", () => {
  it("test_s4t7_ac15_case_file_shows_the_level_label", async () => {
    await openApp({ level: "easy" });
    expect(screen.getByText("Nivel: Fácil")).toBeTruthy();
  });

  it("test_s4t7_ac15_case_file_shows_the_label_of_other_levels", async () => {
    await openApp({ level: "hard", hintLimit: 0 });
    expect(screen.getByText("Nivel: Difícil")).toBeTruthy();
    expect(screen.queryByText("Nivel: Fácil")).toBeNull();
  });
});

describe("restoring notes and hints (S4-AC-10, S4-AC-28)", () => {
  it("test_s4t7_ac10_opening_a_game_restores_notes_and_hints_without_other_calls", async () => {
    const { calls } = await openApp({
      notes: [N1],
      hints: [{ index: 0, text: HINT_TEXTS[0] }],
    });
    goToScene("Cuaderno y pistas");
    const notes = await screen.findByRole("region", { name: "Notas" });
    expect(await within(notes).findByText(N1.text)).toBeTruthy();
    const hints = screen.getByRole("region", { name: "Pistas" });
    expect(await within(hints).findByText(HINT_TEXTS[0])).toBeTruthy();
    expect(await within(hints).findByRole("button", { name: "Pedir pista (2 restantes)" })).toBeTruthy();
    expect(callsTo(calls, "GET", "/notes")).toHaveLength(1);
    expect(callsTo(calls, "GET", "/hints")).toHaveLength(1);
    expect(calls.filter((c) => c.method !== "GET")).toHaveLength(0);
  });

  it("test_s4t7_ac28_requesting_a_hint_in_the_app_persists_through_the_api", async () => {
    const { calls } = await openApp();
    goToScene("Cuaderno y pistas");
    fireEvent.click(await screen.findByRole("button", { name: "Pedir pista (3 restantes)" }));
    await screen.findByText(HINT_TEXTS[0]);
    expect(callsTo(calls, "POST", "/hints")).toHaveLength(1);
  });

  it("test_s4t7_ac10_adding_a_note_in_the_app_persists_through_the_api", async () => {
    const { calls } = await openApp();
    goToScene("Cuaderno y pistas");
    const box = await screen.findByRole("textbox", { name: "Nueva nota" });
    fireEvent.change(box, { target: { value: "Una nota nueva" } });
    fireEvent.click(screen.getByRole("button", { name: "Añadir nota" }));
    await screen.findByText("Una nota nueva");
    expect(callsTo(calls, "POST", "/notes")).toHaveLength(1);
  });
});

describe("closed game (S4-AC-11, S4-AC-29, S4-AC-31)", () => {
  const closed: Slice4Options = {
    closed: true,
    notes: [N1],
    hints: [
      { index: 0, text: HINT_TEXTS[0] },
      { index: 1, text: HINT_TEXTS[1] },
    ],
  };

  it("test_s4t7_ac31_closed_result_shows_the_hints_used_from_the_loaded_state", async () => {
    await openApp(closed);
    const result = await screen.findByRole("region", { name: RESULT_REGION });
    expect(await within(result).findByText("Pistas usadas: 2")).toBeTruthy();
  });

  it("test_s4t7_ac11_closed_game_shows_notes_and_hints_read_only", async () => {
    const { calls } = await openApp(closed);
    goToScene("Cuaderno y pistas");
    const notes = await screen.findByRole("region", { name: "Notas" });
    expect(await within(notes).findByText(N1.text)).toBeTruthy();
    expect(within(notes).queryByRole("textbox")).toBeNull();
    expect(within(notes).queryByRole("button", { name: "Añadir nota" })).toBeNull();
    expect(within(notes).queryByRole("button", { name: /^(Editar|Borrar)/ })).toBeNull();
    const hints = screen.getByRole("region", { name: "Pistas" });
    expect(await within(hints).findByText(HINT_TEXTS[1])).toBeTruthy();
    expect(within(hints).queryByRole("button", { name: /Pedir pista/ })).toBeNull();
    expect(calls.filter((c) => c.method !== "GET")).toHaveLength(0);
  });

  it("test_s4t7_ac31_closed_game_without_hints_shows_pistas_usadas_0", async () => {
    await openApp({ closed: true });
    const result = await screen.findByRole("region", { name: RESULT_REGION });
    expect(await within(result).findByText("Pistas usadas: 0")).toBeTruthy();
  });
});

describe("solution protection before closing (S4-AC-8, S3-AC-17)", () => {
  it("test_s4t7_ac8_open_game_dom_and_network_do_not_expose_the_solution", async () => {
    const { calls } = await openApp({
      notes: [N1],
      hints: [{ index: 0, text: HINT_TEXTS[0] }],
    });
    await screen.findByText(N1.text);
    await screen.findByText(HINT_TEXTS[0]);
    const html = document.body.innerHTML;
    for (const secret of [SOLUTION.method, SOLUTION.motive, SOLUTION.theft_time, ...SOLUTION.timeline]) {
      expect(html).not.toContain(secret);
    }
    expect(screen.queryByRole("region", { name: RESULT_REGION })).toBeNull();
    expect(screen.queryByText(/Pistas usadas/)).toBeNull();
    expect(calls.some((c) => c.path.endsWith("/accusation"))).toBe(false);
  });
});
