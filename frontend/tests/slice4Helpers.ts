/*
 * S4-T7 (fase Red): fake con estado de la API publica del slice 4.
 *
 * Fuente unica de datos de las pruebas de GameList, NotesPanel, HintPanel,
 * LevelSelector, ResultView (pistas usadas), CaseFileView (nivel) y de la
 * pantalla inicial. No importa nada de `src/` para que un componente ausente
 * falle en la prueba y no en este archivo.
 *
 * Rutas simuladas (plan.md 3.4 y 4.4):
 *   GET    /api/levels
 *   GET    /api/games                       -> lista de GameSummary
 *   GET    /api/games/{id}                  -> expediente con `level` y `closed`
 *   GET    /api/games/{id}/evidence
 *   GET    /api/games/{id}/accusation       -> 200 si cerrada, 409 si no
 *   GET    /api/games/{id}/suspects/{s}/conversation
 *   GET    /api/games/{id}/notes            -> {notes, limit: 50}
 *   POST   /api/games/{id}/notes            -> 201 nota | error
 *   PUT    /api/games/{id}/notes/{note_id}  -> 200 nota | error
 *   DELETE /api/games/{id}/notes/{note_id}  -> 204 | error
 *   GET    /api/games/{id}/hints            -> {hints, limit, remaining}
 *   POST   /api/games/{id}/hints            -> 201 {index, text, remaining} | 409
 */
import { vi } from "vitest";

import {
  DISCOVERY_TIME,
  GAME_ID,
  LEVELS,
  LOCATIONS,
  TITLE,
  errorResponse,
  jsonResponse,
} from "./helpers";
import type { RecordedCall } from "./helpers";
import { SUSPECTS, makeResult } from "./accusationHelpers";

export { GAME_ID, TITLE, errorResponse, jsonResponse };

export const OTHER_GAME_ID = "223e4567-e89b-42d3-a456-426614174111";
export const CLOSED_GAME_ID = "323e4567-e89b-42d3-a456-426614174222";

export interface GameSummary {
  game_id: string;
  title: string;
  level: string;
  created_at: string;
  closed: boolean;
  verdict: string | null;
  score: number | null;
  hints_used: number;
}

export interface NoteFixture {
  id: string;
  text: string;
  created_at: string;
  updated_at: string;
}

export interface HintFixture {
  index: number;
  text: string;
}

export const NOTE_LIMIT = 50;
export const NOTE_MAX_LENGTH = 500;

export const NOTICE_MESSAGES = {
  invalidNote: "Escribe una nota de 1 a 500 caracteres, sin caracteres especiales de control.",
  noteLimit: "Has alcanzado el máximo de 50 notas en esta investigación.",
  noteNotFound: "No se encontró la nota.",
  gameClosed: "La investigación está cerrada.",
  hintLimit: "No quedan pistas en esta investigación.",
  noUsefulHint: "Ahora no hay ninguna pista nueva. Repasa tus notas y las evidencias.",
};

export const HINT_TEXTS = [
  "Aún no has inspeccionado Sala de joyería. Revísalo: puede aportar evidencias.",
  "Todavía no has interrogado a Lucía Ferrer. Pregúntale dónde estaba y qué vio.",
  "Compara la coartada que declara cada sospechoso con los lugares y las horas de las evidencias.",
  "Busca contradicciones: si una evidencia sitúa a alguien en un lugar distinto del que declara, pregúntale por ello.",
];

export function makeNote(n: number, text?: string): NoteFixture {
  return {
    id: `dddddddd-0000-4000-8000-00000000000${String(n)}`,
    text: text ?? `Nota de prueba ${String(n)}`,
    created_at: `2026-12-09T10:0${String(n)}:00+00:00`,
    updated_at: `2026-12-09T10:0${String(n)}:00+00:00`,
  };
}

export function makeSummary(overrides: Partial<GameSummary> = {}): GameSummary {
  return {
    game_id: GAME_ID,
    title: TITLE,
    level: "easy",
    created_at: "2026-12-09T15:30:00+00:00",
    closed: false,
    verdict: null,
    score: null,
    hints_used: 0,
    ...overrides,
  };
}

export const OPEN_SUMMARY = makeSummary();
export const CLOSED_SUMMARY = makeSummary({
  game_id: CLOSED_GAME_ID,
  title: "Robo en el museo Alba",
  created_at: "2026-12-08T09:15:00+00:00",
  closed: true,
  verdict: "Caso resuelto",
  score: 80,
  hints_used: 2,
});

export interface Slice4Options {
  closed?: boolean;
  level?: string;
  hintLimit?: number;
  notes?: NoteFixture[];
  hints?: HintFixture[];
  games?: GameSummary[];
  gamesResponse?: () => Response | Promise<Response>;
  /** Retiene las respuestas GET de notas / pistas hasta que se resuelva. */
  notesGate?: Promise<void>;
  hintsGate?: Promise<void>;
  /** Retiene las respuestas de escritura hasta que se resuelva. */
  writeGate?: Promise<void>;
  postNote?: (body: string | null) => Response | Promise<Response>;
  putNote?: (body: string | null) => Response | Promise<Response>;
  deleteNote?: () => Response | Promise<Response>;
  postHint?: () => Response | Promise<Response>;
  notesGetResponse?: () => Response | Promise<Response>;
  hintsGetResponse?: () => Response | Promise<Response>;
}

interface State {
  options: Slice4Options;
  notes: NoteFixture[];
  hints: HintFixture[];
  nextNote: number;
}

type Routed = Response | Promise<Response> | undefined;

function urlOf(input: RequestInfo | URL): string {
  if (typeof input === "string") return input;
  if (input instanceof URL) return input.href;
  return input.url;
}

function caseFile(state: State) {
  return {
    game_id: GAME_ID,
    title: TITLE,
    level: state.options.level ?? "easy",
    discovery_time: DISCOVERY_TIME,
    origin: "llm" as const,
    victim: {
      name: "Elena Robles",
      relation: "coleccionista",
      description: "Una mecenas que abrió su colección al público.",
    },
    stolen_item: {
      name: "broche de esmeraldas",
      description: "Una joya antigua engarzada en plata vieja.",
    },
    suspects: SUSPECTS,
    locations: LOCATIONS.map((l) => ({ ...l, inspected: false })),
    closed: state.options.closed ?? false,
  };
}

async function gated(gate: Promise<void> | undefined, r: () => Response | Promise<Response>) {
  if (gate) await gate;
  return r();
}

function routeGameReads(state: State, method: string, path: string): Routed {
  if (method !== "GET") return undefined;
  if (path === "/api/levels") return jsonResponse(200, LEVELS);
  if (path === "/api/games") {
    if (state.options.gamesResponse) return state.options.gamesResponse();
    return jsonResponse(200, state.options.games ?? []);
  }
  if (path === `/api/games/${GAME_ID}`) return jsonResponse(200, caseFile(state));
  if (path === `/api/games/${GAME_ID}/evidence`) {
    return jsonResponse(200, { evidence: [] });
  }
  if (path === `/api/games/${GAME_ID}/accusation`) {
    return state.options.closed
      ? jsonResponse(200, makeResult())
      : errorResponse(409, "GAME_NOT_CLOSED", "Todavía no has presentado tu acusación.");
  }
  if (/^\/api\/games\/[^/]+\/suspects\/[^/]+\/conversation$/.test(path)) {
    return jsonResponse(200, {
      suspect_id: path.split("/")[5],
      turns: [],
      turn_limit: 20,
      turns_remaining: 20,
    });
  }
  return undefined;
}

function routeNotes(state: State, method: string, path: string, body: string | null): Routed {
  const base = `/api/games/${GAME_ID}/notes`;
  const o = state.options;
  if (method === "GET" && path === base) {
    return gated(o.notesGate, () =>
      o.notesGetResponse
        ? o.notesGetResponse()
        : jsonResponse(200, { notes: state.notes, limit: NOTE_LIMIT }),
    );
  }
  if (method === "POST" && path === base) {
    return gated(o.writeGate, () => {
      if (o.postNote) return o.postNote(body);
      if (o.closed) return errorResponse(409, "GAME_CLOSED", NOTICE_MESSAGES.gameClosed);
      const text = (JSON.parse(body ?? "{}") as { text?: string }).text ?? "";
      if (text.trim() === "" || text.length > NOTE_MAX_LENGTH) {
        return errorResponse(422, "INVALID_NOTE", NOTICE_MESSAGES.invalidNote);
      }
      state.nextNote += 1;
      const note = makeNote(state.nextNote, text.trim());
      state.notes.push(note);
      return jsonResponse(201, note);
    });
  }
  const item = new RegExp(`^${base}/([^/]+)$`).exec(path);
  if (item && method === "PUT") {
    return gated(o.writeGate, () => {
      if (o.putNote) return o.putNote(body);
      const text = (JSON.parse(body ?? "{}") as { text?: string }).text ?? "";
      const note = state.notes.find((n) => n.id === item[1]);
      if (!note) return errorResponse(404, "NOTE_NOT_FOUND", NOTICE_MESSAGES.noteNotFound);
      if (text.trim() === "") {
        return errorResponse(422, "INVALID_NOTE", NOTICE_MESSAGES.invalidNote);
      }
      note.text = text.trim();
      return jsonResponse(200, note);
    });
  }
  if (item && method === "DELETE") {
    return gated(o.writeGate, () => {
      if (o.deleteNote) return o.deleteNote();
      const index = state.notes.findIndex((n) => n.id === item[1]);
      if (index < 0) return errorResponse(404, "NOTE_NOT_FOUND", NOTICE_MESSAGES.noteNotFound);
      state.notes.splice(index, 1);
      return new Response(null, { status: 204 });
    });
  }
  return undefined;
}

function routeHints(state: State, method: string, path: string): Routed {
  if (path !== `/api/games/${GAME_ID}/hints`) return undefined;
  const o = state.options;
  const limit = o.hintLimit ?? 3;
  const remaining = () => limit - state.hints.length;
  if (method === "GET") {
    return gated(o.hintsGate, () =>
      o.hintsGetResponse
        ? o.hintsGetResponse()
        : jsonResponse(200, { hints: state.hints, limit, remaining: remaining() }),
    );
  }
  if (method === "POST") {
    return gated(o.writeGate, () => {
      if (o.postHint) return o.postHint();
      if (o.closed) return errorResponse(409, "GAME_CLOSED", NOTICE_MESSAGES.gameClosed);
      if (remaining() <= 0) {
        return errorResponse(409, "HINT_LIMIT_REACHED", NOTICE_MESSAGES.hintLimit);
      }
      const hint = { index: state.hints.length, text: HINT_TEXTS[state.hints.length] };
      state.hints.push(hint);
      return jsonResponse(201, { ...hint, remaining: remaining() });
    });
  }
  return undefined;
}

/** Instala el fake con estado como `fetch` global. */
export function installSlice4Api(options: Slice4Options = {}) {
  const calls: RecordedCall[] = [];
  const state: State = {
    options,
    notes: (options.notes ?? []).map((note) => ({ ...note })),
    hints: [...(options.hints ?? [])],
    nextNote: 20,
  };
  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const path = new URL(urlOf(input), "http://localhost").pathname;
      const method = (init?.method ?? "GET").toUpperCase();
      const body = typeof init?.body === "string" ? init.body : null;
      calls.push({ method, path, body });
      const routed =
        routeGameReads(state, method, path) ??
        routeNotes(state, method, path, body) ??
        routeHints(state, method, path);
      return routed ?? errorResponse(404, "NOT_FOUND", "Recurso no encontrado.");
    },
  );
  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock, state };
}

export const callsTo = (calls: RecordedCall[], method: string, suffix: string) =>
  calls.filter(
    (c) => c.method === method && c.path === `/api/games/${GAME_ID}${suffix}`,
  );
