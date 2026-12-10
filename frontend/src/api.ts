export const REQUEST_TIMEOUT_MS = 320_000;
export const TURN_TIMEOUT_MS = 75_000;
export const ACCUSATION_TIMEOUT_MS = 75_000;

export const GENERIC_ERROR_MESSAGE =
  "No se pudo completar la operación. Inténtalo de nuevo.";

const TIMEOUT_MESSAGE = "La solicitud tardó demasiado. Inténtalo de nuevo.";

export interface Level {
  id: string;
  label: string;
  available: boolean;
}

export interface Victim {
  name: string;
  relation: string;
  description: string;
}

export interface StolenItem {
  name: string;
  description: string;
}

export interface Suspect {
  id: string;
  name: string;
  role: string;
  description: string;
}

export interface CaseLocation {
  id: string;
  name: string;
  description: string;
  inspected: boolean;
}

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

export interface Note {
  id: string;
  text: string;
  created_at: string;
  updated_at: string;
}

export interface Hint {
  index: number;
  text: string;
}

export interface HintsState {
  hints: Hint[];
  limit: number;
  remaining: number;
}

export interface CaseFile {
  game_id: string;
  title: string;
  level?: string;
  discovery_time: string;
  origin: "llm" | "template";
  victim: Victim;
  stolen_item: StolenItem;
  suspects: Suspect[];
  locations: CaseLocation[];
  closed: boolean;
}

export interface Evidence {
  id: string;
  location_id: string;
  description: string;
}

export interface Motive {
  id: string;
  label: string;
}

export interface AccusationInput {
  suspect_id: string;
  motive_id: string;
  evidence_ids: string[];
  reasoning: string;
}

export interface AccusationResult {
  verdict: string;
  score: number;
  culprit: { correct: boolean; points: number };
  motive: { correct: boolean; points: number };
  evidence: {
    points: number;
    pertinent: Evidence[];
    not_pertinent: Evidence[];
  };
  accusation: {
    suspect_id: string;
    suspect_name: string;
    motive_label: string;
    reasoning: string;
  };
  feedback: {
    source: "llm" | "fallback";
    text: string;
    notice: string | null;
  };
  solution: {
    culprit_name: string;
    method: string;
    motive: string;
    theft_time: string;
    timeline: string[];
  };
}

export interface Inspection {
  location_id: string;
  evidence: Evidence[];
}

export interface ConversationTurn {
  index: number;
  player_message: string;
  suspect_reply: string;
}

export interface Conversation {
  suspect_id: string;
  turns: ConversationTurn[];
  turn_limit: number;
  turns_remaining: number;
}

export interface SentTurn extends ConversationTurn {
  turns_remaining: number;
}

export class ApiError extends Error {
  readonly code: string;
  readonly status: number;

  constructor(code: string, message: string, status: number) {
    super(message);
    this.name = "ApiError";
    this.code = code;
    this.status = status;
  }
}

/** A 404 on an optional panel: the panel stays hidden instead of alerting. */
export function isNotFound(error: unknown): boolean {
  return error instanceof ApiError && error.status === 404;
}

function isRecord(value: unknown): value is Record<string, unknown> {
  return typeof value === "object" && value !== null;
}

async function toApiError(response: Response): Promise<ApiError> {
  try {
    const body: unknown = await response.json();
    if (isRecord(body) && isRecord(body.error)) {
      const { code, message } = body.error;
      if (typeof code === "string" && typeof message === "string") {
        return new ApiError(code, message, response.status);
      }
    }
  } catch {
    // Body is not JSON: fall through to the generic error.
  }
  return new ApiError("UNKNOWN_ERROR", GENERIC_ERROR_MESSAGE, response.status);
}

async function request<T>(
  path: string,
  init?: RequestInit,
  timeoutMs: number = REQUEST_TIMEOUT_MS,
): Promise<T> {
  const controller = new AbortController();
  const timer = setTimeout(() => {
    controller.abort();
  }, timeoutMs);
  try {
    let response: Response;
    try {
      response = await fetch(path, { ...init, signal: controller.signal });
    } catch {
      if (controller.signal.aborted) {
        throw new ApiError("CLIENT_TIMEOUT", TIMEOUT_MESSAGE, 0);
      }
      throw new ApiError("NETWORK_ERROR", GENERIC_ERROR_MESSAGE, 0);
    }
    if (!response.ok) {
      throw await toApiError(response);
    }
    if (response.status === 204) {
      return undefined as T;
    }
    try {
      return (await response.json()) as T;
    } catch {
      throw new ApiError("UNKNOWN_ERROR", GENERIC_ERROR_MESSAGE, response.status);
    }
  } finally {
    clearTimeout(timer);
  }
}

export function fetchLevels(): Promise<Level[]> {
  return request<Level[]>("/api/levels");
}

export function createGame(level: string): Promise<{ game_id: string }> {
  return request<{ game_id: string }>("/api/games", {
    method: "POST",
    headers: { "Content-Type": "application/json" },
    body: JSON.stringify({ level }),
  });
}

export function getGame(gameId: string): Promise<CaseFile> {
  return request<CaseFile>(`/api/games/${encodeURIComponent(gameId)}`);
}

export function inspectLocation(
  gameId: string,
  locationId: string,
): Promise<Inspection> {
  return request<Inspection>(
    `/api/games/${encodeURIComponent(gameId)}/locations/${encodeURIComponent(locationId)}/inspection`,
    { method: "POST" },
  );
}

function suspectPath(gameId: string, suspectId: string): string {
  return `/api/games/${encodeURIComponent(gameId)}/suspects/${encodeURIComponent(suspectId)}`;
}

export function getConversation(
  gameId: string,
  suspectId: string,
): Promise<Conversation> {
  return request<Conversation>(`${suspectPath(gameId, suspectId)}/conversation`);
}

export function sendMessage(
  gameId: string,
  suspectId: string,
  message: string,
): Promise<SentTurn> {
  return request<SentTurn>(
    `${suspectPath(gameId, suspectId)}/messages`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ message }),
    },
    TURN_TIMEOUT_MS,
  );
}

export function fetchMotives(): Promise<Motive[]> {
  return request<Motive[]>("/api/motives");
}

export function submitAccusation(
  gameId: string,
  input: AccusationInput,
): Promise<AccusationResult> {
  return request<AccusationResult>(
    `/api/games/${encodeURIComponent(gameId)}/accusation`,
    {
      method: "POST",
      headers: { "Content-Type": "application/json" },
      body: JSON.stringify(input),
    },
    ACCUSATION_TIMEOUT_MS,
  );
}

export function getAccusation(gameId: string): Promise<AccusationResult> {
  return request<AccusationResult>(
    `/api/games/${encodeURIComponent(gameId)}/accusation`,
  );
}

export function listGames(): Promise<GameSummary[]> {
  return request<GameSummary[]>("/api/games");
}

function notesPath(gameId: string): string {
  return `/api/games/${encodeURIComponent(gameId)}/notes`;
}

const JSON_HEADERS = { "Content-Type": "application/json" };

export function listNotes(
  gameId: string,
): Promise<{ notes: Note[]; limit: number }> {
  return request<{ notes: Note[]; limit: number }>(notesPath(gameId));
}

export function createNote(gameId: string, text: string): Promise<Note> {
  return request<Note>(notesPath(gameId), {
    method: "POST",
    headers: JSON_HEADERS,
    body: JSON.stringify({ text }),
  });
}

export function updateNote(
  gameId: string,
  noteId: string,
  text: string,
): Promise<Note> {
  return request<Note>(`${notesPath(gameId)}/${encodeURIComponent(noteId)}`, {
    method: "PUT",
    headers: JSON_HEADERS,
    body: JSON.stringify({ text }),
  });
}

export function deleteNote(gameId: string, noteId: string): Promise<void> {
  return request<void>(`${notesPath(gameId)}/${encodeURIComponent(noteId)}`, {
    method: "DELETE",
  });
}

export function listHints(gameId: string): Promise<HintsState> {
  return request<HintsState>(
    `/api/games/${encodeURIComponent(gameId)}/hints`,
  );
}

export function requestHint(
  gameId: string,
): Promise<Hint & { remaining: number }> {
  return request<Hint & { remaining: number }>(
    `/api/games/${encodeURIComponent(gameId)}/hints`,
    { method: "POST" },
  );
}

export function listEvidence(gameId: string): Promise<{ evidence: Evidence[] }> {
  return request<{ evidence: Evidence[] }>(
    `/api/games/${encodeURIComponent(gameId)}/evidence`,
  );
}
