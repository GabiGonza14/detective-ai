/*
 * S4-T7 (fase Red): lista de investigaciones de la pantalla inicial.
 *
 * Interfaz impuesta al futuro `frontend/src/components/GameList.tsx`:
 *
 *   export default function GameList(props: {
 *     games: GameSummary[];                 // src/api.ts: {game_id, title, level,
 *                                           //   created_at, closed, verdict, score, hints_used}
 *     onOpen: (gameId: string) => void;
 *   }): JSX.Element
 *
 * Presentacional (no llama a la API). Contrato visible:
 *   - <section aria-label="Tus investigaciones"> con <h2>Tus investigaciones</h2>.
 *   - Lista vacia: el texto exacto
 *     "Todavía no tienes investigaciones. Elige un nivel para empezar." y ningun listitem.
 *   - <ul aria-label="Investigaciones guardadas"> con un <li> por partida, en el
 *     orden recibido, que contiene un <button> cuyo nombre accesible incluye el titulo.
 *     Texto de la fila: "Nivel: Fácil|Medio|Difícil", la fecha local (es-ES),
 *     "Abierta" | "Cerrada".
 *   - Solo si cerrada: "Veredicto: {verdict}", "Puntuación: {score}/100",
 *     "Pistas usadas: {hints_used}". Una abierta nunca muestra veredicto,
 *     puntuacion ni pistas usadas.
 *   - Clic en el boton -> onOpen(game_id).
 *
 * Tambien, a traves de <App />: en "/archive" (pagina "Archivo de casos", rediseno
 * noir, Issue #46) GET /api/games alimenta la lista, el clic navega a
 * /games/{id} y la lista vacia muestra el mensaje. En "/" el menu enlaza al
 * archivo con el numero de partidas y un fallo de la lista no impide elegir nivel.
 *
 * Trazabilidad: S4-AC-7, S4-AC-9, S4-AC-31 (lista), S4-AC-33 (S4-R-7, R-10, R-29, R-31).
 */
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import GameList from "../src/components/GameList";
import { SOLUTION } from "./accusationHelpers";
import { deferred } from "./helpers";
import {
  CLOSED_GAME_ID,
  CLOSED_SUMMARY,
  GAME_ID,
  OPEN_SUMMARY,
  errorResponse,
  installSlice4Api,
  jsonResponse,
  makeSummary,
} from "./slice4Helpers";

const EMPTY_MESSAGE = "Todavía no tienes investigaciones. Elige un nivel para empezar.";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

const rowOf = (title: string) =>
  within(
    screen
      .getByRole("button", { name: new RegExp(title) })
      .closest("li") as HTMLElement,
  );

describe("rows (S4-AC-7)", () => {
  it("test_s4t7_ac7_shows_title_level_date_and_state_of_an_open_game", () => {
    render(<GameList games={[OPEN_SUMMARY]} onOpen={() => undefined} />);
    const row = rowOf(OPEN_SUMMARY.title);
    expect(row.getByText(OPEN_SUMMARY.title)).toBeTruthy();
    expect(row.getByText(/Nivel: Fácil/)).toBeTruthy();
    expect(row.getByText("Abierta")).toBeTruthy();
    const date = new Date(OPEN_SUMMARY.created_at).toLocaleDateString("es-ES");
    expect(screen.getByRole("list", { name: "Investigaciones guardadas" }).textContent).toContain(date);
  });

  it("test_s4t7_ac7_open_game_shows_no_verdict_score_or_hints_used", () => {
    render(<GameList games={[OPEN_SUMMARY]} onOpen={() => undefined} />);
    expect(screen.queryByText(/Veredicto/)).toBeNull();
    expect(screen.queryByText(/Puntuación/)).toBeNull();
    expect(screen.queryByText(/Pistas usadas/)).toBeNull();
  });

  it("test_s4t7_ac7_closed_game_shows_verdict_score_and_hints_used", () => {
    render(<GameList games={[CLOSED_SUMMARY]} onOpen={() => undefined} />);
    const row = rowOf(CLOSED_SUMMARY.title);
    expect(row.getByText("Cerrada")).toBeTruthy();
    expect(row.getByText("Veredicto: Caso resuelto")).toBeTruthy();
    expect(row.getByText("Puntuación: 80/100")).toBeTruthy();
    expect(row.getByText("Pistas usadas: 2")).toBeTruthy();
    expect(row.queryByText("Abierta")).toBeNull();
  });

  it("test_s4t7_ac31_closed_game_with_zero_hints_shows_pistas_usadas_0", () => {
    const game = makeSummary({ ...CLOSED_SUMMARY, hints_used: 0 });
    render(<GameList games={[game]} onOpen={() => undefined} />);
    expect(screen.getByText("Pistas usadas: 0")).toBeTruthy();
  });

  it("test_s4t7_ac7_keeps_the_received_order_and_one_item_per_game", () => {
    render(<GameList games={[OPEN_SUMMARY, CLOSED_SUMMARY]} onOpen={() => undefined} />);
    const items = within(
      screen.getByRole("list", { name: "Investigaciones guardadas" }),
    ).getAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(items[0].textContent).toContain(OPEN_SUMMARY.title);
    expect(items[1].textContent).toContain(CLOSED_SUMMARY.title);
  });

  it("test_s4t7_ac7_shows_the_label_of_each_level", () => {
    const games = [
      makeSummary({ game_id: "g-medium", title: "Caso medio", level: "medium" }),
      makeSummary({ game_id: "g-hard", title: "Caso difícil", level: "hard" }),
    ];
    render(<GameList games={games} onOpen={() => undefined} />);
    expect(rowOf("Caso medio").getByText(/Nivel: Medio/)).toBeTruthy();
    expect(rowOf("Caso difícil").getByText(/Nivel: Difícil/)).toBeTruthy();
  });

  it("test_s4t7_ac7_does_not_render_internal_identifiers_or_solution_fields", () => {
    render(<GameList games={[OPEN_SUMMARY, CLOSED_SUMMARY]} onOpen={() => undefined} />);
    const html = document.body.innerHTML;
    expect(html).not.toMatch(/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}/);
    expect(html).not.toContain(SOLUTION.method);
  });
});

describe("opening (S4-AC-7, S4-AC-10)", () => {
  it("test_s4t7_ac10_clicking_a_row_calls_onopen_with_its_game_id", () => {
    const onOpen = vi.fn();
    render(<GameList games={[OPEN_SUMMARY, CLOSED_SUMMARY]} onOpen={onOpen} />);
    fireEvent.click(screen.getByRole("button", { name: new RegExp(CLOSED_SUMMARY.title) }));
    expect(onOpen).toHaveBeenCalledTimes(1);
    expect(onOpen).toHaveBeenCalledWith(CLOSED_GAME_ID);
  });
});

describe("empty state (S4-AC-9)", () => {
  it("test_s4t7_ac9_empty_list_shows_the_message_and_no_rows", () => {
    render(<GameList games={[]} onOpen={() => undefined} />);
    expect(screen.getByText(EMPTY_MESSAGE)).toBeTruthy();
    expect(screen.queryAllByRole("listitem")).toHaveLength(0);
  });

  it("test_s4t7_ac9_non_empty_list_does_not_show_the_empty_message", () => {
    render(<GameList games={[OPEN_SUMMARY]} onOpen={() => undefined} />);
    expect(screen.queryByText(EMPTY_MESSAGE)).toBeNull();
  });
});

describe("home menu (S4-AC-7, S4-AC-33)", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/");
  });

  it("test_s4t7_ac7_home_links_to_the_archive_with_the_count_and_shows_no_list", async () => {
    const { calls } = installSlice4Api({ games: [OPEN_SUMMARY, CLOSED_SUMMARY] });
    render(<App />);
    const link = await screen.findByRole("link", { name: /Archivo de casos 2/ });
    expect(link.getAttribute("href")).toBe("/archive");
    expect(screen.getByRole("heading", { name: "Elige la dificultad" })).toBeTruthy();
    expect(screen.queryByRole("heading", { name: "Tus investigaciones" })).toBeNull();
    expect(calls.filter((c) => c.method === "GET" && c.path === "/api/games")).toHaveLength(1);
  });

  it("test_s4t7_ac7_clicking_the_archive_link_opens_the_archive_page", async () => {
    installSlice4Api({ games: [OPEN_SUMMARY] });
    render(<App />);
    fireEvent.click(await screen.findByRole("link", { name: /Archivo de casos/ }));
    await waitFor(() => {
      expect(window.location.pathname).toBe("/archive");
    });
    expect(await screen.findByRole("button", { name: new RegExp(OPEN_SUMMARY.title) })).toBeTruthy();
  });

  it("test_s4t7_ac33_a_failed_list_does_not_block_choosing_a_level", async () => {
    installSlice4Api({
      gamesResponse: () => errorResponse(500, "INTERNAL_ERROR", "Error interno."),
    });
    render(<App />);
    expect(await screen.findByRole("heading", { name: "Elige la dificultad" })).toBeTruthy();
    const easy = await screen.findByRole("button", { name: /Fácil/ });
    expect((easy as HTMLButtonElement).disabled).toBe(false);
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("archive page integration (S4-AC-7, S4-AC-9, S4-AC-33)", () => {
  beforeEach(() => {
    window.history.replaceState(null, "", "/archive");
  });

  it("test_s4t7_ac7_archive_loads_the_list", async () => {
    const { calls } = installSlice4Api({ games: [OPEN_SUMMARY, CLOSED_SUMMARY] });
    render(<App />);
    await screen.findByRole("button", { name: new RegExp(OPEN_SUMMARY.title) });
    expect(screen.getByRole("button", { name: new RegExp(CLOSED_SUMMARY.title) })).toBeTruthy();
    expect(screen.getByRole("heading", { name: "Archivo de casos" })).toBeTruthy();
    expect(screen.getByText("2 expedientes")).toBeTruthy();
    expect(screen.getByRole("link", { name: "Nuevo caso" }).getAttribute("href")).toBe("/");
    expect(calls.filter((c) => c.method === "GET" && c.path === "/api/games")).toHaveLength(1);
  });

  it("test_s4t7_ac10_archive_click_navigates_to_the_game_route", async () => {
    installSlice4Api({ games: [OPEN_SUMMARY, CLOSED_SUMMARY] });
    render(<App />);
    fireEvent.click(await screen.findByRole("button", { name: new RegExp(OPEN_SUMMARY.title) }));
    await waitFor(() => {
      expect(window.location.pathname).toBe(`/games/${GAME_ID}`);
    });
  });

  it("test_s4t7_ac9_archive_with_no_games_shows_the_empty_message", async () => {
    installSlice4Api({ games: [] });
    render(<App />);
    await screen.findByText(EMPTY_MESSAGE);
    expect(screen.getByText("0 expedientes")).toBeTruthy();
  });

  // Correccion del reviewer (S4-R-31 / S4-AC-33): estados de carga y de error de la lista.
  it("test_s4t7_ac33_archive_shows_a_loading_state_while_the_game_list_loads", async () => {
    const gate = deferred<void>();
    installSlice4Api({
      gamesResponse: async () => {
        await gate.promise;
        return jsonResponse(200, [OPEN_SUMMARY]);
      },
    });
    render(<App />);
    expect(await screen.findByText("Cargando investigaciones…")).toBeTruthy();
    gate.resolve();
    await screen.findByRole("button", { name: new RegExp(OPEN_SUMMARY.title) });
    expect(screen.queryByText("Cargando investigaciones…")).toBeNull();
  });

  it("test_s4t7_ac33_archive_a_500_on_the_list_shows_the_backend_message", async () => {
    installSlice4Api({
      gamesResponse: () =>
        errorResponse(500, "INTERNAL_ERROR", "No se pudieron cargar las investigaciones."),
    });
    render(<App />);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("No se pudieron cargar las investigaciones.");
    expect(screen.queryByText("Cargando investigaciones…")).toBeNull();
    expect(screen.getByRole("link", { name: "Nuevo caso" })).toBeTruthy();
  });

  it("test_s4t7_ac33_archive_a_404_on_the_list_shows_neither_alert_nor_list", async () => {
    installSlice4Api({
      gamesResponse: () => errorResponse(404, "NOT_FOUND", "Recurso no encontrado."),
    });
    render(<App />);
    await waitFor(() => {
      expect(screen.queryByText("Cargando investigaciones…")).toBeNull();
    });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("heading", { name: "Tus investigaciones" })).toBeNull();
  });

  it("test_s4t7_ac8_archive_dom_and_network_do_not_expose_the_solution_of_open_games", async () => {
    const { calls } = installSlice4Api({ games: [OPEN_SUMMARY] });
    render(<App />);
    await screen.findByRole("button", { name: new RegExp(OPEN_SUMMARY.title) });
    const html = document.body.innerHTML;
    for (const secret of [SOLUTION.method, SOLUTION.motive, SOLUTION.theft_time, ...SOLUTION.timeline]) {
      expect(html).not.toContain(secret);
    }
    expect(calls.some((c) => c.path.endsWith("/accusation"))).toBe(false);
  });
});
