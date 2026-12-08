/*
 * S2-T10 (fase Red): pruebas del panel de interrogatorio.
 *
 * Interfaz impuesta al futuro `frontend/src/components/InterrogationPanel.tsx`:
 *
 *   export default function InterrogationPanel(props: {
 *     gameId: string;
 *     suspects: Suspect[];   // de `CaseFile.suspects` (src/api.ts), ya cargado
 *   }): JSX.Element
 *
 * Contrato de accesibilidad (en espanol):
 *   - Contenedor: <section aria-label="Interrogatorio"> (role region) con un
 *     <h3>Interrogatorio</h3>.
 *   - Un boton por sospechoso, nombre accesible que contiene el nombre; su
 *     texto visible contiene tambien el rol. El seleccionado lleva
 *     aria-pressed="true", los demas "false". Sin seleccion no se hace
 *     ninguna peticion.
 *   - Historial: <ol aria-label="Conversación con {nombre}"> con un <li> por turno,
 *     en orden de `index`. Cada <li> contiene primero la etiqueta "Tú" y el
 *     mensaje del jugador, despues la etiqueta con el nombre del sospechoso y
 *     su respuesta.
 *   - Estado vacio: "Todavía no has hecho preguntas a este sospechoso."
 *   - <textarea> con label "Tu pregunta", maxLength 500; contador con texto
 *     exacto "{n}/500".
 *   - Boton "Enviar pregunta". Deshabilitado si el texto esta vacio o solo
 *     tiene espacios, durante un envio o con turns_remaining = 0.
 *   - Carga: elemento role="status" con texto /Esperando la respuesta/.
 *   - Restantes: texto "Preguntas restantes: {turns_remaining}".
 *   - Limite (turns_remaining = 0): texto /máximo de 20 preguntas/.
 *   - Error: role="alert" con el mensaje de ApiError (backend o generico S1).
 *
 * Cliente (src/api.ts) usado por el panel: getConversation, sendMessage.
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

import InterrogationPanel from "../src/components/InterrogationPanel";
import {
  GAME_ID,
  GENERIC_ERROR_MESSAGE,
  deferred,
  errorResponse,
  jsonResponse,
} from "./helpers";

const SUSPECTS = [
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
const [LUCIA, MARTIN, IRENE] = SUSPECTS;
const TURN_LIMIT = 20;

interface Turn {
  index: number;
  player_message: string;
  suspect_reply: string;
}

interface Call {
  method: string;
  path: string;
  body: string | null;
}

interface FakeOptions {
  initial?: Record<string, Turn[]>;
  /** Respuesta personalizada para POST; si devuelve undefined se usa la normal. */
  post?: (suspectId: string, message: string) => Response | Promise<Response>;
  get?: (suspectId: string) => Response | Promise<Response> | undefined;
}

function makeTurns(count: number, prefix = "P"): Turn[] {
  return Array.from({ length: count }, (_v, i) => ({
    index: i + 1,
    player_message: `${prefix} pregunta ${i + 1}`,
    suspect_reply: `${prefix} respuesta ${i + 1}`,
  }));
}

function installFake(options: FakeOptions = {}) {
  const store: Record<string, Turn[]> = {};
  for (const s of SUSPECTS) store[s.id] = [...(options.initial?.[s.id] ?? [])];
  const calls: Call[] = [];

  const fetchMock = vi.fn(
    async (input: RequestInfo | URL, init?: RequestInit): Promise<Response> => {
      const raw = typeof input === "string" ? input : (input as URL).toString();
      const path = new URL(raw, "http://localhost").pathname;
      const method = (init?.method ?? "GET").toUpperCase();
      const body = typeof init?.body === "string" ? init.body : null;
      calls.push({ method, path, body });

      const conv = new RegExp(
        `^/api/games/${GAME_ID}/suspects/([^/]+)/conversation$`,
      ).exec(path);
      if (method === "GET" && conv) {
        const custom = options.get?.(conv[1]);
        if (custom !== undefined) return custom;
        const turns = store[conv[1]] ?? [];
        return jsonResponse(200, {
          suspect_id: conv[1],
          turns,
          turn_limit: TURN_LIMIT,
          turns_remaining: TURN_LIMIT - turns.length,
        });
      }
      const msg = new RegExp(
        `^/api/games/${GAME_ID}/suspects/([^/]+)/messages$`,
      ).exec(path);
      if (method === "POST" && msg) {
        const message = (JSON.parse(body ?? "{}") as { message: string }).message;
        if (options.post) return options.post(msg[1], message);
        const turns = store[msg[1]];
        const turn: Turn = {
          index: turns.length + 1,
          player_message: message,
          suspect_reply: `Respuesta a: ${message}`,
        };
        turns.push(turn);
        return jsonResponse(201, {
          ...turn,
          turns_remaining: TURN_LIMIT - turns.length,
        });
      }
      return errorResponse(404, "NOT_FOUND", "Recurso no encontrado.");
    },
  );
  vi.stubGlobal("fetch", fetchMock);
  return { calls, fetchMock, store };
}

const getCalls = (calls: Call[]) => calls.filter((c) => c.method === "GET");
const postCalls = (calls: Call[]) => calls.filter((c) => c.method === "POST");

function suspectButton(name: string): HTMLButtonElement {
  return screen.getByRole("button", { name: new RegExp(name) });
}

async function selectSuspect(name: string) {
  fireEvent.click(suspectButton(name));
  await screen.findByRole("list", { name: `Conversación con ${name}` });
}

function history(name: string): HTMLElement {
  return screen.getByRole("list", { name: `Conversación con ${name}` });
}

function textbox(): HTMLTextAreaElement {
  return screen.getByLabelText("Tu pregunta") as HTMLTextAreaElement;
}

function sendButton(): HTMLButtonElement {
  return screen.getByRole("button", { name: "Enviar pregunta" });
}

function type(value: string) {
  fireEvent.change(textbox(), { target: { value } });
}

function renderPanel() {
  return render(<InterrogationPanel gameId={GAME_ID} suspects={SUSPECTS} />);
}

beforeEach(() => {
  vi.unstubAllGlobals();
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

describe("selector de sospechosos (S2-AC-1, S2-AC-36, S2-R-29)", () => {
  it("test_s2t10_ac36_shows_three_suspects_with_name_and_role", () => {
    installFake();
    renderPanel();
    const region = screen.getByRole("region", { name: "Interrogatorio" });
    expect(
      within(region).getByRole("heading", { level: 3, name: "Interrogatorio" }),
    ).toBeTruthy();
    for (const s of SUSPECTS) {
      const button = suspectButton(s.name);
      expect(button.textContent).toContain(s.name);
      expect(button.textContent).toContain(s.role);
    }
    expect(
      within(region).getAllByRole("button", { name: /Lucía|Martín|Irene/ }),
    ).toHaveLength(3);
  });

  it("test_s2t10_ac1_no_request_before_selecting_a_suspect", () => {
    const { calls } = installFake();
    renderPanel();
    expect(calls).toHaveLength(0);
    for (const s of SUSPECTS) {
      expect(suspectButton(s.name).getAttribute("aria-pressed")).toBe("false");
    }
  });

  it("test_s2t10_ac1_selecting_a_suspect_gets_its_conversation", async () => {
    const { calls } = installFake();
    renderPanel();
    await selectSuspect(MARTIN.name);
    expect(getCalls(calls)).toHaveLength(1);
    expect(getCalls(calls)[0].path).toBe(
      `/api/games/${GAME_ID}/suspects/${MARTIN.id}/conversation`,
    );
    expect(suspectButton(MARTIN.name).getAttribute("aria-pressed")).toBe("true");
    expect(suspectButton(LUCIA.name).getAttribute("aria-pressed")).toBe("false");
  });
});

describe("historial (S2-AC-26, S2-AC-36, S2-R-30)", () => {
  it("test_s2t10_ac36_empty_state_when_zero_turns", async () => {
    installFake();
    renderPanel();
    await selectSuspect(LUCIA.name);
    expect(
      screen.getByText("Todavía no has hecho preguntas a este sospechoso."),
    ).toBeTruthy();
    expect(within(history(LUCIA.name)).queryAllByRole("listitem")).toHaveLength(0);
    expect(screen.getByText("Preguntas restantes: 20")).toBeTruthy();
  });

  it("test_s2t10_ac26_shows_turns_in_order_distinguishing_roles", async () => {
    // El backend los devuelve ya ordenados; el panel respeta `index`.
    installFake({ initial: { [LUCIA.id]: makeTurns(3) } });
    renderPanel();
    await selectSuspect(LUCIA.name);
    const items = within(history(LUCIA.name)).getAllByRole("listitem");
    expect(items).toHaveLength(3);
    items.forEach((item, i) => {
      const text = item.textContent ?? "";
      const player = text.indexOf(`P pregunta ${i + 1}`);
      const reply = text.indexOf(`P respuesta ${i + 1}`);
      expect(player).toBeGreaterThanOrEqual(0);
      expect(reply).toBeGreaterThan(player);
      expect(text).toContain("Tú");
      expect(text).toContain(LUCIA.name);
    });
    expect(screen.queryByText("Todavía no has hecho preguntas a este sospechoso."))
      .toBeNull();
    expect(screen.getByText("Preguntas restantes: 17")).toBeTruthy();
  });

  it("test_s2t10_ac26_orders_by_index_even_if_response_is_unsorted", async () => {
    const turns = makeTurns(3);
    installFake({
      get: (id) =>
        id === LUCIA.id
          ? jsonResponse(200, {
              suspect_id: id,
              turns: [turns[2], turns[0], turns[1]],
              turn_limit: TURN_LIMIT,
              turns_remaining: 17,
            })
          : undefined,
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    const items = within(history(LUCIA.name)).getAllByRole("listitem");
    items.forEach((item, i) => {
      expect(item.textContent).toContain(`P pregunta ${i + 1}`);
    });
  });

  it("test_s2t10_r30_player_and_suspect_text_is_rendered_as_text_not_html", async () => {
    installFake({
      initial: {
        [LUCIA.id]: [
          {
            index: 1,
            player_message: "<b>negrita</b>",
            suspect_reply: "<img src=x onerror=alert(1)>",
          },
        ],
      },
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    const list = history(LUCIA.name);
    expect(list.querySelector("b")).toBeNull();
    expect(list.querySelector("img")).toBeNull();
    expect(list.textContent).toContain("<b>negrita</b>");
  });

  it("test_s2t10_r30_does_not_render_fields_outside_the_dto", async () => {
    installFake({
      get: (id) =>
        id === LUCIA.id
          ? jsonResponse(200, {
              suspect_id: id,
              turns: [
                {
                  index: 1,
                  player_message: "Hola",
                  suspect_reply: "Buenas noches.",
                  solution: "SECRETO-CULPABLE",
                  hidden_context: "CONTEXTO-PRIVADO",
                },
              ],
              turn_limit: TURN_LIMIT,
              turns_remaining: 19,
              whereabouts: "SECRETO-PARADERO",
            })
          : undefined,
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    const html = document.body.innerHTML;
    expect(html).not.toContain("SECRETO-CULPABLE");
    expect(html).not.toContain("CONTEXTO-PRIVADO");
    expect(html).not.toContain("SECRETO-PARADERO");
    expect(html).not.toContain("hidden_context");
  });

  it("test_s2t10_ac36_get_error_shows_backend_message", async () => {
    installFake({
      get: () =>
        errorResponse(
          404,
          "SUSPECT_NOT_FOUND",
          "No se encontró la investigación o el sospechoso.",
        ),
    });
    renderPanel();
    fireEvent.click(suspectButton(LUCIA.name));
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(
      "No se encontró la investigación o el sospechoso.",
    );
  });
});

describe("campo de texto (S2-AC-30, S2-R-23)", () => {
  it("test_s2t10_ac30_textarea_has_maxlength_500_and_counter", async () => {
    installFake();
    renderPanel();
    await selectSuspect(LUCIA.name);
    expect(textbox().maxLength).toBe(500);
    expect(screen.getByText("0/500")).toBeTruthy();
    type("Hola");
    expect(screen.getByText("4/500")).toBeTruthy();
    type("a".repeat(500));
    expect(screen.getByText("500/500")).toBeTruthy();
  });

  it("test_s2t10_ac30_blank_or_whitespace_message_cannot_be_sent", async () => {
    const { calls } = installFake();
    renderPanel();
    await selectSuspect(LUCIA.name);
    expect(sendButton().disabled).toBe(true);
    type("   \n  ");
    expect(sendButton().disabled).toBe(true);
    fireEvent.click(sendButton());
    expect(postCalls(calls)).toHaveLength(0);
    type("¿Dónde estabas?");
    expect(sendButton().disabled).toBe(false);
  });
});

describe("envío (S2-AC-37, S2-R-31)", () => {
  it("test_s2t10_r31_sends_post_with_exact_body_and_appends_turn_on_201", async () => {
    const { calls } = installFake({ initial: { [LUCIA.id]: makeTurns(1) } });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("¿Dónde estabas a las diez?");
    fireEvent.click(sendButton());
    await screen.findByText("Respuesta a: ¿Dónde estabas a las diez?");
    const post = postCalls(calls);
    expect(post).toHaveLength(1);
    expect(post[0].path).toBe(
      `/api/games/${GAME_ID}/suspects/${LUCIA.id}/messages`,
    );
    expect(JSON.parse(post[0].body ?? "null")).toEqual({
      message: "¿Dónde estabas a las diez?",
    });
    const items = within(history(LUCIA.name)).getAllByRole("listitem");
    expect(items).toHaveLength(2);
    expect(items[1].textContent).toContain("¿Dónde estabas a las diez?");
    expect(textbox().value).toBe("");
    expect(screen.getByText("0/500")).toBeTruthy();
    expect(screen.getByText("Preguntas restantes: 18")).toBeTruthy();
    expect(screen.queryByRole("alert")).toBeNull();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("test_s2t10_ac37_shows_loading_and_blocks_double_submit", async () => {
    const gate = deferred<Response>();
    const { calls } = installFake({ post: () => gate.promise });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Primera pregunta");
    fireEvent.click(sendButton());

    const status = await screen.findByRole("status");
    expect(status.textContent).toMatch(/Esperando la respuesta/);
    expect(sendButton().disabled).toBe(true);
    fireEvent.click(sendButton());
    fireEvent.click(sendButton());
    expect(postCalls(calls)).toHaveLength(1);

    gate.resolve(
      jsonResponse(201, {
        index: 1,
        player_message: "Primera pregunta",
        suspect_reply: "Respuesta tardía.",
        turns_remaining: 19,
      }),
    );
    await screen.findByText("Respuesta tardía.");
    expect(screen.queryByRole("status")).toBeNull();
    expect(postCalls(calls)).toHaveLength(1);
  });
});

describe("un solo envío en curso entre sospechosos (S2-AC-37, S2-R-31)", () => {
  it("test_s2t10_review_ac37_pending_send_blocks_sending_to_another_suspect", async () => {
    const gate = deferred<Response>();
    const { calls } = installFake({
      post: (id, message) =>
        id === LUCIA.id
          ? gate.promise
          : jsonResponse(201, {
              index: 1,
              player_message: message,
              suspect_reply: `Respuesta de Martín a: ${message}`,
              turns_remaining: 19,
            }),
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Pregunta lenta a Lucía");
    fireEvent.click(sendButton());
    await screen.findByRole("status");
    expect(postCalls(calls)).toHaveLength(1);

    await selectSuspect(MARTIN.name);
    type("Pregunta a Martín");
    expect(sendButton().disabled).toBe(true);
    fireEvent.click(sendButton());
    fireEvent.click(sendButton());
    expect(postCalls(calls)).toHaveLength(1);
    expect(
      postCalls(calls).some((c) => c.path.includes(MARTIN.id)),
    ).toBe(false);

    gate.resolve(
      jsonResponse(201, {
        index: 1,
        player_message: "Pregunta lenta a Lucía",
        suspect_reply: "Respuesta lenta de Lucía.",
        turns_remaining: 19,
      }),
    );
    await waitFor(() => {
      expect(screen.queryByRole("status")).toBeNull();
    });
    // La respuesta de Lucía no aparece en el historial de Martín.
    expect(history(MARTIN.name).textContent).not.toContain(
      "Respuesta lenta de Lucía.",
    );
    type("Pregunta a Martín");
    expect(sendButton().disabled).toBe(false);
    fireEvent.click(sendButton());
    await screen.findByText("Respuesta de Martín a: Pregunta a Martín");
    const post = postCalls(calls);
    expect(post).toHaveLength(2);
    expect(post[1].path).toBe(
      `/api/games/${GAME_ID}/suspects/${MARTIN.id}/messages`,
    );
  });

  it("test_s2t10_review_ac37_guard_pending_suspect_stays_blocked_on_return", async () => {
    const gate = deferred<Response>();
    const { calls } = installFake({ post: () => gate.promise });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Pregunta lenta");
    fireEvent.click(sendButton());
    await screen.findByRole("status");

    await selectSuspect(MARTIN.name);
    await selectSuspect(LUCIA.name);
    type("Otra");
    expect(sendButton().disabled).toBe(true);
    fireEvent.click(sendButton());
    expect(postCalls(calls)).toHaveLength(1);
    gate.resolve(errorResponse(502, "REPLY_FAILED", "El sospechoso no pudo responder."));
    await screen.findByRole("alert");
  });
});

describe("aviso de interrogatorio en curso (S2-AC-37, S2-R-31)", () => {
  const noticeText = (name: string) =>
    `Hay un interrogatorio en curso con ${name}. ` +
    "Espera su respuesta para enviar otra pregunta.";

  function notice(name: string): HTMLElement | undefined {
    const region = screen.getByRole("region", { name: "Interrogatorio" });
    return within(region)
      .queryAllByRole("status")
      .find((el) => el.textContent === noticeText(name));
  }

  it("test_s2t10_review_ac37_notice_explains_the_blocked_send_for_another_suspect", async () => {
    const gate = deferred<Response>();
    installFake({ post: () => gate.promise });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Pregunta lenta a Lucía");
    fireEvent.click(sendButton());
    await screen.findByRole("status");
    expect(notice(LUCIA.name)).toBeUndefined();

    await selectSuspect(MARTIN.name);
    expect(notice(LUCIA.name)).toBeDefined();
    type("Pregunta a Martín");
    expect(sendButton().disabled).toBe(true);
    expect(within(history(MARTIN.name)).queryAllByRole("listitem")).toHaveLength(0);

    await selectSuspect(LUCIA.name);
    expect(notice(LUCIA.name)).toBeUndefined();
    expect(screen.queryByText(/Hay un interrogatorio en curso/)).toBeNull();
    expect(screen.getByRole("status").textContent).toMatch(/Esperando la respuesta/);

    await selectSuspect(MARTIN.name);
    expect(notice(LUCIA.name)).toBeDefined();
    gate.resolve(
      jsonResponse(201, {
        index: 1,
        player_message: "Pregunta lenta a Lucía",
        suspect_reply: "Respuesta lenta de Lucía.",
        turns_remaining: 19,
      }),
    );
    await waitFor(() => {
      expect(notice(LUCIA.name)).toBeUndefined();
    });
    expect(screen.queryByText(/Hay un interrogatorio en curso/)).toBeNull();
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("test_s2t10_review_ac37_notice_names_the_suspect_with_the_pending_send", async () => {
    const gate = deferred<Response>();
    installFake({ post: () => gate.promise });
    renderPanel();
    await selectSuspect(MARTIN.name);
    type("Pregunta lenta a Martín");
    fireEvent.click(sendButton());
    await screen.findByRole("status");

    await selectSuspect(IRENE.name);
    expect(notice(MARTIN.name)).toBeDefined();
    expect(notice(LUCIA.name)).toBeUndefined();
    gate.resolve(errorResponse(502, "REPLY_FAILED", "El sospechoso no pudo responder."));
    await waitFor(() => {
      expect(notice(MARTIN.name)).toBeUndefined();
    });
  });

  it("test_s2t10_review_ac37_guard_no_notice_without_a_pending_send", async () => {
    installFake();
    renderPanel();
    await selectSuspect(LUCIA.name);
    await selectSuspect(MARTIN.name);
    expect(screen.queryByText(/Hay un interrogatorio en curso/)).toBeNull();
    expect(screen.queryByRole("status")).toBeNull();
  });
});

describe("errores (S2-AC-32, S2-AC-38, S2-R-33)", () => {
  it("test_s2t10_ac38_error_shows_backend_message_and_keeps_text", async () => {
    installFake({
      post: () =>
        errorResponse(
          503,
          "SUSPECT_UNAVAILABLE",
          "El sospechoso no está disponible ahora. Inténtalo de nuevo.",
        ),
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Sigo preguntando");
    fireEvent.click(sendButton());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(
      "El sospechoso no está disponible ahora. Inténtalo de nuevo.",
    );
    expect(textbox().value).toBe("Sigo preguntando");
    expect(within(history(LUCIA.name)).queryAllByRole("listitem")).toHaveLength(0);
    expect(screen.queryByRole("status")).toBeNull();
  });

  it("test_s2t10_ac32_error_without_backend_message_shows_generic_s1_message", async () => {
    installFake({
      post: () => new Response("<html>boom</html>", { status: 500 }),
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Texto a conservar");
    fireEvent.click(sendButton());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(GENERIC_ERROR_MESSAGE);
    expect(textbox().value).toBe("Texto a conservar");
  });

  it("test_s2t10_ac38_retry_after_error_succeeds_and_clears_error", async () => {
    let attempts = 0;
    const { calls, store } = installFake({
      post: (id, message) => {
        attempts += 1;
        if (attempts === 1) {
          return errorResponse(
            502,
            "REPLY_FAILED",
            "El sospechoso no pudo responder. Inténtalo de nuevo.",
          );
        }
        const turn = { index: 1, player_message: message, suspect_reply: "Ahora sí." };
        store[id].push(turn);
        return jsonResponse(201, { ...turn, turns_remaining: 19 });
      },
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Reintento");
    fireEvent.click(sendButton());
    await screen.findByRole("alert");
    expect(sendButton().disabled).toBe(false);
    fireEvent.click(sendButton());
    await screen.findByText("Ahora sí.");
    expect(postCalls(calls)).toHaveLength(2);
    expect(JSON.parse(postCalls(calls)[1].body ?? "null")).toEqual({
      message: "Reintento",
    });
    expect(screen.queryByRole("alert")).toBeNull();
    expect(textbox().value).toBe("");
  });

  it("test_s2t10_ac38_network_failure_shows_generic_message_and_keeps_text", async () => {
    installFake();
    const failing = vi.fn(async (input: RequestInfo | URL, init?: RequestInit) => {
      const method = (init?.method ?? "GET").toUpperCase();
      const raw = typeof input === "string" ? input : (input as URL).toString();
      if (method === "POST") throw new TypeError("network down");
      return jsonResponse(200, {
        suspect_id: raw.split("/")[5],
        turns: [],
        turn_limit: TURN_LIMIT,
        turns_remaining: TURN_LIMIT,
      });
    });
    vi.stubGlobal("fetch", failing);
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Sin red");
    fireEvent.click(sendButton());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toBe(GENERIC_ERROR_MESSAGE);
    expect(textbox().value).toBe("Sin red");
  });
});

describe("alternar entre sospechosos (S2-AC-39, S2-R-32)", () => {
  it("test_s2t10_ac39_switching_keeps_each_history_separate", async () => {
    installFake({
      initial: {
        [LUCIA.id]: makeTurns(2, "LUCIA"),
        [MARTIN.id]: makeTurns(1, "MARTIN"),
      },
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    expect(history(LUCIA.name).textContent).toContain("LUCIA pregunta 2");

    await selectSuspect(MARTIN.name);
    expect(history(MARTIN.name).textContent).toContain("MARTIN pregunta 1");
    expect(document.body.textContent).not.toContain("LUCIA pregunta");
    expect(screen.queryByRole("list", { name: `Conversación con ${LUCIA.name}` }))
      .toBeNull();

    await selectSuspect(LUCIA.name);
    expect(
      within(history(LUCIA.name)).getAllByRole("listitem"),
    ).toHaveLength(2);
    expect(document.body.textContent).not.toContain("MARTIN pregunta");
  });

  it("test_s2t10_ac39_new_turn_in_one_suspect_leaves_the_others_intact", async () => {
    installFake({ initial: { [MARTIN.id]: makeTurns(1, "MARTIN") } });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Pregunta a Lucía");
    fireEvent.click(sendButton());
    await screen.findByText("Respuesta a: Pregunta a Lucía");

    await selectSuspect(MARTIN.name);
    expect(within(history(MARTIN.name)).getAllByRole("listitem")).toHaveLength(1);
    expect(document.body.textContent).not.toContain("Pregunta a Lucía");
    expect(screen.getByText("Preguntas restantes: 19")).toBeTruthy();

    await selectSuspect(LUCIA.name);
    expect(within(history(LUCIA.name)).getAllByRole("listitem")).toHaveLength(1);
    expect(screen.getByText("Preguntas restantes: 19")).toBeTruthy();
  });

  it("test_s2t10_ac39_third_suspect_starts_empty_after_others_have_turns", async () => {
    installFake({
      initial: { [LUCIA.id]: makeTurns(2, "LUCIA"), [MARTIN.id]: makeTurns(2, "MARTIN") },
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    await selectSuspect(MARTIN.name);
    await selectSuspect(IRENE.name);
    expect(
      screen.getByText("Todavía no has hecho preguntas a este sospechoso."),
    ).toBeTruthy();
    expect(document.body.textContent).not.toMatch(/LUCIA|MARTIN/);
  });

  it("test_s2t10_ac39_error_of_one_suspect_is_not_shown_for_another", async () => {
    installFake({
      post: () =>
        errorResponse(502, "REPLY_FAILED", "El sospechoso no pudo responder. Inténtalo de nuevo."),
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Pregunta");
    fireEvent.click(sendButton());
    await screen.findByRole("alert");
    await selectSuspect(MARTIN.name);
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("límite de turnos (S2-AC-29, S2-R-22)", () => {
  it("test_s2t10_ac29_zero_remaining_shows_notice_blocks_send_keeps_history", async () => {
    const { calls } = installFake({ initial: { [LUCIA.id]: makeTurns(20) } });
    renderPanel();
    await selectSuspect(LUCIA.name);
    expect(screen.getByText(/máximo de 20 preguntas/)).toBeTruthy();
    expect(screen.getByText("Preguntas restantes: 0")).toBeTruthy();
    expect(within(history(LUCIA.name)).getAllByRole("listitem")).toHaveLength(20);
    type("¿Una más?");
    expect(sendButton().disabled).toBe(true);
    fireEvent.click(sendButton());
    expect(postCalls(calls)).toHaveLength(0);
  });

  it("test_s2t10_ac29_notice_appears_after_the_twentieth_turn_is_sent", async () => {
    installFake({ initial: { [LUCIA.id]: makeTurns(19) } });
    renderPanel();
    await selectSuspect(LUCIA.name);
    expect(screen.queryByText(/máximo de 20 preguntas/)).toBeNull();
    type("La última");
    fireEvent.click(sendButton());
    await screen.findByText("Respuesta a: La última");
    await waitFor(() => {
      expect(screen.getByText(/máximo de 20 preguntas/)).toBeTruthy();
    });
    type("Otra más");
    expect(sendButton().disabled).toBe(true);
    expect(within(history(LUCIA.name)).getAllByRole("listitem")).toHaveLength(20);
  });

  it("test_s2t10_ac29_limit_of_one_suspect_does_not_block_another", async () => {
    installFake({ initial: { [LUCIA.id]: makeTurns(20) } });
    renderPanel();
    await selectSuspect(LUCIA.name);
    await selectSuspect(MARTIN.name);
    expect(screen.queryByText(/máximo de 20 preguntas/)).toBeNull();
    type("Hola");
    expect(sendButton().disabled).toBe(false);
  });

  it("test_s2t10_ac29_turn_limit_reached_error_from_backend_is_shown", async () => {
    installFake({
      post: () =>
        errorResponse(
          409,
          "TURN_LIMIT_REACHED",
          "Has alcanzado el máximo de 20 preguntas a este sospechoso. Su conversación sigue disponible.",
        ),
    });
    renderPanel();
    await selectSuspect(LUCIA.name);
    type("Hola");
    fireEvent.click(sendButton());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("máximo de 20 preguntas");
    expect(textbox().value).toBe("Hola");
  });
});
