/*
 * S3-T13 (fase Red): fake de la API publica para las pruebas de acusacion.
 *
 * Fuente unica de datos de las pruebas de AccusationForm, ResultView, partida
 * cerrada y proteccion de la solucion. Los datos de la solucion (`SOLUTION`)
 * viven SOLO aqui y en el cuerpo de los resultados: las pruebas de proteccion
 * comprueban que no aparecen en el DOM ni en la red antes del cierre.
 *
 * Rutas simuladas (contrato de backend/app/api/routes.py, bloque A):
 *   GET  /api/games/{id}                  -> CaseFile + `closed`
 *   GET  /api/games/{id}/evidence         -> evidencias descubiertas
 *   POST /api/games/{id}/locations/{l}/inspection
 *   GET  /api/games/{id}/suspects/{s}/conversation
 *   POST /api/games/{id}/suspects/{s}/messages
 *   GET  /api/motives                     -> [{id, label}] (7)
 *   POST /api/games/{id}/accusation       -> 201 AccusationResultDto | error
 *   GET  /api/games/{id}/accusation       -> 200 AccusationResultDto | 409 GAME_NOT_CLOSED
 */
import { vi } from "vitest";

import {
  DISCOVERY_TIME,
  GAME_ID,
  LOCATIONS,
  TITLE,
  errorResponse,
  jsonResponse,
} from "./helpers";
import type { RecordedCall } from "./helpers";

export const SUSPECTS = [
  {
    id: "cccccccc-0000-4000-8000-000000000001",
    name: "Lucía Ferrer",
    role: "conservadora",
    description: "Cuida la colección desde hace una década.",
  },
  {
    id: "cccccccc-0000-4000-8000-000000000002",
    name: "Martín Ibarra",
    role: "vigilante",
    description: "Hace la ronda nocturna de la galería.",
  },
  {
    id: "cccccccc-0000-4000-8000-000000000003",
    name: "Irene Salas",
    role: "restauradora",
    description: "Trabaja en el taller del sótano.",
  },
];
export const [LUCIA, MARTIN, IRENE] = SUSPECTS;

export const MOTIVES = [
  { id: "motive_debt", label: "Una deuda económica urgente" },
  { id: "motive_revenge", label: "Una venganza personal" },
  { id: "motive_jealousy", label: "Celos profesionales" },
  { id: "motive_greed", label: "Codicia por el valor de la pieza" },
  { id: "motive_blackmail", label: "Chantaje de un tercero" },
  { id: "motive_cover_up", label: "Ocultar un fraude anterior" },
  { id: "motive_sentimental", label: "Valor sentimental de la joya" },
];

/** Evidencias de la partida (7): permiten probar el maximo de 5. */
export const EVIDENCE_BY_LOCATION = {
  [LOCATIONS[0].id]: [
    {
      id: "bbbbbbbb-0000-4000-8000-000000000001",
      location_id: LOCATIONS[0].id,
      description: "Una vitrina con el cierre forzado limpiamente.",
    },
    {
      id: "bbbbbbbb-0000-4000-8000-000000000002",
      location_id: LOCATIONS[0].id,
      description: "Un pañuelo de seda olvidado junto al expositor.",
    },
  ],
  [LOCATIONS[1].id]: [
    {
      id: "bbbbbbbb-0000-4000-8000-000000000003",
      location_id: LOCATIONS[1].id,
      description: "Una nota con una dirección tachada.",
    },
  ],
  [LOCATIONS[2].id]: [
    {
      id: "bbbbbbbb-0000-4000-8000-000000000004",
      location_id: LOCATIONS[2].id,
      description: "Huellas de barro que van hacia la verja.",
    },
    {
      id: "bbbbbbbb-0000-4000-8000-000000000005",
      location_id: LOCATIONS[2].id,
      description: "Una colilla apagada contra el muro.",
    },
  ],
  [LOCATIONS[3].id]: [
    {
      id: "bbbbbbbb-0000-4000-8000-000000000006",
      location_id: LOCATIONS[3].id,
      description: "Una caja de archivo abierta y vacía.",
    },
    {
      id: "bbbbbbbb-0000-4000-8000-000000000007",
      location_id: LOCATIONS[3].id,
      description: "Un recibo arrugado de una casa de empeños.",
    },
  ],
};
export const ALL_EVIDENCE = Object.values(EVIDENCE_BY_LOCATION).flat();
export const ALL_LOCATION_IDS = LOCATIONS.map((l) => l.id);

/** Datos privados: nunca deben verse antes del cierre. */
export const SOLUTION = {
  culprit_name: "Martín Ibarra",
  method: "Forzó la vitrina con una palanca mientras la alarma estaba apagada.",
  motive: "Necesitaba dinero para saldar una deuda con un prestamista.",
  theft_time: "22:05",
  timeline: [
    "21:40 — Martín Ibarra llega a Sala de joyería.",
    "22:05 — Martín Ibarra roba broche de esmeraldas en Sala de joyería.",
    "22:20 — Martín Ibarra sale de Sala de joyería.",
  ],
};

export const NOTICE =
  "No se pudo obtener la retroalimentación de la IA. Se muestra un resumen automático de tu resultado.";

export interface ResultOverrides {
  verdict?: string;
  score?: number;
  feedbackSource?: "llm" | "fallback";
  feedbackText?: string;
}

/** AccusationResultDto de plan.md §6. */
export function makeResult(overrides: ResultOverrides = {}) {
  const source = overrides.feedbackSource ?? "llm";
  return {
    verdict: overrides.verdict ?? "Caso resuelto",
    score: overrides.score ?? 80,
    culprit: { correct: true, points: 40 },
    motive: { correct: false, points: 0 },
    evidence: {
      points: 20,
      pertinent: [ALL_EVIDENCE[0], ALL_EVIDENCE[2]],
      not_pertinent: [ALL_EVIDENCE[4]],
    },
    accusation: {
      suspect_id: MARTIN.id,
      suspect_name: MARTIN.name,
      motive_label: MOTIVES[0].label,
      reasoning: "La vitrina fue forzada por alguien con acceso nocturno.",
    },
    feedback: {
      source,
      text:
        overrides.feedbackText ??
        (source === "llm"
          ? "Identificaste bien al culpable; revisa el motivo con más cuidado."
          : "Resumen automático: acertaste al culpable y fallaste el motivo."),
      notice: source === "fallback" ? NOTICE : null,
    },
    solution: SOLUTION,
  };
}

export interface AccusationApiOptions {
  /** Partida ya cerrada al cargar (closed = true y GET accusation = 200). */
  closed?: boolean;
  /** Ubicaciones ya inspeccionadas (sus evidencias estan descubiertas). */
  inspected?: string[];
  /** Resultado que devuelven POST y GET cuando se acusa. */
  result?: ReturnType<typeof makeResult>;
  /** Sustituye la respuesta del POST de acusacion. */
  postAccusation?: (body: string | null) => Response | Promise<Response>;
  /** Turnos previos por sospechoso (conversaciones anteriores). */
  turns?: Record<
    string,
    { index: number; player_message: string; suspect_reply: string }[]
  >;
  /** Respuesta de GET /api/motives. */
  motivesResponse?: () => Response | Promise<Response>;
}

/**
 * Instala un fake con estado como `fetch` global. Cuando el POST de
 * acusacion devuelve 201 la partida pasa a cerrada y el GET responde 200.
 */
export function installAccusationApi(options: AccusationApiOptions = {}) {
  const calls: RecordedCall[] = [];
  const inspected = new Set<string>(options.inspected ?? []);
  let closed = options.closed ?? false;
  const result = options.result ?? makeResult();

  const discovered = () =>
    [...inspected].flatMap((id) => EVIDENCE_BY_LOCATION[id] ?? []);

  const caseFile = () => ({
    game_id: GAME_ID,
    title: TITLE,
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
    locations: LOCATIONS.map((l) => ({ ...l, inspected: inspected.has(l.id) })),
    closed,
  });

  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const raw =
        typeof input === "string"
          ? input
          : input instanceof URL
            ? input.href
            : input.url;
      const path = new URL(raw, "http://localhost").pathname;
      const method = (init?.method ?? "GET").toUpperCase();
      const body = typeof init?.body === "string" ? init.body : null;
      calls.push({ method, path, body });

      if (method === "GET" && path === "/api/motives") {
        return options.motivesResponse
          ? options.motivesResponse()
          : jsonResponse(200, MOTIVES);
      }
      if (method === "GET" && path === `/api/games/${GAME_ID}`) {
        return jsonResponse(200, caseFile());
      }
      if (method === "GET" && path === `/api/games/${GAME_ID}/evidence`) {
        return jsonResponse(200, { evidence: discovered() });
      }
      if (path === `/api/games/${GAME_ID}/accusation`) {
        if (method === "GET") {
          return closed
            ? jsonResponse(200, result)
            : errorResponse(
                409,
                "GAME_NOT_CLOSED",
                "Todavía no has presentado tu acusación.",
              );
        }
        if (method === "POST") {
          if (options.postAccusation) {
            const response = await options.postAccusation(body);
            if (response.status === 201 || response.status === 409) closed = true;
            return response;
          }
          if (closed) {
            return errorResponse(
              409,
              "GAME_CLOSED",
              "La investigación está cerrada: ya presentaste tu acusación. Consulta el resultado.",
            );
          }
          closed = true;
          return jsonResponse(201, result);
        }
      }
      const inspection = new RegExp(
        `^/api/games/${GAME_ID}/locations/([^/]+)/inspection$`,
      ).exec(path);
      if (method === "POST" && inspection) {
        if (closed) {
          return errorResponse(409, "GAME_CLOSED", "La investigación está cerrada.");
        }
        inspected.add(inspection[1]);
        return jsonResponse(200, {
          location_id: inspection[1],
          evidence: EVIDENCE_BY_LOCATION[inspection[1]] ?? [],
        });
      }
      const conversation = new RegExp(
        `^/api/games/${GAME_ID}/suspects/([^/]+)/conversation$`,
      ).exec(path);
      if (method === "GET" && conversation) {
        const turns = options.turns?.[conversation[1]] ?? [];
        return jsonResponse(200, {
          suspect_id: conversation[1],
          turns,
          turn_limit: 20,
          turns_remaining: 20 - turns.length,
        });
      }
      const message = new RegExp(
        `^/api/games/${GAME_ID}/suspects/([^/]+)/messages$`,
      ).exec(path);
      if (method === "POST" && message) {
        return errorResponse(409, "GAME_CLOSED", "La investigación está cerrada.");
      }
      return errorResponse(404, "NOT_FOUND", "Recurso no encontrado.");
    },
  );

  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock, result };
}

export const accusationPosts = (calls: RecordedCall[]) =>
  calls.filter(
    (c) => c.method === "POST" && c.path === `/api/games/${GAME_ID}/accusation`,
  );

export const accusationGets = (calls: RecordedCall[]) =>
  calls.filter(
    (c) => c.method === "GET" && c.path === `/api/games/${GAME_ID}/accusation`,
  );
