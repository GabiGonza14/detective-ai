/*
 * S3-T13 (fase Red): cliente de la API de acusacion (src/api.ts).
 *
 * Interfaz impuesta (nuevos exports de `frontend/src/api.ts`):
 *
 *   export const ACCUSATION_TIMEOUT_MS = 75_000;   // plan.md §7
 *   export interface Motive { id: string; label: string }
 *   export interface AccusationInput {
 *     suspect_id: string; motive_id: string;
 *     evidence_ids: string[]; reasoning: string;
 *   }
 *   export interface AccusationResult {            // AccusationResultDto, plan.md §6
 *     verdict: string; score: number;
 *     culprit: { correct: boolean; points: number };
 *     motive: { correct: boolean; points: number };
 *     evidence: { points: number; pertinent: Evidence[]; not_pertinent: Evidence[] };
 *     accusation: { suspect_id: string; suspect_name: string;
 *                   motive_label: string; reasoning: string };
 *     feedback: { source: "llm" | "fallback"; text: string; notice: string | null };
 *     solution: { culprit_name: string; method: string; motive: string;
 *                 theft_time: string; timeline: string[] };
 *   }
 *   CaseFile gana `closed: boolean`.
 *
 *   fetchMotives(): Promise<Motive[]>                       GET  /api/motives
 *   submitAccusation(gameId, input): Promise<AccusationResult>
 *                                    POST /api/games/{id}/accusation, JSON,
 *                                    timeout ACCUSATION_TIMEOUT_MS
 *   getAccusation(gameId): Promise<AccusationResult>        GET  /api/games/{id}/accusation
 *
 * Los errores usan ApiError (code, message, status) como el resto del cliente.
 *
 * Trazabilidad: S3-AC-1 (motivos), S3-AC-3/28 (envio y errores), S3-AC-29 (GET).
 */
import { afterEach, describe, expect, it, vi } from "vitest";

import {
  ACCUSATION_TIMEOUT_MS,
  ApiError,
  fetchMotives,
  getAccusation,
  submitAccusation,
} from "../src/api";
import { GAME_ID, errorResponse } from "./helpers";
import {
  ALL_EVIDENCE,
  MARTIN,
  MOTIVES,
  accusationGets,
  accusationPosts,
  installAccusationApi,
  makeResult,
} from "./accusationHelpers";

afterEach(() => {
  vi.unstubAllGlobals();
  vi.useRealTimers();
});

const INPUT = {
  suspect_id: MARTIN.id,
  motive_id: MOTIVES[0].id,
  evidence_ids: [ALL_EVIDENCE[0].id, ALL_EVIDENCE[2].id],
  reasoning: "La vitrina fue forzada por alguien con acceso nocturno.",
};

describe("accusation api client (S3-T13)", () => {
  it("test_s3t13_ac1_fetch_motives_uses_get_motives_and_returns_the_list", async () => {
    const { calls } = installAccusationApi();
    const motives = await fetchMotives();
    expect(calls).toHaveLength(1);
    expect(calls[0]).toMatchObject({ method: "GET", path: "/api/motives" });
    expect(motives).toEqual(MOTIVES);
    expect(motives).toHaveLength(7);
  });

  it("test_s3t13_ac3_submit_accusation_posts_json_body_exactly", async () => {
    const { calls } = installAccusationApi();
    const result = await submitAccusation(GAME_ID, INPUT);
    const posts = accusationPosts(calls);
    expect(posts).toHaveLength(1);
    expect(JSON.parse(posts[0].body ?? "null")).toEqual(INPUT);
    expect(result.verdict).toBe("Caso resuelto");
    expect(result.score).toBe(80);
  });

  it("test_s3t13_ac3_submit_accusation_sends_json_content_type", async () => {
    const { fetchMock } = installAccusationApi();
    await submitAccusation(GAME_ID, INPUT);
    const init = fetchMock.mock.calls[0][1] as RequestInit;
    expect(new Headers(init.headers).get("Content-Type")).toBe("application/json");
  });

  it("test_s3t13_ac29_get_accusation_uses_get_on_the_accusation_path", async () => {
    const { calls } = installAccusationApi({ closed: true });
    const result = await getAccusation(GAME_ID);
    const gets = accusationGets(calls);
    expect(gets).toHaveLength(1);
    expect(result).toEqual(makeResult());
  });

  it("test_s3t13_ac28_submit_error_is_an_api_error_with_backend_message", async () => {
    installAccusationApi({
      postAccusation: () =>
        errorResponse(422, "INVALID_ACCUSATION", "Revisa la acusación: faltan datos."),
    });
    const error = await submitAccusation(GAME_ID, INPUT).then(
      () => null,
      (e: unknown) => e,
    );
    expect(error).toBeInstanceOf(ApiError);
    expect(error).toMatchObject({
      code: "INVALID_ACCUSATION",
      status: 422,
      message: "Revisa la acusación: faltan datos.",
    });
  });

  it("test_s3t13_ac19_submit_on_closed_game_is_game_closed_409", async () => {
    installAccusationApi({ closed: true });
    const error = await submitAccusation(GAME_ID, INPUT).then(
      () => null,
      (e: unknown) => e,
    );
    expect(error).toMatchObject({ code: "GAME_CLOSED", status: 409 });
  });

  it("test_s3t13_ac29_get_accusation_when_not_closed_is_game_not_closed_409", async () => {
    installAccusationApi({ closed: false });
    const error = await getAccusation(GAME_ID).then(
      () => null,
      (e: unknown) => e,
    );
    expect(error).toMatchObject({ code: "GAME_NOT_CLOSED", status: 409 });
  });
});

describe("accusation request timeout (plan.md §7)", () => {
  it("test_s3t13_accusation_timeout_constant_is_75_seconds", () => {
    expect(ACCUSATION_TIMEOUT_MS).toBe(75_000);
  });

  it("test_s3t13_submit_accusation_is_aborted_after_75_seconds_with_client_timeout", async () => {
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
    const pending = submitAccusation(GAME_ID, INPUT).then(
      () => {
        settled = true;
        return null;
      },
      (error: unknown) => {
        settled = true;
        return error;
      },
    );
    await vi.advanceTimersByTimeAsync(ACCUSATION_TIMEOUT_MS - 1_000);
    expect(settled).toBe(false);
    await vi.advanceTimersByTimeAsync(1_500);
    const error = await pending;
    expect(error).toMatchObject({ code: "CLIENT_TIMEOUT" });
  });
});
