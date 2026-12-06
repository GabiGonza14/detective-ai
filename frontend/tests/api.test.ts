import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  createGame,
  fetchLevels,
  getGame,
  inspectLocation,
  listEvidence,
} from "../src/api";
import {
  GAME_ID,
  GENERIC_ERROR_MESSAGE,
  LOCATIONS,
  errorResponse,
  installFakeApi,
  jsonResponse,
} from "./helpers";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

describe("api client requests (T11, AC-1, AC-31)", () => {
  it("test_t11_ac31_create_game_body_is_exactly_level", async () => {
    const { calls } = installFakeApi();
    await createGame("easy");
    const post = calls.find((c) => c.method === "POST");
    expect(post?.path).toBe("/api/games");
    expect(post?.body).not.toBeNull();
    expect(JSON.parse(post?.body ?? "null")).toEqual({ level: "easy" });
  });

  it("test_t11_ac1_fetch_levels_uses_get_levels", async () => {
    const { calls } = installFakeApi();
    await fetchLevels();
    expect(calls).toHaveLength(1);
    expect(calls[0]).toMatchObject({ method: "GET", path: "/api/levels" });
  });

  it("test_t11_ac13_get_game_uses_get_game_path", async () => {
    const { calls } = installFakeApi();
    await getGame(GAME_ID);
    expect(calls[0]).toMatchObject({
      method: "GET",
      path: `/api/games/${GAME_ID}`,
    });
  });

  it("test_t11_ac29_inspect_location_posts_to_inspection_path", async () => {
    const { calls } = installFakeApi();
    await inspectLocation(GAME_ID, LOCATIONS[0].id);
    expect(calls[0]).toMatchObject({
      method: "POST",
      path: `/api/games/${GAME_ID}/locations/${LOCATIONS[0].id}/inspection`,
    });
  });

  it("test_t11_ac29_list_evidence_uses_get_evidence_path", async () => {
    const { calls } = installFakeApi();
    await listEvidence(GAME_ID);
    expect(calls[0]).toMatchObject({
      method: "GET",
      path: `/api/games/${GAME_ID}/evidence`,
    });
  });

  it("test_t11_no_request_carries_a_seed", async () => {
    const { calls } = installFakeApi();
    await fetchLevels();
    await createGame("easy");
    await getGame(GAME_ID);
    await inspectLocation(GAME_ID, LOCATIONS[0].id);
    await listEvidence(GAME_ID);
    for (const call of calls) {
      expect(`${call.path} ${call.body ?? ""}`.toLowerCase()).not.toContain(
        "seed",
      );
    }
  });
});

describe("api client errors (T11, AC-24)", () => {
  it("test_t11_ac24_api_error_exposes_code_message_and_status", async () => {
    installFakeApi({
      createResponse: () =>
        errorResponse(
          503,
          "AI_UNAVAILABLE",
          "El generador no está disponible. Inténtalo de nuevo.",
        ),
    });
    const failure = createGame("easy");
    await expect(failure).rejects.toBeInstanceOf(ApiError);
    await expect(failure).rejects.toMatchObject({
      code: "AI_UNAVAILABLE",
      message: "El generador no está disponible. Inténtalo de nuevo.",
      status: 503,
    });
  });

  it("test_t11_ac24_non_json_error_body_gets_generic_message", async () => {
    installFakeApi({
      createResponse: () =>
        new Response("<html>Internal error</html>", { status: 500 }),
    });
    await expect(createGame("easy")).rejects.toMatchObject({
      message: GENERIC_ERROR_MESSAGE,
      status: 500,
    });
  });

  it("test_t11_ac24_json_without_error_format_gets_generic_message", async () => {
    installFakeApi({
      createResponse: () => jsonResponse(502, { detail: "traceback leak" }),
    });
    const failure = createGame("easy");
    await expect(failure).rejects.toMatchObject({
      message: GENERIC_ERROR_MESSAGE,
    });
    await expect(failure).rejects.not.toMatchObject({
      message: "traceback leak",
    });
  });
});

describe("api client timeout (T11, plan section 9)", () => {
  it("test_t11_request_is_aborted_after_320_seconds", async () => {
    vi.useFakeTimers();
    vi.stubGlobal(
      "fetch",
      vi.fn(
        (_input: RequestInfo | URL, init?: RequestInit): Promise<Response> =>
          new Promise<Response>((_resolve, reject) => {
            init?.signal?.addEventListener("abort", () => {
              reject(new DOMException("aborted", "AbortError"));
            });
          }),
      ),
    );
    let settled = false;
    const pending = createGame("easy").then(
      () => {
        settled = true;
      },
      () => {
        settled = true;
      },
    );
    await vi.advanceTimersByTimeAsync(319_000);
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(2_000);
    await pending;
    expect(settled).toBe(true);
  });
});
