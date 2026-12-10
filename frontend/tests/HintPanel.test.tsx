/*
 * S4-T7 (fase Red): panel de pistas deterministas.
 *
 * Interfaz impuesta al futuro `frontend/src/components/HintPanel.tsx`:
 *
 *   export default function HintPanel(props: {
 *     gameId: string;
 *     closed?: boolean;        // por defecto false
 *     onChange?: (hintsUsed: number) => void;  // opcional; se llama tras cargar
 *                                              // y tras cada pista entregada
 *   }): JSX.Element
 *
 * Carga por si mismo con GET /api/games/{id}/hints ({hints, limit, remaining}) y
 * pide con POST .../hints (201 {index, text, remaining}). src/api.ts gana
 * listHints, requestHint y los tipos Hint / HintsState.
 *
 * Contrato visible (espanol):
 *   - <section aria-label="Pistas"> con <h3>Pistas</h3>.
 *   - Mientras carga: "Cargando pistas…".
 *   - <ol aria-label="Pistas obtenidas"> con un <li> por pista, en orden de index.
 *     Sin pistas pero con cupo: "Todavía no has pedido pistas."
 *   - Abierta y limit > 0: boton "Pedir pista (N restantes)" con N = remaining
 *     (con remaining 0 sigue visible con "(0 restantes)" y deshabilitado).
 *     Al pedir, la pista nueva se anade a la lista y N baja sin recargar.
 *   - limit = 0: el texto "Este nivel no tiene pistas" y ningun boton de pedir.
 *   - 409 (HINT_LIMIT_REACHED, NO_USEFUL_HINT, GAME_CLOSED): <p role="alert"> con el
 *     mensaje del backend; la lista y el contador no cambian.
 *   - Escritura en curso: boton deshabilitado (una sola solicitud con doble clic).
 *   - closed = true: solo la lista; sin boton de pedir y sin POST.
 *
 * Trazabilidad: S4-AC-23, S4-AC-24b (limite 0 en la interfaz), S4-AC-28,
 * S4-AC-29, S4-AC-33 (S4-R-21, R-22, R-25, R-27, R-31).
 */
import { cleanup, fireEvent, render, screen, waitFor, within } from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import HintPanel from "../src/components/HintPanel";
import { deferred } from "./helpers";
import {
  GAME_ID,
  HINT_TEXTS,
  NOTICE_MESSAGES,
  callsTo,
  errorResponse,
  installSlice4Api,
  jsonResponse,
} from "./slice4Helpers";
import type { Slice4Options } from "./slice4Helpers";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

async function openPanel(options: Slice4Options = {}, closed = false, onChange?: (n: number) => void) {
  const api = installSlice4Api(options);
  render(<HintPanel gameId={GAME_ID} closed={closed} onChange={onChange} />);
  await waitFor(() => {
    expect(screen.queryByText("Cargando pistas…")).toBeNull();
  });
  return api;
}

const askButton = (n: number) =>
  screen.getByRole("button", { name: `Pedir pista (${String(n)} restantes)` }) as HTMLButtonElement;
const anyAskButton = () => screen.queryByRole("button", { name: /Pedir pista/ });

describe("loading and listing (S4-AC-28, S4-AC-33)", () => {
  it("test_s4t7_ac33_shows_a_loading_state_until_the_hints_arrive", async () => {
    const gate = deferred<void>();
    installSlice4Api({ hintsGate: gate.promise });
    render(<HintPanel gameId={GAME_ID} />);
    expect(screen.getByText("Cargando pistas…")).toBeTruthy();
    gate.resolve();
    await screen.findByRole("button", { name: /Pedir pista/ });
    expect(screen.queryByText("Cargando pistas…")).toBeNull();
  });

  it("test_s4t7_ac23_shows_the_button_with_the_remaining_count", async () => {
    const { calls } = await openPanel();
    expect(screen.getByRole("heading", { level: 3, name: "Pistas" })).toBeTruthy();
    expect(askButton(3).disabled).toBe(false);
    expect(screen.getByText("Todavía no has pedido pistas.")).toBeTruthy();
    expect(callsTo(calls, "GET", "/hints")).toHaveLength(1);
  });

  it("test_s4t7_ac28_reopened_game_shows_the_same_hints_and_the_right_counter", async () => {
    await openPanel({
      hints: [
        { index: 0, text: HINT_TEXTS[0] },
        { index: 1, text: HINT_TEXTS[1] },
      ],
    });
    const items = within(screen.getByRole("list", { name: "Pistas obtenidas" })).getAllByRole("listitem");
    expect(items.map((li) => li.textContent)).toEqual([HINT_TEXTS[0], HINT_TEXTS[1]]);
    expect(askButton(1).disabled).toBe(false);
    expect(screen.queryByText("Todavía no has pedido pistas.")).toBeNull();
  });

  it("test_s4t7_ac33_a_failed_load_shows_the_backend_message", async () => {
    await openPanel({
      hintsGetResponse: () => errorResponse(500, "INTERNAL_ERROR", "No se pudieron cargar las pistas."),
    });
    expect((await screen.findByRole("alert")).textContent).toContain("No se pudieron cargar las pistas.");
  });
});

describe("requesting hints (S4-AC-23)", () => {
  it("test_s4t7_ac23_requesting_adds_the_hint_and_lowers_the_counter", async () => {
    const onChange = vi.fn();
    const { calls } = await openPanel({}, false, onChange);
    fireEvent.click(askButton(3));
    await screen.findByText(HINT_TEXTS[0]);
    expect(askButton(2)).toBeTruthy();
    expect(callsTo(calls, "POST", "/hints")).toHaveLength(1);
    expect(onChange).toHaveBeenLastCalledWith(1);
  });

  it("test_s4t7_ac23_three_requests_show_three_hints_and_zero_remaining_disabled", async () => {
    await openPanel();
    for (const [i, remaining] of [3, 2, 1].entries()) {
      fireEvent.click(askButton(remaining));
      await screen.findByText(HINT_TEXTS[i]);
    }
    const items = within(screen.getByRole("list", { name: "Pistas obtenidas" })).getAllByRole("listitem");
    expect(items).toHaveLength(3);
    expect(askButton(0).disabled).toBe(true);
  });

  it("test_s4t7_ac23_reopened_game_with_all_hints_used_shows_zero_remaining_disabled", async () => {
    const { calls } = await openPanel({
      hints: HINT_TEXTS.slice(0, 3).map((text, index) => ({ index, text })),
    });
    expect(askButton(0).disabled).toBe(true);
    fireEvent.click(askButton(0));
    expect(callsTo(calls, "POST", "/hints")).toHaveLength(0);
  });

  it("test_s4t7_ac23_a_409_limit_error_shows_the_message_and_keeps_list_and_counter", async () => {
    await openPanel({
      postHint: () => errorResponse(409, "HINT_LIMIT_REACHED", NOTICE_MESSAGES.hintLimit),
    });
    fireEvent.click(askButton(3));
    expect((await screen.findByRole("alert")).textContent).toContain(NOTICE_MESSAGES.hintLimit);
    expect(screen.queryAllByRole("listitem")).toHaveLength(0);
    expect(askButton(3)).toBeTruthy();
  });

  it("test_s4t7_ac23_no_useful_hint_shows_its_message_and_does_not_consume_the_counter", async () => {
    await openPanel({
      postHint: () => errorResponse(409, "NO_USEFUL_HINT", NOTICE_MESSAGES.noUsefulHint),
    });
    fireEvent.click(askButton(3));
    expect((await screen.findByRole("alert")).textContent).toContain(NOTICE_MESSAGES.noUsefulHint);
    expect(askButton(3).disabled).toBe(false);
  });

  it("test_s4t7_ac33_disables_the_button_while_requesting_and_sends_one_request", async () => {
    const gate = deferred<void>();
    const { calls } = await openPanel({ writeGate: gate.promise });
    const button = askButton(3);
    fireEvent.click(button);
    await waitFor(() => {
      expect(button.disabled).toBe(true);
    });
    fireEvent.click(button);
    gate.resolve();
    await screen.findByText(HINT_TEXTS[0]);
    expect(callsTo(calls, "POST", "/hints")).toHaveLength(1);
  });

  it("test_s4t7_ac33_a_later_success_clears_the_previous_error", async () => {
    await openPanel({
      postHint: (() => {
        let first = true;
        return () => {
          if (first) {
            first = false;
            return errorResponse(409, "NO_USEFUL_HINT", NOTICE_MESSAGES.noUsefulHint);
          }
          return new Response(
            JSON.stringify({ index: 0, text: HINT_TEXTS[0], remaining: 2 }),
            { status: 201, headers: { "Content-Type": "application/json" } },
          );
        };
      })(),
    });
    fireEvent.click(askButton(3));
    await screen.findByRole("alert");
    fireEvent.click(askButton(3));
    await screen.findByText(HINT_TEXTS[0]);
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

// Correccion del reviewer: un 409 de limite o de cierre indica contador desactualizado.
describe("409 reloads the counter (S4-AC-23, S4-AC-33)", () => {
  const hintsAfter = (count: number) => ({
    hints: HINT_TEXTS.slice(0, count).map((text, index) => ({ index, text })),
    limit: 3,
    remaining: 3 - count,
  });
  const sequence = (...bodies: object[]) => {
    let i = 0;
    return () => {
      const body = bodies[Math.min(i, bodies.length - 1)];
      i += 1;
      return jsonResponse(200, body);
    };
  };

  it("test_s4t7_ac23_hint_limit_409_reloads_the_hints_and_disables_the_button_at_zero", async () => {
    const { calls } = await openPanel({
      hintsGetResponse: sequence(hintsAfter(0), hintsAfter(3)),
      postHint: () => errorResponse(409, "HINT_LIMIT_REACHED", NOTICE_MESSAGES.hintLimit),
    });
    fireEvent.click(askButton(3));
    await waitFor(() => {
      expect(askButton(0).disabled).toBe(true);
    });
    expect(callsTo(calls, "GET", "/hints")).toHaveLength(2);
    const items = within(screen.getByRole("list", { name: "Pistas obtenidas" })).getAllByRole("listitem");
    expect(items).toHaveLength(3);
  });

  it("test_s4t7_ac23_game_closed_409_reloads_the_hints_and_shows_the_updated_counter", async () => {
    const { calls } = await openPanel({
      hintsGetResponse: sequence(hintsAfter(0), hintsAfter(1)),
      postHint: () => errorResponse(409, "GAME_CLOSED", NOTICE_MESSAGES.gameClosed),
    });
    fireEvent.click(askButton(3));
    await waitFor(() => {
      expect(anyAskButton()).toBeNull();
    });
    expect(callsTo(calls, "GET", "/hints")).toHaveLength(2);
    expect(screen.getByText(HINT_TEXTS[0])).toBeTruthy();
  });

  it("test_s4t7_ac23_the_409_message_is_still_shown_after_the_reload", async () => {
    await openPanel({
      hintsGetResponse: sequence(hintsAfter(0), hintsAfter(3)),
      postHint: () => errorResponse(409, "HINT_LIMIT_REACHED", NOTICE_MESSAGES.hintLimit),
    });
    fireEvent.click(askButton(3));
    await waitFor(() => {
      expect(askButton(0).disabled).toBe(true);
    });
    expect(screen.getByRole("alert").textContent).toContain(NOTICE_MESSAGES.hintLimit);
  });

  it("test_s4t7_ac29_game_closed_409_turns_the_panel_read_only_even_with_remaining_hints", async () => {
    const { calls } = await openPanel({
      hintsGetResponse: sequence(hintsAfter(1)),
      postHint: () => errorResponse(409, "GAME_CLOSED", NOTICE_MESSAGES.gameClosed),
    });
    fireEvent.click(askButton(2));
    expect((await screen.findByRole("alert")).textContent).toContain(NOTICE_MESSAGES.gameClosed);
    await waitFor(() => {
      expect(anyAskButton()).toBeNull();
    });
    expect(screen.getByText(HINT_TEXTS[0])).toBeTruthy();
    expect(screen.getByRole("alert").textContent).toContain(NOTICE_MESSAGES.gameClosed);
    expect(callsTo(calls, "POST", "/hints")).toHaveLength(1);
  });

  it("test_s4t7_ac23_no_useful_hint_409_does_not_reload_the_hints", async () => {
    const { calls } = await openPanel({
      postHint: () => errorResponse(409, "NO_USEFUL_HINT", NOTICE_MESSAGES.noUsefulHint),
    });
    fireEvent.click(askButton(3));
    await screen.findByRole("alert");
    expect(callsTo(calls, "GET", "/hints")).toHaveLength(1);
  });
});

describe("level without hints (S4-AC-24b)", () => {
  it("test_s4t7_ac24b_limit_zero_shows_the_message_and_no_button", async () => {
    await openPanel({ hintLimit: 0 });
    expect(screen.getByText("Este nivel no tiene pistas")).toBeTruthy();
    expect(anyAskButton()).toBeNull();
    expect(screen.queryByText("Todavía no has pedido pistas.")).toBeNull();
  });

  it("test_s4t7_ac23_a_level_with_hints_does_not_show_the_no_hints_message", async () => {
    await openPanel({ hintLimit: 3 });
    expect(screen.queryByText("Este nivel no tiene pistas")).toBeNull();
  });
});

describe("closed game shows only the list (S4-AC-29)", () => {
  it("test_s4t7_ac29_closed_shows_the_used_hints_without_the_button", async () => {
    const { calls } = await openPanel(
      { closed: true, hints: [{ index: 0, text: HINT_TEXTS[0] }] },
      true,
    );
    expect(screen.getByText(HINT_TEXTS[0])).toBeTruthy();
    expect(anyAskButton()).toBeNull();
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(0);
  });

  it("test_s4t7_ac29_closed_without_hints_shows_no_button_either", async () => {
    await openPanel({ closed: true }, true);
    expect(anyAskButton()).toBeNull();
  });
});
