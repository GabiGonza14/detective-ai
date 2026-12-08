import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ApiError,
  TURN_TIMEOUT_MS,
  createGame,
  fetchLevels,
  getConversation,
  getGame,
  inspectLocation,
  listEvidence,
  sendMessage,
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

const SUSPECT_ID = "cccccccc-0000-4000-8000-000000000001";

function stubFetch(response: () => Response | Promise<Response>) {
  const mock = vi.fn(
    async (_input: RequestInfo | URL, _init?: RequestInit) => response(),
  );
  vi.stubGlobal("fetch", mock);
  return mock;
}

describe("api client interrogation (S2-T10, plan section 6)", () => {
  it("test_s2t10_get_conversation_uses_get_and_parses_dto", async () => {
    const dto = {
      suspect_id: SUSPECT_ID,
      turns: [{ index: 1, player_message: "Hola", suspect_reply: "Buenas." }],
      turn_limit: 20,
      turns_remaining: 19,
    };
    const mock = stubFetch(() => jsonResponse(200, dto));
    const result = await getConversation(GAME_ID, SUSPECT_ID);
    expect(result).toEqual(dto);
    const [url, init] = mock.mock.calls[0];
    expect(String(url)).toBe(
      `/api/games/${GAME_ID}/suspects/${SUSPECT_ID}/conversation`,
    );
    expect((init?.method ?? "GET").toUpperCase()).toBe("GET");
  });

  it("test_s2t10_send_message_posts_json_body_and_parses_201", async () => {
    const dto = {
      index: 2,
      player_message: "¿Dónde estabas?",
      suspect_reply: "En el despacho.",
      turns_remaining: 18,
    };
    const mock = stubFetch(() => jsonResponse(201, dto));
    const result = await sendMessage(GAME_ID, SUSPECT_ID, "¿Dónde estabas?");
    expect(result).toEqual(dto);
    const [url, init] = mock.mock.calls[0];
    expect(String(url)).toBe(
      `/api/games/${GAME_ID}/suspects/${SUSPECT_ID}/messages`,
    );
    expect(init?.method).toBe("POST");
    expect(JSON.parse(String(init?.body))).toEqual({
      message: "¿Dónde estabas?",
    });
    const headers = new Headers(init?.headers);
    expect(headers.get("Content-Type")).toBe("application/json");
  });

  it("test_s2t10_send_message_body_has_only_message", async () => {
    const mock = stubFetch(() =>
      jsonResponse(201, {
        index: 1,
        player_message: "x",
        suspect_reply: "y",
        turns_remaining: 19,
      }),
    );
    await sendMessage(GAME_ID, SUSPECT_ID, "x");
    const body = JSON.parse(String(mock.mock.calls[0][1]?.body)) as object;
    expect(Object.keys(body)).toEqual(["message"]);
  });

  it("test_s2t10_ids_are_url_encoded_in_both_paths", async () => {
    const mock = stubFetch(() =>
      jsonResponse(200, {
        suspect_id: "a/b",
        turns: [],
        turn_limit: 20,
        turns_remaining: 20,
      }),
    );
    await getConversation(GAME_ID, "a/b?c");
    expect(String(mock.mock.calls[0][0])).toBe(
      `/api/games/${GAME_ID}/suspects/a%2Fb%3Fc/conversation`,
    );
  });

  it("test_s2t10_get_conversation_error_is_typed_api_error", async () => {
    stubFetch(() =>
      errorResponse(
        404,
        "SUSPECT_NOT_FOUND",
        "No se encontró la investigación o el sospechoso.",
      ),
    );
    const failure = getConversation(GAME_ID, SUSPECT_ID);
    await expect(failure).rejects.toBeInstanceOf(ApiError);
    await expect(failure).rejects.toMatchObject({
      code: "SUSPECT_NOT_FOUND",
      message: "No se encontró la investigación o el sospechoso.",
      status: 404,
    });
  });

  it("test_s2t10_send_message_error_is_typed_api_error", async () => {
    stubFetch(() =>
      errorResponse(
        409,
        "TURN_LIMIT_REACHED",
        "Has alcanzado el máximo de 20 preguntas a este sospechoso. Su conversación sigue disponible.",
      ),
    );
    const failure = sendMessage(GAME_ID, SUSPECT_ID, "otra");
    await expect(failure).rejects.toBeInstanceOf(ApiError);
    await expect(failure).rejects.toMatchObject({
      code: "TURN_LIMIT_REACHED",
      status: 409,
    });
  });

  it("test_s2t10_send_message_non_json_error_gets_generic_message", async () => {
    stubFetch(() => new Response("<html>x</html>", { status: 500 }));
    await expect(sendMessage(GAME_ID, SUSPECT_ID, "hola")).rejects.toMatchObject({
      message: GENERIC_ERROR_MESSAGE,
      status: 500,
    });
  });

  it("test_s2t10_send_message_json_without_error_format_gets_generic_message", async () => {
    stubFetch(() => jsonResponse(502, { detail: "traceback leak" }));
    const failure = sendMessage(GAME_ID, SUSPECT_ID, "hola");
    await expect(failure).rejects.toMatchObject({
      message: GENERIC_ERROR_MESSAGE,
    });
    await expect(failure).rejects.not.toMatchObject({
      message: "traceback leak",
    });
  });

  it("test_s2t10_get_conversation_network_failure_is_network_error", async () => {
    vi.stubGlobal(
      "fetch",
      vi.fn(async () => {
        throw new TypeError("offline");
      }),
    );
    await expect(getConversation(GAME_ID, SUSPECT_ID)).rejects.toMatchObject({
      code: "NETWORK_ERROR",
      message: GENERIC_ERROR_MESSAGE,
    });
  });
});

describe("api client turn timeout (S2-T10, plan section 7)", () => {
  function hangingFetch() {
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
  }

  it("test_s2t10_turn_timeout_constant_is_75_seconds", () => {
    expect(TURN_TIMEOUT_MS).toBe(75_000);
  });

  it("test_s2t10_send_message_is_aborted_after_75_seconds_with_client_timeout", async () => {
    vi.useFakeTimers();
    hangingFetch();
    let settled = false;
    const pending = sendMessage(GAME_ID, SUSPECT_ID, "hola").then(
      () => {
        settled = true;
        return null;
      },
      (error: unknown) => {
        settled = true;
        return error;
      },
    );
    await vi.advanceTimersByTimeAsync(74_000);
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(2_000);
    const error = await pending;
    expect(settled).toBe(true);
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({ code: "CLIENT_TIMEOUT", status: 0 });
  });

  it("test_s2t10_turn_timeout_does_not_use_the_320s_generation_timeout", async () => {
    vi.useFakeTimers();
    hangingFetch();
    const pending = sendMessage(GAME_ID, SUSPECT_ID, "hola").catch(
      (e: unknown) => e,
    );
    await vi.advanceTimersByTimeAsync(80_000);
    expect(await pending).toBeInstanceOf(ApiError);
  });

  it("test_s2t10_get_conversation_keeps_the_generic_timeout", async () => {
    vi.useFakeTimers();
    hangingFetch();
    let settled = false;
    const pending = getConversation(GAME_ID, SUSPECT_ID).then(
      () => {
        settled = true;
      },
      () => {
        settled = true;
      },
    );
    await vi.advanceTimersByTimeAsync(100_000);
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(221_000);
    await pending;
    expect(settled).toBe(true);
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
