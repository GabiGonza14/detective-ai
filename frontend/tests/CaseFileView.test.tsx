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
import {
  DISCOVERY_TIME,
  EVIDENCE_BY_LOCATION,
  GAME_ID,
  LOCATIONS,
  TITLE,
  installFakeApi,
} from "./helpers";
import type { FakeApiOptions } from "./helpers";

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
    for (const name of [
      "Víctima",
      "Objeto robado",
      "Sospechosos",
      "Lugares",
      "Evidencias descubiertas",
    ]) {
      expect(screen.getByRole("heading", { level: 3, name })).toBeTruthy();
    }
  });

  it("test_t11_ac13_shows_victim_and_stolen_item", async () => {
    await openCaseFile();
    expect(screen.getByText(/Elena Robles/)).toBeTruthy();
    expect(screen.getByText(/coleccionista/)).toBeTruthy();
    expect(
      screen.getByText(/Una mecenas que abrió su colección al público\./),
    ).toBeTruthy();
    expect(screen.getByText(/broche de esmeraldas/)).toBeTruthy();
    expect(screen.getByText(/Una joya antigua engarzada en plata vieja\./)).toBeTruthy();
  });

  it("test_t11_ac13_shows_suspects_with_name_role_and_description", async () => {
    await openCaseFile();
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
    expect(screen.getByText("Todavía no has descubierto evidencias.")).toBeTruthy();
    expect(screen.queryByText("Inspeccionado")).toBeNull();
    for (const location of LOCATIONS) {
      expect(isActiveButton(`Inspeccionar ${location.name}`)).toBe(true);
    }
  });

  it("test_t11_ac29_inspecting_a_location_shows_its_evidence_and_marks_it", async () => {
    const { calls } = await openCaseFile();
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
    await waitFor(() => {
      expect(screen.getAllByText("Inspeccionado")).toHaveLength(1);
    });
    await screen.findByText(EVIDENCE_BY_LOCATION[LOCATIONS[1].id][0].description);
    expect(isActiveButton(`Inspeccionar ${LOCATIONS[1].name}`)).toBe(false);
    expect(isActiveButton(`Inspeccionar ${LOCATIONS[0].name}`)).toBe(true);
  });
});
