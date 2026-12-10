/*
 * S4-T7 (fase Red): panel de notas del jugador.
 *
 * Interfaz impuesta al futuro `frontend/src/components/NotesPanel.tsx`:
 *
 *   export default function NotesPanel(props: {
 *     gameId: string;
 *     closed?: boolean;        // por defecto false
 *   }): JSX.Element
 *
 * Carga por si mismo con GET /api/games/{id}/notes (como InterrogationPanel) y
 * usa POST / PUT / DELETE .../notes[/{note_id}] con cuerpo {"text": ...}.
 * src/api.ts gana listNotes, createNote, updateNote y deleteNote, y el tipo Note.
 *
 * Contrato visible (espanol):
 *   - <section aria-label="Notas"> con <h3>Notas</h3>.
 *   - Mientras carga: el texto "Cargando notas…"; luego desaparece.
 *   - Sin notas: "Todavía no has escrito notas."
 *   - <ul aria-label="Notas guardadas">; un <li> por nota, en orden de creacion,
 *     con su texto y, si no esta cerrada, los botones "Editar" y "Borrar".
 *   - Abierta: <textarea aria-label="Nueva nota" maxLength=500>, contador "N/500"
 *     y boton "Añadir nota". Tras crear, la nota aparece, el campo se vacia y el
 *     contador vuelve a "0/500".
 *   - Editar (en linea): <textarea aria-label="Editar nota"> con el texto actual,
 *     botones "Guardar" y "Cancelar" (Cancelar no llama a la API).
 *   - Borrar con confirmacion en linea (sin window.confirm): "Borrar" muestra
 *     "¿Borrar esta nota?" con "Confirmar" y "Cancelar"; DELETE solo tras Confirmar.
 *   - Error de la API: <p role="alert"> con el mensaje del backend; el texto
 *     escrito se conserva (alta y edicion); en el borrado la nota sigue en la lista.
 *   - Mientras una escritura esta en curso, sus botones quedan deshabilitados
 *     (una sola solicitud aunque se pulse dos veces).
 *   - closed = true: solo lectura. Lista visible; sin "Nueva nota", "Añadir nota",
 *     contador, "Editar" ni "Borrar"; sin escrituras.
 *
 * Trazabilidad: S4-AC-1, S4-AC-2, S4-AC-3, S4-AC-5, S4-AC-33 (S4-R-31).
 */
import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
  within,
} from "@testing-library/react";
import { afterEach, describe, expect, it, vi } from "vitest";

import NotesPanel from "../src/components/NotesPanel";
import { deferred } from "./helpers";
import {
  GAME_ID,
  NOTICE_MESSAGES,
  callsTo,
  errorResponse,
  installSlice4Api,
  jsonResponse,
  makeNote,
} from "./slice4Helpers";
import type { Slice4Options } from "./slice4Helpers";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const N1 = makeNote(1, "Lucía dice que estuvo en el despacho");
const N2 = makeNote(2, "Revisar el pañuelo de seda");

async function openPanel(options: Slice4Options = {}, closed = false) {
  const api = installSlice4Api(options);
  render(<NotesPanel gameId={GAME_ID} closed={closed} />);
  await waitFor(() => {
    expect(screen.queryByText("Cargando notas…")).toBeNull();
  });
  return api;
}

const textarea = (name: string) => screen.getByRole("textbox", { name }) as HTMLTextAreaElement;
const type = (name: string, value: string) => {
  fireEvent.change(textarea(name), { target: { value } });
};
const itemOf = (text: string) =>
  within(screen.getByText(text).closest("li") as HTMLElement);

describe("loading and listing (S4-AC-1, S4-AC-33)", () => {
  it("test_s4t7_ac33_shows_a_loading_state_until_the_notes_arrive", async () => {
    const gate = deferred<void>();
    installSlice4Api({ notes: [N1], notesGate: gate.promise });
    render(<NotesPanel gameId={GAME_ID} />);
    expect(screen.getByText("Cargando notas…")).toBeTruthy();
    gate.resolve();
    await screen.findByText(N1.text);
    expect(screen.queryByText("Cargando notas…")).toBeNull();
  });

  it("test_s4t7_ac1_lists_saved_notes_in_creation_order", async () => {
    const { calls } = await openPanel({ notes: [N1, N2] });
    expect(screen.getByRole("heading", { level: 3, name: "Notas" })).toBeTruthy();
    const items = within(screen.getByRole("list", { name: "Notas guardadas" })).getAllByRole("listitem");
    expect(items.map((li) => li.textContent)).toEqual([
      expect.stringContaining(N1.text),
      expect.stringContaining(N2.text),
    ]);
    expect(callsTo(calls, "GET", "/notes")).toHaveLength(1);
  });

  it("test_s4t7_ac1_without_notes_shows_the_empty_message", async () => {
    await openPanel({ notes: [] });
    expect(screen.getByText("Todavía no has escrito notas.")).toBeTruthy();
    expect(screen.queryAllByRole("listitem")).toHaveLength(0);
  });

  it("test_s4t7_ac33_a_failed_load_shows_the_backend_message", async () => {
    await openPanel({
      notesGetResponse: () => errorResponse(500, "INTERNAL_ERROR", "No se pudieron cargar las notas."),
    });
    expect((await screen.findByRole("alert")).textContent).toContain(
      "No se pudieron cargar las notas.",
    );
  });
});

describe("adding (S4-AC-1)", () => {
  it("test_s4t7_ac1_adds_a_note_shows_it_and_clears_the_field", async () => {
    const { calls } = await openPanel();
    type("Nueva nota", "  Pista del jardín  ");
    fireEvent.click(screen.getByRole("button", { name: "Añadir nota" }));
    await screen.findByText("Pista del jardín");
    const posts = callsTo(calls, "POST", "/notes");
    expect(posts).toHaveLength(1);
    expect(JSON.parse(posts[0].body ?? "{}")).toEqual({ text: expect.stringContaining("Pista del jardín") });
    expect(textarea("Nueva nota").value).toBe("");
    expect(screen.getByText("0/500")).toBeTruthy();
  });

  it("test_s4t7_ac1_a_new_note_goes_after_the_existing_ones", async () => {
    await openPanel({ notes: [N1] });
    type("Nueva nota", "Segunda nota");
    fireEvent.click(screen.getByRole("button", { name: "Añadir nota" }));
    await screen.findByText("Segunda nota");
    const items = screen.getAllByRole("listitem").map((li) => li.textContent ?? "");
    expect(items[0]).toContain(N1.text);
    expect(items[1]).toContain("Segunda nota");
  });

  it("test_s4t7_ac3_textarea_is_limited_to_500_characters_with_a_live_counter", async () => {
    await openPanel();
    expect(textarea("Nueva nota").maxLength).toBe(500);
    expect(screen.getByText("0/500")).toBeTruthy();
    type("Nueva nota", "hola");
    expect(screen.getByText("4/500")).toBeTruthy();
    type("Nueva nota", "x".repeat(500));
    expect(screen.getByText("500/500")).toBeTruthy();
  });

  it("test_s4t7_ac33_disables_the_add_button_while_saving_and_sends_one_request", async () => {
    const gate = deferred<void>();
    const { calls } = await openPanel({ writeGate: gate.promise });
    type("Nueva nota", "Solo una vez");
    const add = screen.getByRole("button", { name: "Añadir nota" }) as HTMLButtonElement;
    fireEvent.click(add);
    await waitFor(() => {
      expect(add.disabled).toBe(true);
    });
    fireEvent.click(add);
    gate.resolve();
    await screen.findByText("Solo una vez");
    expect(callsTo(calls, "POST", "/notes")).toHaveLength(1);
  });
});

describe("errors keep what the player wrote (S4-AC-3, S4-AC-33)", () => {
  it("test_s4t7_ac3_invalid_note_shows_the_backend_message_and_keeps_the_text", async () => {
    await openPanel({
      postNote: () => errorResponse(422, "INVALID_NOTE", NOTICE_MESSAGES.invalidNote),
    });
    type("Nueva nota", "texto que se conserva");
    fireEvent.click(screen.getByRole("button", { name: "Añadir nota" }));
    expect((await screen.findByRole("alert")).textContent).toContain(NOTICE_MESSAGES.invalidNote);
    expect(textarea("Nueva nota").value).toBe("texto que se conserva");
    expect(screen.queryAllByRole("listitem")).toHaveLength(0);
  });

  it("test_s4t7_ac3_note_limit_shows_the_backend_message_and_keeps_the_text", async () => {
    await openPanel({
      postNote: () => errorResponse(409, "NOTE_LIMIT_REACHED", NOTICE_MESSAGES.noteLimit),
    });
    type("Nueva nota", "la nota 51");
    fireEvent.click(screen.getByRole("button", { name: "Añadir nota" }));
    expect((await screen.findByRole("alert")).textContent).toContain(NOTICE_MESSAGES.noteLimit);
    expect(textarea("Nueva nota").value).toBe("la nota 51");
  });

  it("test_s4t7_ac33_a_non_api_failure_shows_the_generic_message_and_keeps_the_text", async () => {
    await openPanel({ postNote: () => new Response("<html>", { status: 502 }) });
    type("Nueva nota", "sin perder nada");
    fireEvent.click(screen.getByRole("button", { name: "Añadir nota" }));
    expect((await screen.findByRole("alert")).textContent).toContain(
      "No se pudo completar la operación. Inténtalo de nuevo.",
    );
    expect(textarea("Nueva nota").value).toBe("sin perder nada");
  });

  it("test_s4t7_ac33_a_later_success_clears_the_previous_error", async () => {
    let first = true;
    await openPanel({
      postNote: () => {
        if (first) {
          first = false;
          return errorResponse(422, "INVALID_NOTE", NOTICE_MESSAGES.invalidNote);
        }
        return jsonResponse(201, makeNote(7, "ahora sí"));
      },
    });
    type("Nueva nota", "ahora sí");
    fireEvent.click(screen.getByRole("button", { name: "Añadir nota" }));
    await screen.findByRole("alert");
    fireEvent.click(screen.getByRole("button", { name: "Añadir nota" }));
    await screen.findByText("ahora sí", { selector: "li *, li" });
    expect(screen.queryByRole("alert")).toBeNull();
  });
});

describe("editing (S4-AC-2)", () => {
  it("test_s4t7_ac2_edit_replaces_only_that_note", async () => {
    const { calls } = await openPanel({ notes: [N1, N2] });
    fireEvent.click(itemOf(N1.text).getByRole("button", { name: /^Editar/ }));
    expect(textarea("Editar nota").value).toBe(N1.text);
    fireEvent.change(textarea("Editar nota"), { target: { value: "Lucía estuvo en la sala" } });
    fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
    await screen.findByText("Lucía estuvo en la sala");
    expect(screen.queryByText(N1.text)).toBeNull();
    expect(screen.getByText(N2.text)).toBeTruthy();
    const puts = calls.filter((c) => c.method === "PUT");
    expect(puts).toHaveLength(1);
    expect(puts[0].path).toBe(`/api/games/${GAME_ID}/notes/${N1.id}`);
    expect(JSON.parse(puts[0].body ?? "{}")).toEqual({ text: "Lucía estuvo en la sala" });
    expect(screen.queryByRole("textbox", { name: "Editar nota" })).toBeNull();
  });

  it("test_s4t7_ac2_cancel_edit_does_not_call_the_api_and_keeps_the_text", async () => {
    const { calls } = await openPanel({ notes: [N1] });
    fireEvent.click(itemOf(N1.text).getByRole("button", { name: /^Editar/ }));
    fireEvent.change(textarea("Editar nota"), { target: { value: "cambio descartado" } });
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.getByText(N1.text)).toBeTruthy();
    expect(screen.queryByText("cambio descartado")).toBeNull();
    expect(calls.filter((c) => c.method === "PUT")).toHaveLength(0);
  });

  it("test_s4t7_ac3_edit_error_shows_the_backend_message_and_keeps_the_edited_text", async () => {
    await openPanel({
      notes: [N1],
      putNote: () => errorResponse(422, "INVALID_NOTE", NOTICE_MESSAGES.invalidNote),
    });
    fireEvent.click(itemOf(N1.text).getByRole("button", { name: /^Editar/ }));
    fireEvent.change(textarea("Editar nota"), { target: { value: "edición rechazada" } });
    fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
    expect((await screen.findByRole("alert")).textContent).toContain(NOTICE_MESSAGES.invalidNote);
    expect(textarea("Editar nota").value).toBe("edición rechazada");
  });

  it("test_s4t7_ac2_edit_textarea_is_limited_to_500_characters", async () => {
    await openPanel({ notes: [N1] });
    fireEvent.click(itemOf(N1.text).getByRole("button", { name: /^Editar/ }));
    expect(textarea("Editar nota").maxLength).toBe(500);
  });
});

describe("deleting with confirmation (S4-AC-2)", () => {
  it("test_s4t7_ac2_delete_asks_for_confirmation_before_calling_the_api", async () => {
    const { calls } = await openPanel({ notes: [N1, N2] });
    fireEvent.click(itemOf(N1.text).getByRole("button", { name: /^Borrar/ }));
    expect(screen.getByText("¿Borrar esta nota?")).toBeTruthy();
    expect(calls.filter((c) => c.method === "DELETE")).toHaveLength(0);
    expect(screen.getByText(N1.text)).toBeTruthy();
  });

  it("test_s4t7_ac2_confirming_deletes_only_that_note", async () => {
    const { calls } = await openPanel({ notes: [N1, N2] });
    fireEvent.click(itemOf(N1.text).getByRole("button", { name: /^Borrar/ }));
    fireEvent.click(screen.getByRole("button", { name: "Confirmar" }));
    await waitFor(() => {
      expect(screen.queryByText(N1.text)).toBeNull();
    });
    expect(screen.getByText(N2.text)).toBeTruthy();
    const deletes = calls.filter((c) => c.method === "DELETE");
    expect(deletes).toHaveLength(1);
    expect(deletes[0].path).toBe(`/api/games/${GAME_ID}/notes/${N1.id}`);
  });

  it("test_s4t7_ac2_cancelling_the_confirmation_keeps_the_note_and_makes_no_call", async () => {
    const { calls } = await openPanel({ notes: [N1] });
    fireEvent.click(itemOf(N1.text).getByRole("button", { name: /^Borrar/ }));
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(screen.queryByText("¿Borrar esta nota?")).toBeNull();
    expect(screen.getByText(N1.text)).toBeTruthy();
    expect(calls.filter((c) => c.method === "DELETE")).toHaveLength(0);
  });

  it("test_s4t7_ac33_delete_error_shows_the_backend_message_and_keeps_the_note", async () => {
    await openPanel({
      notes: [N1],
      deleteNote: () => errorResponse(404, "NOTE_NOT_FOUND", NOTICE_MESSAGES.noteNotFound),
    });
    fireEvent.click(itemOf(N1.text).getByRole("button", { name: /^Borrar/ }));
    fireEvent.click(screen.getByRole("button", { name: "Confirmar" }));
    expect((await screen.findByRole("alert")).textContent).toContain(NOTICE_MESSAGES.noteNotFound);
    expect(screen.getByText(N1.text)).toBeTruthy();
  });
});

// Correccion del reviewer: nombre accesible distinto por nota ("Editar nota 1", "Borrar nota 1").
describe("accessible names per note (S4-AC-2, S4-AC-33)", () => {
  it("test_s4t7_ac2_each_note_has_distinct_edit_and_delete_button_names", async () => {
    await openPanel({ notes: [N1, N2] });
    for (const name of ["Editar nota 1", "Editar nota 2", "Borrar nota 1", "Borrar nota 2"]) {
      expect(screen.getByRole("button", { name })).toBeTruthy();
    }
    const names = [...screen.getAllByRole("button", { name: /^(Editar|Borrar) nota \d+$/ })].map(
      (b) => b.getAttribute("aria-label"),
    );
    expect(new Set(names).size).toBe(4);
  });

  it("test_s4t7_ac2_the_numbered_edit_button_edits_that_note", async () => {
    const { calls } = await openPanel({ notes: [N1, N2] });
    fireEvent.click(screen.getByRole("button", { name: "Editar nota 2" }));
    expect(textarea("Editar nota").value).toBe(N2.text);
    fireEvent.click(screen.getByRole("button", { name: "Guardar" }));
    await waitFor(() => {
      expect(calls.filter((c) => c.method === "PUT")).toHaveLength(1);
    });
    expect(calls.filter((c) => c.method === "PUT")[0].path).toBe(
      `/api/games/${GAME_ID}/notes/${N2.id}`,
    );
  });

  it("test_s4t7_ac2_the_numbered_delete_button_deletes_that_note", async () => {
    const { calls } = await openPanel({ notes: [N1, N2] });
    fireEvent.click(screen.getByRole("button", { name: "Borrar nota 2" }));
    fireEvent.click(screen.getByRole("button", { name: "Confirmar" }));
    await waitFor(() => {
      expect(screen.queryByText(N2.text)).toBeNull();
    });
    expect(screen.getByText(N1.text)).toBeTruthy();
    const deletes = calls.filter((c) => c.method === "DELETE");
    expect(deletes).toHaveLength(1);
    expect(deletes[0].path).toBe(`/api/games/${GAME_ID}/notes/${N2.id}`);
  });

  it("test_s4t7_ac5_closed_shows_no_numbered_edit_or_delete_buttons", async () => {
    await openPanel({ notes: [N1, N2], closed: true }, true);
    expect(screen.queryByRole("button", { name: /^(Editar|Borrar) nota/ })).toBeNull();
  });
});

describe("closed game is read-only (S4-AC-5)", () => {
  it("test_s4t7_ac5_closed_shows_the_notes_without_any_write_control", async () => {
    const { calls } = await openPanel({ notes: [N1, N2], closed: true }, true);
    expect(screen.getByText(N1.text)).toBeTruthy();
    expect(screen.getByText(N2.text)).toBeTruthy();
    expect(screen.queryByRole("textbox")).toBeNull();
    expect(screen.queryByRole("button", { name: "Añadir nota" })).toBeNull();
    expect(screen.queryByRole("button", { name: /^(Editar|Borrar)/ })).toBeNull();
    expect(screen.queryByText(/\/500/)).toBeNull();
    expect(calls.filter((c) => c.method !== "GET")).toHaveLength(0);
  });

  it("test_s4t7_ac5_closed_without_notes_shows_the_empty_message_and_no_form", async () => {
    await openPanel({ notes: [], closed: true }, true);
    expect(screen.getByText("Todavía no has escrito notas.")).toBeTruthy();
    expect(screen.queryByRole("textbox")).toBeNull();
  });

  it("test_s4t7_ac5_open_game_does_show_the_write_controls", async () => {
    await openPanel({ notes: [N1] });
    expect(screen.getByRole("button", { name: "Añadir nota" })).toBeTruthy();
    expect(itemOf(N1.text).getByRole("button", { name: /^Editar/ })).toBeTruthy();
    expect(itemOf(N1.text).getByRole("button", { name: /^Borrar/ })).toBeTruthy();
  });
});
