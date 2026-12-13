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
import SuspectPortrait from "../src/components/SuspectPortrait";
import {
  ALL_LOCATION_IDS,
  LUCIA,
  MARTIN,
  SUSPECTS,
  installAccusationApi,
} from "./accusationHelpers";
import {
  DISCOVERY_TIME,
  EVIDENCE_BY_LOCATION,
  GAME_ID,
  LOCATIONS,
  TITLE,
  installFakeApi,
} from "./helpers";
import type { FakeApiOptions } from "./helpers";
import {
  SCENE_NAMES,
  goToScene,
  sceneButton,
  sceneNav,
  visibleByText,
} from "./sceneHelpers";
import type { SceneName } from "./sceneHelpers";
import { callsTo, installSlice4Api } from "./slice4Helpers";

beforeEach(() => {
  window.history.replaceState(null, "", `/games/${GAME_ID}`);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

async function openCaseFile(options: FakeApiOptions = {}) {
  const api = installFakeApi(options);
  render(<App />);
  await screen.findByRole("heading", { level: 2, name: TITLE });
  return api;
}

function isActiveButton(name: string): boolean {
  const button = screen.queryByRole("button", { name });
  return button !== null && !(button as HTMLButtonElement).disabled;
}

describe("case file content (T11, AC-13, AC-33)", () => {
  it("test_t11_ac33_shows_title_and_discovery_time", async () => {
    await openCaseFile();
    expect(screen.getByText(/Hora del hallazgo/)).toBeTruthy();
    expect(screen.getByText(new RegExp(DISCOVERY_TIME))).toBeTruthy();
  });

  it("test_t11_ac13_shows_section_headings", async () => {
    await openCaseFile();
    const headingsByScene: [SceneName, string[]][] = [
      ["Expediente", ["Víctima", "Objeto robado", "Sospechosos"]],
      ["Lugares", ["Lugares"]],
      ["Evidencias", ["Evidencias descubiertas"]],
    ];
    for (const [scene, names] of headingsByScene) {
      goToScene(scene);
      for (const name of names) {
        expect(screen.getByRole("heading", { level: 3, name })).toBeTruthy();
      }
    }
  });

  it("test_t11_ac13_shows_victim_and_stolen_item", async () => {
    await openCaseFile();
    goToScene("Expediente");
    const victim = within(
      screen
        .getByRole("heading", { level: 3, name: "Víctima" })
        .closest("section") as HTMLElement,
    );
    expect(victim.getByText(/Elena Robles/)).toBeTruthy();
    expect(victim.getByText(/coleccionista/)).toBeTruthy();
    expect(
      victim.getByText(/Una mecenas que abrió su colección al público\./),
    ).toBeTruthy();
    const item = within(
      screen
        .getByRole("heading", { level: 3, name: "Objeto robado" })
        .closest("section") as HTMLElement,
    );
    expect(item.getByText(/broche de esmeraldas/)).toBeTruthy();
    expect(item.getByText(/Una joya antigua engarzada en plata vieja\./)).toBeTruthy();
  });

  it("test_t11_ac13_shows_suspects_with_name_role_and_description", async () => {
    await openCaseFile();
    goToScene("Expediente");
    const suspectsSection = screen
      .getByRole("heading", { level: 3, name: "Sospechosos" })
      .closest("section");
    expect(suspectsSection).not.toBeNull();
    const suspects = within(suspectsSection as HTMLElement);
    expect(suspects.getByText(/Lucía Ferrer/)).toBeTruthy();
    expect(suspects.getByText(/conservadora/)).toBeTruthy();
    expect(suspects.getByText(/Cuida la colección desde hace una década\./)).toBeTruthy();
    expect(suspects.getByText(/Martín Ibarra/)).toBeTruthy();
    expect(suspects.getByText(/vigilante/)).toBeTruthy();
    expect(suspects.getByText(/Hace la ronda nocturna de la galería\./)).toBeTruthy();
  });

  it("test_t11_ac13_case_file_has_no_alibi", async () => {
    await openCaseFile();
    expect(screen.queryByText(/coartada/i)).toBeNull();
    expect(document.body.innerHTML.toLowerCase()).not.toContain("alibi");
  });

  it("test_t11_ac34_locations_show_description_and_no_evidence_count", async () => {
    await openCaseFile();
    goToScene("Lugares");
    for (const location of LOCATIONS) {
      expect(screen.getAllByText(new RegExp(location.name)).length).toBeGreaterThan(0);
      expect(screen.getByText(location.description)).toBeTruthy();
    }
    expect(screen.queryByText(/\d+\s+evidencias?/i)).toBeNull();
    expect(document.body.innerHTML).not.toContain("evidence_count");
  });

  it("test_t11_ac33_no_theft_time_is_shown", async () => {
    await openCaseFile();
    expect(screen.queryByText(/hora del robo/i)).toBeNull();
    expect(document.body.innerHTML).not.toContain("theft_time");
  });
});

describe("origin label (T11, AC-23, Q-3)", () => {
  it("test_t11_origin_template_shows_caso_por_plantillas", async () => {
    await openCaseFile({ origin: "template" });
    expect(screen.getByText(/Caso por plantillas/)).toBeTruthy();
  });

  it("test_t11_origin_llm_does_not_show_caso_por_plantillas", async () => {
    await openCaseFile({ origin: "llm" });
    expect(screen.queryByText(/Caso por plantillas/)).toBeNull();
  });
});

describe("interrogation panel in the case file (S2-T10, S2-AC-1, S2-AC-36)", () => {
  it("test_s2t10_ac36_case_file_embeds_interrogation_panel_with_its_suspects", async () => {
    const { calls } = await openCaseFile();
    goToScene("Interrogatorio");
    const region = screen.getByRole("region", { name: "Interrogatorio" });
    expect(
      screen.getByRole("heading", { level: 3, name: "Interrogatorio" }),
    ).toBeTruthy();
    for (const name of [/Lucía Ferrer/, /Martín Ibarra/]) {
      const button = region.querySelector("button");
      expect(button).not.toBeNull();
      expect(
        Array.from(region.querySelectorAll("button")).some((b) =>
          name.test(b.textContent ?? ""),
        ),
      ).toBe(true);
    }
    expect(
      calls.some((c) => c.path.includes("/conversation")),
    ).toBe(false);
  });
});

describe("location inspection (T11, AC-29)", () => {
  it("test_t11_ac29_empty_evidence_message_before_inspecting", async () => {
    await openCaseFile();
    goToScene("Evidencias");
    expect(screen.getByText("Todavía no has descubierto evidencias.")).toBeTruthy();
    expect(screen.queryByText("Inspeccionado")).toBeNull();
    goToScene("Lugares");
    for (const location of LOCATIONS) {
      expect(isActiveButton(`Inspeccionar ${location.name}`)).toBe(true);
    }
  });

  it("test_t11_ac29_inspecting_a_location_shows_its_evidence_and_marks_it", async () => {
    const { calls } = await openCaseFile();
    goToScene("Lugares");
    const target = LOCATIONS[0];
    fireEvent.click(
      screen.getByRole("button", { name: `Inspeccionar ${target.name}` }),
    );
    for (const evidence of EVIDENCE_BY_LOCATION[target.id]) {
      await screen.findByText(evidence.description);
    }
    expect(screen.getAllByText("Inspeccionado")).toHaveLength(1);
    expect(isActiveButton(`Inspeccionar ${target.name}`)).toBe(false);
    expect(screen.queryByText("Todavía no has descubierto evidencias.")).toBeNull();
    expect(
      calls.some(
        (c) =>
          c.method === "POST" &&
          c.path ===
            `/api/games/${GAME_ID}/locations/${target.id}/inspection`,
      ),
    ).toBe(true);
    expect(isActiveButton(`Inspeccionar ${LOCATIONS[1].name}`)).toBe(true);
  });

  it("test_t11_ac29_evidence_of_other_locations_stays_hidden", async () => {
    await openCaseFile();
    goToScene("Lugares");
    fireEvent.click(
      screen.getByRole("button", { name: `Inspeccionar ${LOCATIONS[0].name}` }),
    );
    await screen.findByText(EVIDENCE_BY_LOCATION[LOCATIONS[0].id][0].description);
    expect(
      screen.queryByText(EVIDENCE_BY_LOCATION[LOCATIONS[1].id][0].description),
    ).toBeNull();
  });

  it("test_t11_ac15_reload_restores_inspected_locations_and_evidence", async () => {
    await openCaseFile({ initiallyInspected: [LOCATIONS[1].id] });
    goToScene("Lugares");
    await waitFor(() => {
      expect(screen.getAllByText("Inspeccionado")).toHaveLength(1);
    });
    await screen.findByText(EVIDENCE_BY_LOCATION[LOCATIONS[1].id][0].description);
    expect(isActiveButton(`Inspeccionar ${LOCATIONS[1].name}`)).toBe(false);
    expect(isActiveButton(`Inspeccionar ${LOCATIONS[0].name}`)).toBe(true);
  });
});

/*
 * Issue #57 (Noir V3): scene navigation of the game view.
 * Contract: nav "Escenas de la investigación" with 8 buttons; only the active
 * scene is visible, the others carry `hidden` (and stay mounted).
 */
const SCENE_MARKERS: Partial<Record<SceneName, () => HTMLElement | null>> = {
  Expediente: () => screen.queryByRole("heading", { level: 3, name: "Víctima" }),
  Interrogatorio: () => screen.queryByRole("region", { name: "Interrogatorio" }),
  Lugares: () => screen.queryByRole("heading", { level: 3, name: "Lugares" }),
  Evidencias: () =>
    screen.queryByRole("heading", { level: 3, name: "Evidencias descubiertas" }),
  "Cuaderno y pistas": () => screen.queryByRole("region", { name: "Notas" }),
};

function currentScenes(): SceneName[] {
  return SCENE_NAMES.filter(
    (name) => sceneButton(name).getAttribute("aria-current") === "page",
  );
}

async function openSlice4Case(options: Parameters<typeof installSlice4Api>[0] = {}) {
  const api = installSlice4Api(options);
  render(<App />);
  await screen.findByRole("heading", { level: 2, name: TITLE });
  return api;
}

describe("scene navigation (Issue #57)", () => {
  it("test_issue57_nav_has_the_8_buttons_with_exact_names_in_order", async () => {
    await openSlice4Case();
    const nav = sceneNav();
    const buttons = within(nav).getAllByRole("button");
    expect(buttons).toHaveLength(8);
    SCENE_NAMES.forEach((name, index) => {
      expect(within(nav).getByRole("button", { name })).toBe(buttons[index]);
      expect((buttons[index] as HTMLButtonElement).type).toBe("button");
    });
  });

  it("test_issue57_open_case_starts_in_oficina", async () => {
    await openSlice4Case();
    expect(currentScenes()).toEqual(["Oficina"]);
    expect(sceneButton("Oficina").getAttribute("aria-current")).toBe("page");
    for (const name of SCENE_NAMES.filter((n) => n !== "Oficina")) {
      expect(sceneButton(name).hasAttribute("aria-current"), name).toBe(false);
    }
    for (const marker of Object.values(SCENE_MARKERS)) {
      expect(marker?.() ?? null).toBeNull();
    }
  });

  it("test_issue57_clicking_a_scene_shows_only_that_scene_and_moves_aria_current", async () => {
    await openSlice4Case();
    const entries = Object.entries(SCENE_MARKERS) as [
      SceneName,
      () => HTMLElement | null,
    ][];
    for (const [scene, marker] of entries) {
      goToScene(scene);
      expect(currentScenes(), scene).toEqual([scene]);
      expect(marker(), `${scene} content must be visible`).not.toBeNull();
      for (const [other, otherMarker] of entries) {
        if (other !== scene) {
          expect(otherMarker(), `${other} must be hidden in ${scene}`).toBeNull();
        }
      }
    }
    goToScene("Oficina");
    expect(currentScenes()).toEqual(["Oficina"]);
    for (const [, marker] of entries) expect(marker()).toBeNull();
  });

  it("test_issue57_inactive_scenes_carry_hidden_and_stay_mounted", async () => {
    await openSlice4Case();
    const victim = (): HTMLElement =>
      screen.getByRole("heading", { level: 3, name: "Víctima", hidden: true });
    const interrogation = (): HTMLElement =>
      screen.getByRole("region", { name: "Interrogatorio", hidden: true });
    expect(victim().closest("[hidden]")).not.toBeNull();
    expect(interrogation().closest("[hidden]")).not.toBeNull();
    goToScene("Expediente");
    expect(victim().closest("[hidden]")).toBeNull();
    expect(interrogation().closest("[hidden]")).not.toBeNull();
    goToScene("Interrogatorio");
    expect(victim().closest("[hidden]")).not.toBeNull();
    expect(interrogation().closest("[hidden]")).toBeNull();
  });

  it("test_issue57_header_and_new_investigation_stay_available_in_every_scene", async () => {
    await openSlice4Case();
    for (const scene of ["Oficina", "Expediente", "Lugares", "Cuaderno y pistas"] as const) {
      goToScene(scene);
      expect(screen.getByRole("heading", { level: 2, name: TITLE }), scene).toBeTruthy();
      expect(screen.getByRole("button", { name: "Nueva investigación" }), scene).toBeTruthy();
    }
    goToScene("Interrogatorio");
    fireEvent.click(screen.getByRole("button", { name: "Nueva investigación" }));
    await screen.findByRole("button", { name: /Fácil/ });
    expect(window.location.pathname).toBe("/");
  });

  it("test_issue57_oficina_summary_does_not_reuse_the_locations_counter_wording", async () => {
    await openCaseFile();
    const counter =/^\d+ de \d+ lugares inspeccionados$/;
    // In the office nothing visible matches the counter of the Lugares scene.
    expect(visibleByText(counter)).toHaveLength(0);
    // The counter exists once in the document, inside the hidden Lugares scene.
    expect(screen.queryAllByText(counter)).toHaveLength(1);
    goToScene("Lugares");
    expect(visibleByText(counter)).toHaveLength(1);
    expect(visibleByText(counter)[0].textContent).toBe("0 de 4 lugares inspeccionados");
    goToScene("Oficina");
    expect(visibleByText(counter)).toHaveLength(0);
  });

  it("test_issue57_oficina_shows_the_summary_of_data_already_loaded", async () => {
    await openCaseFile({ initiallyInspected: [LOCATIONS[0].id] });
    await waitFor(() => {
      expect(visibleByText(/Evidencias:\s*2/).length).toBeGreaterThan(0);
    });
    expect(currentScenes()).toEqual(["Oficina"]);
    expect(visibleByText(/Elena Robles/).length).toBeGreaterThan(0);
    expect(visibleByText(/broche de esmeraldas/).length).toBeGreaterThan(0);
    expect(visibleByText(/Lugares inspeccionados:\s*1\s*\/\s*4/).length).toBeGreaterThan(0);
  });

  it("test_issue57_oficina_shortcuts_do_not_reuse_nav_names", async () => {
    await openCaseFile();
    const nav = sceneNav();
    const shortcuts = screen
      .getAllByRole("button")
      .filter((button) => !nav.contains(button))
      .map((button) => button.textContent?.trim() ?? "");
    for (const name of SCENE_NAMES) {
      expect(shortcuts, name).not.toContain(name);
    }
  });

  it("test_issue57_accusation_scene_shows_the_form_without_an_intermediate_button", async () => {
    installAccusationApi({ inspected: ALL_LOCATION_IDS });
    render(<App />);
    await screen.findByRole("heading", { level: 2, name: TITLE });
    expect(screen.queryByRole("button", { name: "Acusar" })).toBeNull();
    goToScene("Acusación");
    expect(await screen.findByRole("form", { name: "Acusación final" })).toBeTruthy();
    expect(currentScenes()).toEqual(["Acusación"]);
    expect(screen.queryByRole("button", { name: "Acusar" })).toBeNull();
  });

  it("test_issue57_cancelling_the_accusation_returns_to_oficina_and_resets_the_form", async () => {
    installAccusationApi({ inspected: ALL_LOCATION_IDS });
    render(<App />);
    await screen.findByRole("heading", { level: 2, name: TITLE });
    goToScene("Acusación");
    const reasoning = await screen.findByLabelText("Tu razonamiento");
    fireEvent.change(reasoning, { target: { value: "Borrador que se descarta" } });
    fireEvent.click(screen.getByRole("button", { name: "Cancelar" }));
    await waitFor(() => {
      expect(screen.queryByRole("form", { name: "Acusación final" })).toBeNull();
    });
    expect(currentScenes()).toEqual(["Oficina"]);
    expect(sceneButton("Acusación").disabled).toBe(false);
    goToScene("Acusación");
    expect(
      ((await screen.findByLabelText("Tu razonamiento")) as HTMLTextAreaElement).value,
    ).toBe("");
  });

  it("test_issue57_open_case_without_result_disables_only_resultados", async () => {
    await openSlice4Case();
    expect(sceneButton("Resultados").disabled).toBe(true);
    for (const name of SCENE_NAMES.filter((n) => n !== "Resultados")) {
      expect(sceneButton(name).disabled, name).toBe(false);
    }
  });

  it("test_issue57_closed_case_with_result_opens_in_resultados_and_disables_acusacion", async () => {
    installAccusationApi({ closed: true, inspected: ALL_LOCATION_IDS });
    render(<App />);
    const region = await screen.findByRole("region", {
      name: "Resultado de la acusación",
    });
    expect(region).toBeTruthy();
    expect(currentScenes()).toEqual(["Resultados"]);
    expect(sceneButton("Resultados").disabled).toBe(false);
    expect(sceneButton("Acusación").disabled).toBe(true);
    expect(sceneButton("Oficina").hasAttribute("aria-current")).toBe(false);
    // The rest of the investigation stays reachable and the result hides away.
    goToScene("Expediente");
    expect(screen.queryByRole("region", { name: "Resultado de la acusación" })).toBeNull();
    goToScene("Resultados");
    expect(
      screen.getByRole("region", { name: "Resultado de la acusación" }),
    ).toBeTruthy();
    expect(currentScenes()).toEqual(["Resultados"]);
  });
});

/*
 * Issue #59: SVG portraits of the suspects (decorative, generated from the name).
 * Expediente: one portrait per suspect card. Interrogatorio: the room shows the
 * portrait of the selected suspect only.
 */
function portraitMarkup(name: string): string {
  const holder = document.createElement("div");
  const { unmount } = render(<SuspectPortrait name={name} />, { container: holder });
  const html = holder.innerHTML;
  unmount();
  return html;
}

function roomPortraits(): Element[] {
  const room = document.querySelector(".interrogation-room");
  expect(room, ".interrogation-room must exist").not.toBeNull();
  return Array.from((room as Element).querySelectorAll(".suspect-portrait"));
}

/*
 * The accessible name of a suspect button is the name followed by the role; the
 * space inside the role span is trimmed by the name computation, so match
 * "name" + optional whitespace + "role" instead of a literal space.
 */
function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function suspectButtonName(name: string, role: string): RegExp {
  return new RegExp(`^${escapeRegExp(name)}\\s*${escapeRegExp(role)}$`);
}

function selectSuspect(name: string, role: string): void {
  const region = within(screen.getByRole("region", { name: "Interrogatorio" }));
  fireEvent.click(region.getByRole("button", { name: suspectButtonName(name, role) }));
}

describe("suspect portraits (Issue #59)", () => {
  it("test_issue59_expediente_each_suspect_card_has_its_portrait", async () => {
    await openSlice4Case();
    goToScene("Expediente");
    const cards = Array.from(document.querySelectorAll(".suspect-card"));
    expect(cards).toHaveLength(SUSPECTS.length);
    cards.forEach((card, index) => {
      const portraits = card.querySelectorAll("svg.suspect-portrait");
      expect(portraits, SUSPECTS[index].name).toHaveLength(1);
      expect(card.textContent).toContain(SUSPECTS[index].name);
      expect(portraits[0].outerHTML).toBe(portraitMarkup(SUSPECTS[index].name));
      expect(portraits[0].getAttribute("aria-hidden")).toBe("true");
    });
  });

  it("test_issue59_expediente_portraits_do_not_change_the_text_of_the_cards", async () => {
    await openSlice4Case();
    goToScene("Expediente");
    for (const [index, card] of Array.from(
      document.querySelectorAll(".suspect-card"),
    ).entries()) {
      expect(card.textContent).toContain(SUSPECTS[index].role);
      expect(card.textContent).toContain(SUSPECTS[index].description);
    }
  });

  it("test_issue59_interrogation_room_has_no_portrait_without_selection", async () => {
    await openSlice4Case();
    goToScene("Interrogatorio");
    expect(document.querySelectorAll(".interrogation-room")).toHaveLength(1);
    expect(roomPortraits()).toHaveLength(0);
  });

  it("test_issue59_interrogation_room_shows_only_the_selected_suspect_portrait", async () => {
    await openSlice4Case();
    goToScene("Interrogatorio");
    selectSuspect(LUCIA.name, LUCIA.role);
    await screen.findByRole("list", { name: `Conversación con ${LUCIA.name}` });
    const first = roomPortraits();
    expect(first).toHaveLength(1);
    // React may reuse the same <svg> node, so snapshot its markup before changing suspect.
    const firstMarkup = first[0].outerHTML;
    expect(firstMarkup).toBe(portraitMarkup(LUCIA.name));
    expect(first[0].getAttribute("aria-hidden")).toBe("true");

    selectSuspect(MARTIN.name, MARTIN.role);
    await screen.findByRole("list", { name: `Conversación con ${MARTIN.name}` });
    const second = roomPortraits();
    expect(second).toHaveLength(1);
    expect(second[0].outerHTML).toBe(portraitMarkup(MARTIN.name));
    expect(second[0].outerHTML).not.toBe(firstMarkup);
  });

  it("test_issue59_suspect_buttons_keep_their_accessible_names", async () => {
    await openSlice4Case();
    goToScene("Interrogatorio");
    const region = within(screen.getByRole("region", { name: "Interrogatorio" }));
    for (const suspect of SUSPECTS) {
      const button = region.getByRole("button", {
        name: suspectButtonName(suspect.name, suspect.role),
      });
      expect(button.querySelector(".suspect-portrait")).toBeNull();
      expect(button.textContent).toBe(`${suspect.name} ${suspect.role}`);
    }
    selectSuspect(LUCIA.name, LUCIA.role);
    await screen.findByRole("list", { name: `Conversación con ${LUCIA.name}` });
    for (const suspect of SUSPECTS) {
      expect(
        region.getByRole("button", {
          name: suspectButtonName(suspect.name, suspect.role),
        }),
      ).toBeTruthy();
    }
  });

  it("test_issue61_accusation_each_suspect_option_has_exactly_its_portrait", async () => {
    installAccusationApi({ inspected: ALL_LOCATION_IDS });
    render(<App />);
    await screen.findByRole("heading", { level: 2, name: TITLE });
    goToScene("Acusación");
    const form = await screen.findByRole("form", { name: "Acusación final" });
    const group = within(form).getByRole("group", { name: "Culpable" });
    for (const suspect of SUSPECTS) {
      const radio = within(group).getByRole("radio", { name: suspect.name });
      const option = radio.closest("label.accusation-option");
      expect(option, suspect.name).not.toBeNull();
      const portraits = (option as Element).querySelectorAll(".suspect-portrait");
      expect(portraits, suspect.name).toHaveLength(1);
      expect(portraits[0].outerHTML).toBe(portraitMarkup(suspect.name));
      expect(portraits[0].getAttribute("aria-hidden")).toBe("true");
    }
    expect(group.querySelectorAll(".suspect-portrait")).toHaveLength(SUSPECTS.length);
  });

  it("test_issue61_accusation_radio_names_are_unchanged_and_selection_still_works", async () => {
    installAccusationApi({ inspected: ALL_LOCATION_IDS });
    render(<App />);
    await screen.findByRole("heading", { level: 2, name: TITLE });
    goToScene("Acusación");
    const form = await screen.findByRole("form", { name: "Acusación final" });
    const group = within(form).getByRole("group", { name: "Culpable" });
    const radios = within(group).getAllByRole("radio");
    expect(radios.map((r) => r.closest("label")?.textContent?.trim())).toEqual(
      SUSPECTS.map((s) => s.name),
    );
    for (const suspect of SUSPECTS) {
      // Exact string match: the accessible name is the suspect name alone.
      expect(within(group).getByRole("radio", { name: suspect.name })).toBeTruthy();
    }
    fireEvent.click(within(group).getByRole("radio", { name: MARTIN.name }));
    expect(
      (within(group).getByRole("radio", { name: MARTIN.name }) as HTMLInputElement).checked,
    ).toBe(true);
    // Submission with the right suspect_id is covered by AccusationForm.test.tsx
    // (body.suspect_id === MARTIN.id).
  });

  it("test_issue61_portraits_stay_out_of_the_scene_nav", async () => {
    installAccusationApi({ inspected: ALL_LOCATION_IDS });
    render(<App />);
    await screen.findByRole("heading", { level: 2, name: TITLE });
    goToScene("Acusación");
    await screen.findByRole("form", { name: "Acusación final" });
    expect(sceneNav().querySelector(".suspect-portrait")).toBeNull();
  });
});

describe("scene state is preserved while navigating (Issue #57)", () => {
  it("test_issue57_note_draft_survives_leaving_and_returning_to_the_scene", async () => {
    await openSlice4Case();
    goToScene("Cuaderno y pistas");
    const box = await screen.findByRole("textbox", { name: "Nueva nota" });
    fireEvent.change(box, { target: { value: "Borrador sin guardar" } });
    goToScene("Expediente");
    expect(screen.queryByRole("textbox", { name: "Nueva nota" })).toBeNull();
    goToScene("Cuaderno y pistas");
    const again = screen.getByRole("textbox", { name: "Nueva nota" }) as HTMLTextAreaElement;
    expect(again.value).toBe("Borrador sin guardar");
  });

  it("test_issue57_loaded_conversation_survives_scene_changes_without_refetching", async () => {
    const { calls } = await openSlice4Case();
    goToScene("Interrogatorio");
    const region = within(screen.getByRole("region", { name: "Interrogatorio" }));
    fireEvent.click(region.getByRole("button", { name: new RegExp(LUCIA.name) }));
    await screen.findByRole("list", { name: `Conversación con ${LUCIA.name}` });
    const fetched = () =>
      calls.filter((c) => c.method === "GET" && c.path.endsWith("/conversation"));
    expect(fetched()).toHaveLength(1);

    goToScene("Lugares");
    goToScene("Interrogatorio");
    expect(
      screen.getByRole("list", { name: `Conversación con ${LUCIA.name}` }),
    ).toBeTruthy();
    expect(
      screen
        .getByRole("button", { name: new RegExp(LUCIA.name) })
        .getAttribute("aria-pressed"),
    ).toBe("true");
    expect(fetched()).toHaveLength(1);
  });

  it("test_issue57_notes_and_hints_are_fetched_once_across_scene_changes", async () => {
    const { calls } = await openSlice4Case();
    for (const scene of ["Cuaderno y pistas", "Expediente", "Cuaderno y pistas", "Oficina"] as const) {
      goToScene(scene);
    }
    await waitFor(() => {
      expect(callsTo(calls, "GET", "/notes")).toHaveLength(1);
    });
    expect(callsTo(calls, "GET", "/notes")).toHaveLength(1);
    expect(callsTo(calls, "GET", "/hints")).toHaveLength(1);
  });
});
