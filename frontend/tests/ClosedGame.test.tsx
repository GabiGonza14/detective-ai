/*
 * S3-T13 (fase Red): acusacion y partida cerrada dentro de la aplicacion.
 *
 * Se prueba a traves de `<App />` en la ruta /games/{id} (como CaseFileView.test)
 * para no fijar las props internas de CaseFileView; solo se fija lo visible.
 *
 * Interfaz impuesta:
 *
 *   CaseFile (src/api.ts) gana `closed: boolean`.
 *
 *   App / GameView:
 *     - Si `closed` es falso NO llama a GET .../accusation.
 *     - Si `closed` es verdadero (recarga o URL) llama a getAccusation(gameId)
 *       una vez por carga y muestra <ResultView> (region "Resultado de la
 *       acusación"), sin POST de acusacion ni de mensajes.
 *     - Tras una acusacion aceptada (201) o un 409 GAME_CLOSED muestra el
 *       <ResultView> y pasa a modo cerrado sin recargar.
 *
 *   CaseFileView:
 *     - Boton <button>Acusar</button> (nombre accesible exacto "Acusar")
 *       visible mientras `closed` es falso; al pulsarlo aparece
 *       <AccusationForm> (form "Acusación final"). Desaparece al cerrar.
 *     - Modo cerrado: el expediente, los lugares, las evidencias descubiertas
 *       y las conversaciones siguen visibles. Los botones "Inspeccionar ..." se
 *       deshabilitan y la seccion "Lugares" muestra el aviso
 *       /investigación está cerrada/i.
 *
 *   InterrogationPanel gana la prop opcional `closed?: boolean` (por defecto
 *   false). Con closed = true: se puede seleccionar un sospechoso y leer su
 *   conversacion (GET), pero "Enviar pregunta" queda deshabilitado aunque haya
 *   texto, no se hace POST de mensajes, y el panel muestra el aviso
 *   "La investigación está cerrada: ya no se pueden enviar mensajes."
 *   (la prueba comprueba /investigación está cerrada/i dentro de la region
 *   "Interrogatorio").
 *
 * Trazabilidad: S3-AC-1, S3-AC-3, S3-AC-13/17 (DOM sin solucion), S3-AC-19,
 * S3-AC-28, S3-AC-29 (S3-R-1, S3-R-17, S3-R-19, S3-R-29..31).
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

import App from "../src/App";
import InterrogationPanel from "../src/components/InterrogationPanel";
import { GAME_ID, LOCATIONS, TITLE, errorResponse } from "./helpers";
import {
  ALL_EVIDENCE,
  ALL_LOCATION_IDS,
  MARTIN,
  MOTIVES,
  SOLUTION,
  SUSPECTS,
  accusationGets,
  accusationPosts,
  installAccusationApi,
  makeResult,
} from "./accusationHelpers";
import type { AccusationApiOptions } from "./accusationHelpers";
import { goToScene, sceneButton } from "./sceneHelpers";

beforeEach(() => {
  window.history.replaceState(null, "", `/games/${GAME_ID}`);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

const RESULT_REGION = "Resultado de la acusación";

async function openApp(options: AccusationApiOptions = {}) {
  const api = installAccusationApi(options);
  render(<App />);
  await screen.findByRole("heading", { level: 2, name: TITLE });
  return api;
}

/*
 * Issue #57 (Noir V3): the intermediate "Acusar" button no longer exists. The
 * accusation form is the "Acusación" scene, reached from the scene navigation
 * and only while the game is open.
 */
const accusationOpen = () => !sceneButton("Acusación").disabled;
const openAccusation = () => {
  goToScene("Acusación");
};

async function fillAndSubmit() {
  await screen.findByRole("option", { name: MOTIVES[0].label });
  fireEvent.click(screen.getByRole("radio", { name: MARTIN.name }));
  fireEvent.change(screen.getByLabelText("Motivo"), {
    target: { value: MOTIVES[0].id },
  });
  fireEvent.click(screen.getByRole("checkbox", { name: ALL_EVIDENCE[0].description }));
  fireEvent.change(screen.getByLabelText("Tu razonamiento"), {
    target: { value: "La vitrina fue forzada por alguien con acceso nocturno." },
  });
  fireEvent.click(screen.getByRole("checkbox", { name: /única e irreversible/i }));
  fireEvent.click(screen.getByRole("button", { name: "Presentar acusación" }));
}

describe("accuse action while the game is open (S3-AC-1, S3-R-1)", () => {
  it("test_s3t13_ac1_accusation_scene_is_available_on_an_open_game_without_prior_actions", async () => {
    const { calls } = await openApp();
    expect(accusationOpen()).toBe(true);
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("test_s3t13_ac1_opening_the_accusation_scene_shows_the_form_with_3_suspects", async () => {
    await openApp({ inspected: [LOCATIONS[0].id] });
    openAccusation();
    const form = await screen.findByRole("form", { name: "Acusación final" });
    expect(within(form).getAllByRole("radio")).toHaveLength(3);
  });

  it("test_s3t13_ac1_without_discovered_evidence_the_form_warns_and_blocks_submit", async () => {
    await openApp();
    openAccusation();
    const form = await screen.findByRole("form", { name: "Acusación final" });
    expect(within(form).getByText(/no has descubierto evidencias/i)).toBeTruthy();
    expect(
      (within(form).getByRole("button", { name: "Presentar acusación" }) as HTMLButtonElement)
        .disabled,
    ).toBe(true);
  });

  it("test_s3t13_ac1_form_offers_only_discovered_evidence", async () => {
    await openApp({ inspected: [LOCATIONS[0].id] });
    openAccusation();
    const form = await screen.findByRole("form", { name: "Acusación final" });
    const group = within(within(form).getByRole("group", { name: /Evidencias/ }));
    expect(group.getAllByRole("checkbox")).toHaveLength(2);
    expect(group.getByRole("checkbox", { name: ALL_EVIDENCE[0].description })).toBeTruthy();
    expect(group.queryByRole("checkbox", { name: ALL_EVIDENCE[2].description })).toBeNull();
  });
});

describe("accusing and closing (S3-AC-2 UI, S3-AC-19, S3-AC-28)", () => {
  it("test_s3t13_ac3_successful_accusation_shows_results_and_closes_the_game", async () => {
    const { calls } = await openApp({ inspected: ALL_LOCATION_IDS });
    openAccusation();
    await fillAndSubmit();
    const region = await screen.findByRole("region", { name: RESULT_REGION });
    expect(within(region).getByRole("heading", { level: 4, name: "Caso resuelto" })).toBeTruthy();
    expect(accusationPosts(calls)).toHaveLength(1);
    expect(accusationOpen()).toBe(false);
    expect(screen.queryByRole("form", { name: "Acusación final" })).toBeNull();
    expect(screen.getByRole("heading", { level: 2, name: TITLE })).toBeTruthy();
  });

  it("test_issue57_accepted_accusation_moves_the_view_to_resultados", async () => {
    await openApp({ inspected: ALL_LOCATION_IDS });
    openAccusation();
    await fillAndSubmit();
    await screen.findByRole("region", { name: RESULT_REGION });
    expect(sceneButton("Resultados").getAttribute("aria-current")).toBe("page");
    expect(sceneButton("Resultados").disabled).toBe(false);
    expect(sceneButton("Acusación").hasAttribute("aria-current")).toBe(false);
    expect(sceneButton("Acusación").disabled).toBe(true);
  });

  it("test_issue57_game_closed_409_also_moves_the_view_to_resultados", async () => {
    await openApp({
      inspected: ALL_LOCATION_IDS,
      postAccusation: () =>
        errorResponse(409, "GAME_CLOSED", "La investigación está cerrada."),
    });
    openAccusation();
    await fillAndSubmit();
    await screen.findByRole("region", { name: RESULT_REGION });
    expect(sceneButton("Resultados").getAttribute("aria-current")).toBe("page");
    expect(sceneButton("Acusación").disabled).toBe(true);
  });

  it("test_s3t13_ac28_game_closed_409_on_submit_loads_the_saved_result", async () => {
    const { calls } = await openApp({
      inspected: ALL_LOCATION_IDS,
      postAccusation: () =>
        errorResponse(
          409,
          "GAME_CLOSED",
          "La investigación está cerrada: ya presentaste tu acusación. Consulta el resultado.",
        ),
    });
    openAccusation();
    await fillAndSubmit();
    await screen.findByRole("region", { name: RESULT_REGION });
    expect(accusationGets(calls)).toHaveLength(1);
    expect(accusationOpen()).toBe(false);
  });

  it("test_s3t13_ac28_validation_error_keeps_the_form_and_the_game_open", async () => {
    await openApp({
      inspected: ALL_LOCATION_IDS,
      postAccusation: () =>
        errorResponse(422, "INVALID_ACCUSATION", "Revisa la acusación: faltan datos."),
    });
    openAccusation();
    await fillAndSubmit();
    const alert = await screen.findByRole("alert");
    expect(alert.textContent).toContain("Revisa la acusación: faltan datos.");
    expect(screen.queryByRole("region", { name: RESULT_REGION })).toBeNull();
    expect(
      (screen.getByLabelText("Tu razonamiento") as HTMLTextAreaElement).value,
    ).toContain("La vitrina fue forzada");
  });
});

describe("closed game on load: reload or URL (S3-AC-29, S3-R-31)", () => {
  const TURNS = {
    [MARTIN.id]: [
      { index: 1, player_message: "¿Dónde estabas?", suspect_reply: "Hacía mi ronda." },
    ],
  };

  it("test_s3t13_ac29_closed_game_fetches_and_shows_the_saved_result", async () => {
    const { calls } = await openApp({ closed: true, inspected: ALL_LOCATION_IDS });
    const region = await screen.findByRole("region", { name: RESULT_REGION });
    expect(accusationGets(calls)).toHaveLength(1);
    expect(accusationPosts(calls)).toHaveLength(0);
    const text = region.textContent ?? "";
    expect(text).toContain(SOLUTION.method);
    expect(text).toContain(SOLUTION.motive);
    expect(text).toContain("Puntuación: 80/100");
    expect(accusationOpen()).toBe(false);
  });

  it("test_s3t13_ac29_reloading_shows_the_same_result_without_new_accusation_post", async () => {
    const api = installAccusationApi({ closed: true, inspected: ALL_LOCATION_IDS });
    const first = render(<App />);
    await screen.findByRole("region", { name: RESULT_REGION });
    first.unmount();
    render(<App />);
    const region = await screen.findByRole("region", { name: RESULT_REGION });
    expect(region.textContent).toContain(makeResult().feedback.text);
    expect(accusationGets(api.calls)).toHaveLength(2);
    expect(accusationPosts(api.calls)).toHaveLength(0);
  });

  it("test_s3t13_ac19_closed_game_keeps_case_file_and_discovered_evidence_visible", async () => {
    await openApp({ closed: true, inspected: ALL_LOCATION_IDS });
    await screen.findByRole("region", { name: RESULT_REGION });
    const headingsByScene = [
      ["Expediente", ["Víctima", "Objeto robado", "Sospechosos"]],
      ["Lugares", ["Lugares"]],
      ["Evidencias", ["Evidencias descubiertas"]],
    ] as const;
    for (const [scene, headings] of headingsByScene) {
      goToScene(scene);
      for (const heading of headings) {
        expect(screen.getByRole("heading", { level: 3, name: heading })).toBeTruthy();
      }
    }
    const evidenceSection = screen
      .getByRole("heading", { level: 3, name: "Evidencias descubiertas" })
      .closest("section") as HTMLElement;
    for (const evidence of ALL_EVIDENCE) {
      expect(within(evidenceSection).getByText(evidence.description)).toBeTruthy();
    }
  });

  it("test_s3t13_ac19_closed_game_disables_inspection_and_shows_notice", async () => {
    const { calls } = await openApp({
      closed: true,
      inspected: [LOCATIONS[0].id],
    });
    await screen.findByRole("region", { name: RESULT_REGION });
    goToScene("Lugares");
    for (const location of LOCATIONS.slice(1)) {
      const button = screen.getByRole("button", {
        name: `Inspeccionar ${location.name}`,
      }) as HTMLButtonElement;
      expect(button.disabled).toBe(true);
      fireEvent.click(button);
    }
    const section = screen
      .getByRole("heading", { level: 3, name: "Lugares" })
      .closest("section") as HTMLElement;
    expect(within(section).getByText(/investigación está cerrada/i)).toBeTruthy();
    expect(calls.some((c) => c.method === "POST" && c.path.includes("/inspection"))).toBe(false);
  });

  it("test_s3t13_ac19_closed_game_keeps_previous_conversations_visible_but_blocks_sending", async () => {
    const { calls } = await openApp({
      closed: true,
      inspected: ALL_LOCATION_IDS,
      turns: TURNS,
    });
    await screen.findByRole("region", { name: RESULT_REGION });
    goToScene("Interrogatorio");
    const panel = within(screen.getByRole("region", { name: "Interrogatorio" }));
    fireEvent.click(panel.getByRole("button", { name: new RegExp(MARTIN.name) }));
    const history = await panel.findByRole("list", {
      name: `Conversación con ${MARTIN.name}`,
    });
    expect(within(history).getByText(/¿Dónde estabas\?/)).toBeTruthy();
    expect(within(history).getByText(/Hacía mi ronda\./)).toBeTruthy();
    expect(panel.getByText(/investigación está cerrada/i)).toBeTruthy();
    fireEvent.change(panel.getByLabelText("Tu pregunta"), {
      target: { value: "¿Algo más?" },
    });
    const send = panel.getByRole("button", { name: "Enviar pregunta" }) as HTMLButtonElement;
    expect(send.disabled).toBe(true);
    fireEvent.click(send);
    await new Promise((r) => setTimeout(r, 20));
    expect(calls.some((c) => c.method === "POST" && c.path.endsWith("/messages"))).toBe(false);
  });
});

describe("InterrogationPanel in closed mode (S3-AC-19)", () => {
  it("test_s3t13_ac19_panel_closed_prop_blocks_sending_but_shows_history", async () => {
    const { calls } = installAccusationApi({
      closed: true,
      turns: {
        [MARTIN.id]: [
          { index: 1, player_message: "¿Dónde estabas?", suspect_reply: "Hacía mi ronda." },
        ],
      },
    });
    render(<InterrogationPanel gameId={GAME_ID} suspects={SUSPECTS} closed />);
    fireEvent.click(screen.getByRole("button", { name: new RegExp(MARTIN.name) }));
    const history = await screen.findByRole("list", {
      name: `Conversación con ${MARTIN.name}`,
    });
    expect(within(history).getByText(/Hacía mi ronda\./)).toBeTruthy();
    expect(screen.getByText(/investigación está cerrada/i)).toBeTruthy();
    fireEvent.change(screen.getByLabelText("Tu pregunta"), {
      target: { value: "¿Algo más?" },
    });
    const send = screen.getByRole("button", { name: "Enviar pregunta" }) as HTMLButtonElement;
    expect(send.disabled).toBe(true);
    fireEvent.submit(send.closest("form") as HTMLFormElement);
    await new Promise((r) => setTimeout(r, 20));
    expect(calls.some((c) => c.method === "POST")).toBe(false);
  });

  it("test_s3t13_ac19_panel_open_by_default_does_not_show_the_closed_notice", async () => {
    installAccusationApi();
    render(<InterrogationPanel gameId={GAME_ID} suspects={SUSPECTS} />);
    fireEvent.click(screen.getByRole("button", { name: new RegExp(MARTIN.name) }));
    await screen.findByRole("list", { name: `Conversación con ${MARTIN.name}` });
    expect(screen.queryByText(/investigación está cerrada/i)).toBeNull();
    fireEvent.change(screen.getByLabelText("Tu pregunta"), {
      target: { value: "¿Algo más?" },
    });
    expect(
      (screen.getByRole("button", { name: "Enviar pregunta" }) as HTMLButtonElement).disabled,
    ).toBe(false);
  });
});

describe("solution protection before closing (S3-AC-17 UI side, S3-R-17)", () => {
  function expectNoSolutionInDom() {
    const text = document.body.textContent ?? "";
    const html = document.body.innerHTML;
    for (const secret of [
      SOLUTION.method,
      SOLUTION.motive,
      SOLUTION.theft_time,
      ...SOLUTION.timeline,
    ]) {
      expect(text).not.toContain(secret);
      expect(html).not.toContain(secret);
    }
    expect(text).not.toMatch(/Solución revelada|Cronología|Hora del robo|Puntuación:/);
    expect(screen.queryByRole("region", { name: RESULT_REGION })).toBeNull();
  }

  it("test_s3t13_ac17_open_game_dom_has_no_solution_data", async () => {
    const { calls } = await openApp({ inspected: [LOCATIONS[0].id] });
    expectNoSolutionInDom();
    expect(accusationGets(calls)).toHaveLength(0);
  });

  it("test_s3t13_ac17_open_accusation_form_dom_has_no_solution_data", async () => {
    const { calls } = await openApp({ inspected: ALL_LOCATION_IDS });
    openAccusation();
    await screen.findByRole("option", { name: MOTIVES[0].label });
    expectNoSolutionInDom();
    expect(accusationGets(calls)).toHaveLength(0);
    expect(accusationPosts(calls)).toHaveLength(0);
  });

  it("test_s3t13_ac17_motive_options_are_the_same_catalog_regardless_of_the_game", async () => {
    await openApp({ inspected: ALL_LOCATION_IDS });
    openAccusation();
    await screen.findByRole("option", { name: MOTIVES[0].label });
    const options = within(screen.getByLabelText("Motivo") as HTMLElement)
      .getAllByRole("option")
      .map((o) => (o as HTMLOptionElement).value)
      .filter((v) => v !== "");
    expect(options).toEqual(MOTIVES.map((m) => m.id));
  });

  it("test_s3t13_ac17_cancelling_the_form_does_not_load_the_result", async () => {
    const { calls } = await openApp({ inspected: ALL_LOCATION_IDS });
    openAccusation();
    await screen.findByRole("option", { name: MOTIVES[0].label });
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    await waitFor(() => {
      expect(screen.queryByRole("form", { name: "Acusación final" })).toBeNull();
    });
    expect(accusationOpen()).toBe(true);
    expect(accusationGets(calls)).toHaveLength(0);
    expectNoSolutionInDom();
  });
});
