/*
 * S3-T13 (fase Red): pruebas del formulario de acusacion.
 *
 * Interfaz impuesta al futuro `frontend/src/components/AccusationForm.tsx`:
 *
 *   export default function AccusationForm(props: {
 *     gameId: string;
 *     suspects: Suspect[];        // los 3 sospechosos del expediente
 *     evidence: Evidence[];       // SOLO las evidencias ya descubiertas
 *     onResult: (result: AccusationResult) => void;  // acusacion aceptada
 *     onCancel: () => void;
 *   }): JSX.Element
 *
 * Los motivos los obtiene el propio formulario con `fetchMotives()` (GET
 * /api/motives); el envio usa `submitAccusation` y, ante 409 GAME_CLOSED,
 * `getAccusation` (src/api.ts, ver accusationApi.test.ts).
 *
 * Contrato de accesibilidad (espanol):
 *   - <form aria-label="Acusación final"> (role form).
 *   - Culpable: <fieldset><legend>Culpable</legend> (role group "Culpable") con
 *     un <input type="radio"> por sospechoso; nombre accesible = nombre del
 *     sospechoso. Exactamente 3 radios.
 *   - Motivo: <label>Motivo</label> + <select> (getByLabelText("Motivo")) con
 *     una opcion de marcador (value "") "Elige un motivo" y una <option> por
 *     motivo (value = id, texto = label del catalogo): 7 opciones reales.
 *   - Evidencias: <fieldset><legend>Evidencias que sustentan tu acusación
 *     (máximo 5)</legend> (role group, nombre /Evidencias/) con un checkbox por
 *     evidencia descubierta; nombre accesible = descripcion. Con 5 marcadas, los
 *     checkbox no marcados quedan disabled; al desmarcar uno se rehabilitan.
 *   - Sin evidencias descubiertas: role="status" con texto /no has descubierto
 *     evidencias/i, sin checkbox de evidencia, y el envio deshabilitado.
 *   - Razonamiento: <label>Tu razonamiento</label> + <textarea maxLength=1000>;
 *     contador con texto exacto "{n}/1000".
 *   - Confirmacion: <input type="checkbox"> con label que contiene "única e
 *     irreversible" (nombre accesible /única e irreversible/i). Obligatoria.
 *   - Boton "Presentar acusación" (type submit): deshabilitado si falta
 *     sospechoso, motivo, evidencias (>=1), razonamiento (tras recortar),
 *     confirmacion, o si hay un envio en curso. Un submit forzado del <form>
 *     sin confirmar NO hace POST.
 *   - Boton "Cancelar": llama a onCancel.
 *   - Carga: role="status" con texto /Evaluando tu acusación/; durante la carga
 *     el boton de envio esta deshabilitado y no se reenvia.
 *   - Error: role="alert" con el mensaje de ApiError (backend o generico). Se
 *     conserva todo lo escrito y se permite reintentar.
 *   - Cuerpo del POST: {suspect_id, motive_id, evidence_ids, reasoning}.
 *
 * Trazabilidad: S3-AC-1, S3-AC-3, S3-AC-28 (S3-R-1..4, S3-R-28, S3-R-29).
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

import AccusationForm from "../src/components/AccusationForm";
import { GAME_ID, deferred, errorResponse, jsonResponse } from "./helpers";
import {
  ALL_EVIDENCE,
  MARTIN,
  MOTIVES,
  SUSPECTS,
  accusationGets,
  accusationPosts,
  installAccusationApi,
  makeResult,
} from "./accusationHelpers";
import type { AccusationApiOptions } from "./accusationHelpers";

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
});

const REASONING = "La vitrina fue forzada por alguien con acceso nocturno.";

function renderForm(
  evidence = ALL_EVIDENCE.slice(0, 3),
  options: AccusationApiOptions = {},
) {
  const api = installAccusationApi(options);
  const onResult = vi.fn();
  const onCancel = vi.fn();
  render(
    <AccusationForm
      gameId={GAME_ID}
      suspects={SUSPECTS}
      evidence={evidence}
      onResult={onResult}
      onCancel={onCancel}
    />,
  );
  return { ...api, onResult, onCancel };
}

const form = () => screen.getByRole("form", { name: "Acusación final" });
const select = () => screen.getByLabelText("Motivo") as HTMLSelectElement;
const textbox = () => screen.getByLabelText("Tu razonamiento") as HTMLTextAreaElement;
const submitButton = () =>
  screen.getByRole("button", { name: "Presentar acusación" }) as HTMLButtonElement;
const confirmBox = () =>
  screen.getByRole("checkbox", { name: /única e irreversible/i }) as HTMLInputElement;
const evidenceGroup = () => screen.getByRole("group", { name: /Evidencias/ });
const evidenceBoxes = () =>
  within(evidenceGroup()).getAllByRole("checkbox") as HTMLInputElement[];

async function motivesLoaded() {
  await screen.findByRole("option", { name: MOTIVES[0].label });
}

async function fillValid() {
  await motivesLoaded();
  fireEvent.click(screen.getByRole("radio", { name: MARTIN.name }));
  fireEvent.change(select(), { target: { value: MOTIVES[0].id } });
  fireEvent.click(screen.getByRole("checkbox", { name: ALL_EVIDENCE[0].description }));
  fireEvent.click(screen.getByRole("checkbox", { name: ALL_EVIDENCE[2].description }));
  fireEvent.change(textbox(), { target: { value: REASONING } });
}

function ensureConfirmed() {
  if (!confirmBox().checked) fireEvent.click(confirmBox());
}

describe("form fields (S3-AC-1, S3-R-2, S3-R-3)", () => {
  it("test_s3t13_ac1_shows_a_radio_per_suspect_and_exactly_three", async () => {
    renderForm();
    const radios = screen.getAllByRole("radio");
    expect(radios).toHaveLength(3);
    for (const suspect of SUSPECTS) {
      expect(screen.getByRole("radio", { name: suspect.name })).toBeTruthy();
    }
    expect(screen.getByRole("group", { name: "Culpable" })).toBeTruthy();
    await motivesLoaded();
  });

  it("test_s3t13_ac1_motive_select_lists_the_7_motives_from_get_motives", async () => {
    const { calls } = renderForm();
    await motivesLoaded();
    expect(
      calls.some((c) => c.method === "GET" && c.path === "/api/motives"),
    ).toBe(true);
    const real = within(select())
      .getAllByRole("option")
      .filter((o) => (o as HTMLOptionElement).value !== "");
    expect(real).toHaveLength(7);
    for (const motive of MOTIVES) {
      const option = within(select()).getByRole("option", {
        name: motive.label,
      }) as HTMLOptionElement;
      expect(option.value).toBe(motive.id);
    }
    expect(within(select()).getByRole("option", { name: "Elige un motivo" })).toBeTruthy();
  });

  it("test_s3t13_ac1_evidence_checkboxes_only_for_discovered_evidence", async () => {
    renderForm(ALL_EVIDENCE.slice(0, 3));
    expect(evidenceBoxes()).toHaveLength(3);
    for (const evidence of ALL_EVIDENCE.slice(0, 3)) {
      expect(screen.getByRole("checkbox", { name: evidence.description })).toBeTruthy();
    }
    expect(
      screen.queryByRole("checkbox", { name: ALL_EVIDENCE[3].description }),
    ).toBeNull();
    await motivesLoaded();
  });

  it("test_s3t13_ac1_at_most_5_evidence_can_be_checked", async () => {
    renderForm(ALL_EVIDENCE);
    await motivesLoaded();
    const boxes = evidenceBoxes();
    expect(boxes).toHaveLength(7);
    for (const box of boxes.slice(0, 5)) fireEvent.click(box);
    expect(boxes.filter((b) => b.checked)).toHaveLength(5);
    expect(boxes[5].disabled).toBe(true);
    expect(boxes[6].disabled).toBe(true);
    fireEvent.click(boxes[6]);
    expect(boxes[6].checked).toBe(false);
    fireEvent.click(boxes[0]);
    expect(boxes[0].checked).toBe(false);
    expect(boxes[5].disabled).toBe(false);
    fireEvent.click(boxes[5]);
    expect(boxes.filter((b) => b.checked)).toHaveLength(5);
  });

  it("test_s3t13_ac1_reasoning_textarea_has_maxlength_1000_and_counter", async () => {
    renderForm();
    await motivesLoaded();
    expect(textbox().maxLength).toBe(1000);
    expect(screen.getByText("0/1000")).toBeTruthy();
    fireEvent.change(textbox(), { target: { value: "Pistas claras" } });
    expect(screen.getByText("13/1000")).toBeTruthy();
  });

  it("test_s3t13_ac1_without_discovered_evidence_shows_notice_and_disables_submit", async () => {
    renderForm([]);
    await motivesLoaded();
    const notice = screen
      .getAllByRole("status")
      .find((el) => /no has descubierto evidencias/i.test(el.textContent ?? ""));
    expect(notice).toBeDefined();
    // Only the confirmation checkbox remains: no evidence checkbox exists.
    expect(screen.getAllByRole("checkbox")).toHaveLength(1);
    fireEvent.click(screen.getByRole("radio", { name: MARTIN.name }));
    fireEvent.change(select(), { target: { value: MOTIVES[0].id } });
    fireEvent.change(textbox(), { target: { value: REASONING } });
    fireEvent.click(confirmBox());
    expect(submitButton().disabled).toBe(true);
  });

  it("test_s3t13_ac1_with_evidence_there_is_no_missing_evidence_notice", async () => {
    renderForm();
    await motivesLoaded();
    expect(screen.queryByText(/no has descubierto evidencias/i)).toBeNull();
  });

  it("test_s3t13_cancel_button_calls_on_cancel", async () => {
    const { onCancel } = renderForm();
    await motivesLoaded();
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    expect(onCancel).toHaveBeenCalledTimes(1);
  });
});

describe("explicit confirmation (S3-AC-3, S3-R-4)", () => {
  it("test_s3t13_ac3_confirmation_warns_the_accusation_is_unique_and_irreversible", async () => {
    renderForm();
    await motivesLoaded();
    expect(confirmBox().checked).toBe(false);
    expect(form().textContent ?? "").toMatch(/única e irreversible/i);
  });

  it("test_s3t13_ac3_submit_is_disabled_until_all_fields_and_confirmation", async () => {
    renderForm();
    await fillValid();
    expect(submitButton().disabled).toBe(true);
    fireEvent.click(confirmBox());
    expect(submitButton().disabled).toBe(false);
    fireEvent.click(confirmBox());
    expect(submitButton().disabled).toBe(true);
  });

  it("test_s3t13_ac3_each_missing_field_keeps_submit_disabled", async () => {
    renderForm();
    await motivesLoaded();
    fireEvent.click(confirmBox());
    expect(submitButton().disabled).toBe(true);
    fireEvent.click(screen.getByRole("radio", { name: MARTIN.name }));
    expect(submitButton().disabled).toBe(true);
    fireEvent.change(select(), { target: { value: MOTIVES[1].id } });
    expect(submitButton().disabled).toBe(true);
    fireEvent.click(screen.getByRole("checkbox", { name: ALL_EVIDENCE[0].description }));
    expect(submitButton().disabled).toBe(true);
    fireEvent.change(textbox(), { target: { value: "   " } });
    expect(submitButton().disabled).toBe(true);
    fireEvent.change(textbox(), { target: { value: REASONING } });
    expect(submitButton().disabled).toBe(false);
  });

  it("test_s3t13_ac3_forced_submit_without_confirmation_makes_no_post", async () => {
    const { calls, onResult } = renderForm();
    await fillValid();
    fireEvent.submit(form());
    await new Promise((r) => setTimeout(r, 20));
    expect(accusationPosts(calls)).toHaveLength(0);
    expect(onResult).not.toHaveBeenCalled();
  });
});

describe("submission (S3-AC-2 transport, S3-AC-28)", () => {
  it("test_s3t13_ac3_confirmed_submit_posts_the_exact_body_and_returns_the_result", async () => {
    const { calls, onResult } = renderForm();
    await fillValid();
    fireEvent.click(confirmBox());
    fireEvent.click(submitButton());
    await waitFor(() => {
      expect(onResult).toHaveBeenCalledTimes(1);
    });
    const posts = accusationPosts(calls);
    expect(posts).toHaveLength(1);
    const body = JSON.parse(posts[0].body ?? "null") as {
      suspect_id: string;
      motive_id: string;
      evidence_ids: string[];
      reasoning: string;
    };
    expect(Object.keys(body).sort()).toEqual(
      ["evidence_ids", "motive_id", "reasoning", "suspect_id"],
    );
    expect(body.suspect_id).toBe(MARTIN.id);
    expect(body.motive_id).toBe(MOTIVES[0].id);
    expect([...body.evidence_ids].sort()).toEqual(
      [ALL_EVIDENCE[0].id, ALL_EVIDENCE[2].id].sort(),
    );
    expect(body.reasoning).toBe(REASONING);
    expect(onResult).toHaveBeenCalledWith(makeResult());
  });

  it("test_s3t13_ac28_shows_loading_state_and_blocks_resubmission", async () => {
    const gate = deferred<Response>();
    const { calls, onResult } = renderForm(ALL_EVIDENCE.slice(0, 3), {
      postAccusation: () => gate.promise,
    });
    await fillValid();
    fireEvent.click(confirmBox());
    fireEvent.click(submitButton());
    await waitFor(() => {
      expect(screen.getByRole("status").textContent ?? "").toMatch(
        /Evaluando tu acusación/,
      );
    });
    expect(submitButton().disabled).toBe(true);
    fireEvent.click(submitButton());
    fireEvent.submit(form());
    await new Promise((r) => setTimeout(r, 20));
    expect(accusationPosts(calls)).toHaveLength(1);
    expect(onResult).not.toHaveBeenCalled();
    gate.resolve(jsonResponse(201, makeResult()));
    await waitFor(() => {
      expect(onResult).toHaveBeenCalledTimes(1);
    });
    expect(accusationPosts(calls)).toHaveLength(1);
  });

  it("test_s3t13_ac28_validation_error_shows_backend_message_and_keeps_input", async () => {
    const message =
      "Revisa la acusación: elige un sospechoso, un motivo y de 1 a 5 evidencias descubiertas.";
    let attempt = 0;
    const { calls, onResult } = renderForm(ALL_EVIDENCE.slice(0, 3), {
      postAccusation: () => {
        attempt += 1;
        return attempt === 1
          ? errorResponse(422, "INVALID_ACCUSATION", message)
          : jsonResponse(201, makeResult());
      },
    });
    await fillValid();
    fireEvent.click(confirmBox());
    fireEvent.click(submitButton());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(message);
    expect(onResult).not.toHaveBeenCalled();

    expect((screen.getByRole("radio", { name: MARTIN.name }) as HTMLInputElement).checked).toBe(true);
    expect(select().value).toBe(MOTIVES[0].id);
    expect(
      (screen.getByRole("checkbox", { name: ALL_EVIDENCE[0].description }) as HTMLInputElement).checked,
    ).toBe(true);
    expect(
      (screen.getByRole("checkbox", { name: ALL_EVIDENCE[2].description }) as HTMLInputElement).checked,
    ).toBe(true);
    expect(
      (screen.getByRole("checkbox", { name: ALL_EVIDENCE[1].description }) as HTMLInputElement).checked,
    ).toBe(false);
    expect(textbox().value).toBe(REASONING);
    expect(screen.getByText(`${String(REASONING.length)}/1000`)).toBeTruthy();

    ensureConfirmed();
    expect(submitButton().disabled).toBe(false);
    fireEvent.click(submitButton());
    await waitFor(() => {
      expect(onResult).toHaveBeenCalledTimes(1);
    });
    expect(accusationPosts(calls)).toHaveLength(2);
  });

  it("test_s3t13_ac28_inference_in_progress_shows_message_and_allows_retry", async () => {
    const message = "Hay una operación en curso. Espera a que termine.";
    const { calls } = renderForm(ALL_EVIDENCE.slice(0, 3), {
      postAccusation: () => errorResponse(409, "INFERENCE_IN_PROGRESS", message),
    });
    await fillValid();
    fireEvent.click(confirmBox());
    fireEvent.click(submitButton());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(message);
    expect(textbox().value).toBe(REASONING);
    expect(screen.queryByRole("status")).toBeNull();
    ensureConfirmed();
    expect(submitButton().disabled).toBe(false);
    expect(accusationPosts(calls)).toHaveLength(1);
  });

  it("test_s3t13_ac28_unknown_error_shows_generic_message", async () => {
    renderForm(ALL_EVIDENCE.slice(0, 3), {
      postAccusation: () => new Response("boom", { status: 500 }),
    });
    await fillValid();
    fireEvent.click(confirmBox());
    fireEvent.click(submitButton());
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain(
      "No se pudo completar la operación. Inténtalo de nuevo.",
    );
    expect(textbox().value).toBe(REASONING);
  });

  it("test_s3t13_ac19_game_closed_409_loads_the_saved_result", async () => {
    const { calls, onResult } = renderForm(ALL_EVIDENCE.slice(0, 3), {
      postAccusation: () =>
        errorResponse(
          409,
          "GAME_CLOSED",
          "La investigación está cerrada: ya presentaste tu acusación. Consulta el resultado.",
        ),
    });
    await fillValid();
    fireEvent.click(confirmBox());
    fireEvent.click(submitButton());
    await waitFor(() => {
      expect(onResult).toHaveBeenCalledTimes(1);
    });
    expect(onResult).toHaveBeenCalledWith(makeResult());
    expect(accusationGets(calls)).toHaveLength(1);
    expect(accusationPosts(calls)).toHaveLength(1);
    expect(screen.queryByRole("alert")).toBeNull();
  });
});
