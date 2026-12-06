import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import {
  GAME_ID,
  GENERIC_ERROR_MESSAGE,
  TITLE,
  deferred,
  errorResponse,
  installFakeApi,
  jsonResponse,
} from "./helpers";

beforeEach(() => {
  window.history.replaceState(null, "", "/");
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

async function clickEasy(): Promise<void> {
  const easy = await screen.findByRole("button", { name: /Fácil/ });
  fireEvent.click(easy);
}

describe("level selector (T11, AC-1, AC-23)", () => {
  it("test_t11_ac1_selector_enables_easy_and_disables_medium_and_hard", async () => {
    installFakeApi();
    render(<App />);
    const easy = await screen.findByRole("button", { name: /Fácil/ });
    const medium = await screen.findByRole("button", { name: /Medio/ });
    const hard = await screen.findByRole("button", { name: /Difícil/ });
    expect((easy as HTMLButtonElement).disabled).toBe(false);
    expect((medium as HTMLButtonElement).disabled).toBe(true);
    expect((hard as HTMLButtonElement).disabled).toBe(true);
  });

  it("test_t11_ac1_unavailable_levels_show_proximamente", async () => {
    installFakeApi();
    render(<App />);
    await screen.findByRole("button", { name: /Medio/ });
    expect(screen.getAllByText(/Próximamente/)).toHaveLength(2);
  });

  it("test_t11_ac1_clicking_disabled_level_sends_no_post", async () => {
    const { calls } = installFakeApi();
    render(<App />);
    const medium = await screen.findByRole("button", { name: /Medio/ });
    fireEvent.click(medium);
    expect(calls.filter((c) => c.method === "POST")).toHaveLength(0);
  });
});

describe("generation flow (T11, AC-12, AC-23, AC-31)", () => {
  it("test_t11_ac12_loading_state_is_visible_while_post_is_pending", async () => {
    const gate = deferred<Response>();
    installFakeApi({ createResponse: () => gate.promise });
    render(<App />);
    await clickEasy();
    const status = await screen.findByRole("status");
    expect(status.textContent).toContain("Generando el caso…");
    gate.resolve(jsonResponse(201, { game_id: GAME_ID }));
    await screen.findByRole("heading", { level: 2, name: TITLE });
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("test_t11_ac31_post_body_is_exactly_level_easy", async () => {
    const { calls } = installFakeApi();
    render(<App />);
    await clickEasy();
    await screen.findByRole("heading", { level: 2, name: TITLE });
    const posts = calls.filter(
      (c) => c.method === "POST" && c.path === "/api/games",
    );
    expect(posts).toHaveLength(1);
    expect(JSON.parse(posts[0].body ?? "null")).toEqual({ level: "easy" });
  });

  it("test_t11_ac31_no_request_and_no_dom_contain_seed", async () => {
    const { calls } = installFakeApi();
    render(<App />);
    await clickEasy();
    await screen.findByRole("heading", { level: 2, name: TITLE });
    for (const call of calls) {
      expect(`${call.path} ${call.body ?? ""}`.toLowerCase()).not.toContain(
        "seed",
      );
    }
    expect(document.body.innerHTML.toLowerCase()).not.toContain("seed");
  });

  it("test_t11_d12_successful_creation_navigates_to_games_path", async () => {
    installFakeApi();
    render(<App />);
    await clickEasy();
    await screen.findByRole("heading", { level: 2, name: TITLE });
    expect(window.location.pathname).toBe(`/games/${GAME_ID}`);
  });

  it("test_t11_d12_new_investigation_returns_to_selector", async () => {
    installFakeApi();
    render(<App />);
    await clickEasy();
    await screen.findByRole("heading", { level: 2, name: TITLE });
    fireEvent.click(screen.getByRole("button", { name: "Nueva investigación" }));
    await screen.findByRole("button", { name: /Fácil/ });
    expect(window.location.pathname).toBe("/");
    expect(screen.queryByRole("heading", { level: 2, name: TITLE })).toBeNull();
  });
});

describe("errors (T11, AC-24)", () => {
  it("test_t11_ac24_api_error_message_is_shown_in_alert", async () => {
    installFakeApi({
      createResponse: () =>
        errorResponse(
          503,
          "AI_UNAVAILABLE",
          "El generador no está disponible. Inténtalo de nuevo.",
        ),
    });
    render(<App />);
    await clickEasy();
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(
      "El generador no está disponible. Inténtalo de nuevo.",
    );
    expect(window.location.pathname).toBe("/");
  });

  it("test_t11_ac24_error_without_api_format_shows_generic_message", async () => {
    installFakeApi({
      createResponse: () => new Response("boom", { status: 500 }),
    });
    render(<App />);
    await clickEasy();
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(GENERIC_ERROR_MESSAGE);
    expect(alert.textContent).not.toContain("boom");
  });

  it("test_t11_ac24_generation_error_offers_retry_and_back_to_start", async () => {
    const { calls } = installFakeApi({
      createResponse: () =>
        errorResponse(
          502,
          "GENERATION_FAILED",
          "No se pudo generar el caso. Inténtalo de nuevo.",
        ),
    });
    render(<App />);
    await clickEasy();
    await screen.findByRole("alert");
    expect(screen.getByRole("button", { name: "Volver al inicio" })).toBeTruthy();
    fireEvent.click(screen.getByRole("button", { name: "Reintentar" }));
    await waitFor(() => {
      expect(
        calls.filter((c) => c.method === "POST" && c.path === "/api/games"),
      ).toHaveLength(2);
    });
  });

  it("test_t11_ac24_back_to_start_returns_to_selector", async () => {
    installFakeApi({
      createResponse: () =>
        errorResponse(
          503,
          "AI_UNAVAILABLE",
          "El generador no está disponible. Inténtalo de nuevo.",
        ),
    });
    render(<App />);
    await clickEasy();
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: "Volver al inicio" }));
    await screen.findByRole("button", { name: /Fácil/ });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(window.location.pathname).toBe("/");
  });
});

describe("direct access and reload (T11, D12, AC-15)", () => {
  it("test_t11_d12_app_boots_into_case_file_from_games_path", async () => {
    window.history.replaceState(null, "", `/games/${GAME_ID}`);
    const { calls } = installFakeApi();
    render(<App />);
    await screen.findByRole("heading", { level: 2, name: TITLE });
    expect(
      calls.some((c) => c.method === "GET" && c.path === `/api/games/${GAME_ID}`),
    ).toBe(true);
    expect(
      calls.filter((c) => c.method === "POST" && c.path === "/api/games"),
    ).toHaveLength(0);
    expect(screen.queryByRole("button", { name: /Fácil/ })).toBeNull();
  });

  it("test_t11_ac15_unknown_game_shows_api_message_without_retry", async () => {
    window.history.replaceState(null, "", `/games/${GAME_ID}`);
    installFakeApi({
      gameResponse: () =>
        errorResponse(404, "GAME_NOT_FOUND", "No se encontró la investigación."),
    });
    render(<App />);
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("No se encontró la investigación.");
    expect(screen.queryByRole("button", { name: "Reintentar" })).toBeNull();
    expect(screen.getByRole("button", { name: "Volver al inicio" })).toBeTruthy();
  });
});
