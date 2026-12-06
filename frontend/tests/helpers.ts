import { vi } from "vitest";

export const GAME_ID = "123e4567-e89b-42d3-a456-426614174000";

export const GENERIC_ERROR_MESSAGE =
  "No se pudo completar la operación. Inténtalo de nuevo.";

export interface PublicEvidence {
  id: string;
  location_id: string;
  description: string;
}

export interface PublicLocation {
  id: string;
  name: string;
  description: string;
}

export const LEVELS = [
  { id: "easy", label: "Fácil", available: true },
  { id: "medium", label: "Medio", available: false },
  { id: "hard", label: "Difícil", available: false },
];

export const LOCATIONS: PublicLocation[] = [
  {
    id: "aaaaaaaa-0000-4000-8000-000000000001",
    name: "Sala de joyería",
    description: "Vitrinas de cristal bajo una luz cálida y tenue.",
  },
  {
    id: "aaaaaaaa-0000-4000-8000-000000000002",
    name: "Despacho privado",
    description: "Un escritorio de roble cubierto de papeles ordenados.",
  },
  {
    id: "aaaaaaaa-0000-4000-8000-000000000003",
    name: "Jardín trasero",
    description: "Un sendero de grava que rodea los setos recortados.",
  },
  {
    id: "aaaaaaaa-0000-4000-8000-000000000004",
    name: "Sótano de archivos",
    description: "Estanterías metálicas llenas de cajas etiquetadas.",
  },
];

export const EVIDENCE_BY_LOCATION: Record<string, PublicEvidence[]> = {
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
  [LOCATIONS[2].id]: [],
  [LOCATIONS[3].id]: [],
};

export const TITLE = "Robo en la galería Aurora";
export const DISCOVERY_TIME = "22:35";

export function jsonResponse(status: number, body: unknown): Response {
  return new Response(JSON.stringify(body), {
    status,
    headers: { "Content-Type": "application/json" },
  });
}

export function errorResponse(
  status: number,
  code: string,
  message: string,
): Response {
  return jsonResponse(status, { error: { code, message } });
}

export interface Deferred<T> {
  promise: Promise<T>;
  resolve: (value: T) => void;
}

export function deferred<T>(): Deferred<T> {
  let resolve!: (value: T) => void;
  const promise = new Promise<T>((r) => {
    resolve = r;
  });
  return { promise, resolve };
}

export interface RecordedCall {
  method: string;
  path: string;
  body: string | null;
}

export interface FakeApiOptions {
  origin?: "llm" | "template";
  createResponse?: () => Response | Promise<Response>;
  gameResponse?: () => Response;
  initiallyInspected?: string[];
}

function toPath(input: RequestInfo | URL): string {
  const raw =
    typeof input === "string"
      ? input
      : input instanceof URL
        ? input.href
        : input.url;
  return new URL(raw, "http://localhost").pathname;
}

function toMethod(input: RequestInfo | URL, init?: RequestInit): string {
  if (init?.method) return init.method.toUpperCase();
  if (typeof input !== "string" && !(input instanceof URL)) {
    return input.method.toUpperCase();
  }
  return "GET";
}

/** Installs a stateful fake of the public API as the global fetch. */
export function installFakeApi(options: FakeApiOptions = {}): {
  calls: RecordedCall[];
  fetchMock: ReturnType<typeof vi.fn>;
} {
  const calls: RecordedCall[] = [];
  const inspected = new Set<string>(options.initiallyInspected ?? []);

  // Discovery order: a Set iterates in insertion order and re-adding a member
  // does not move it, mirroring the backend (reinspection inserts nothing).
  const discovered = (): PublicEvidence[] =>
    [...inspected].flatMap((id) => EVIDENCE_BY_LOCATION[id] ?? []);

  const caseFile = () => ({
    game_id: GAME_ID,
    title: TITLE,
    discovery_time: DISCOVERY_TIME,
    origin: options.origin ?? "llm",
    victim: {
      name: "Elena Robles",
      relation: "coleccionista",
      description: "Una mecenas que abrió su colección al público.",
    },
    stolen_item: {
      name: "broche de esmeraldas",
      description: "Una joya antigua engarzada en plata vieja.",
    },
    suspects: [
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
    ],
    locations: LOCATIONS.map((l) => ({
      ...l,
      inspected: inspected.has(l.id),
    })),
  });

  const fetchMock = vi.fn(
    async (
      input: RequestInfo | URL,
      init?: RequestInit,
    ): Promise<Response> => {
      const method = toMethod(input, init);
      const path = toPath(input);
      const body = typeof init?.body === "string" ? init.body : null;
      calls.push({ method, path, body });

      if (method === "GET" && path === "/api/levels") {
        return jsonResponse(200, LEVELS);
      }
      if (method === "POST" && path === "/api/games") {
        return options.createResponse
          ? options.createResponse()
          : jsonResponse(201, { game_id: GAME_ID });
      }
      if (method === "GET" && path === `/api/games/${GAME_ID}`) {
        return options.gameResponse
          ? options.gameResponse()
          : jsonResponse(200, caseFile());
      }
      const inspection = new RegExp(
        `^/api/games/${GAME_ID}/locations/([^/]+)/inspection$`,
      ).exec(path);
      if (method === "POST" && inspection) {
        const locationId = inspection[1];
        inspected.add(locationId);
        return jsonResponse(200, {
          location_id: locationId,
          evidence: EVIDENCE_BY_LOCATION[locationId] ?? [],
        });
      }
      if (method === "GET" && path === `/api/games/${GAME_ID}/evidence`) {
        return jsonResponse(200, { evidence: discovered() });
      }
      return errorResponse(404, "NOT_FOUND", "Recurso no encontrado.");
    },
  );

  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock };
}
