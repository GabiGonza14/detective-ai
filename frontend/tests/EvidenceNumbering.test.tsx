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
  EVIDENCE_BY_LOCATION,
  GAME_ID,
  LOCATIONS,
  TITLE,
  installFakeApi,
} from "./helpers";
import type { FakeApiOptions } from "./helpers";
import { goToScene } from "./sceneHelpers";

beforeEach(() => {
  window.history.replaceState(null, "", `/games/${GAME_ID}`);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

async function openCaseFile(options: FakeApiOptions = {}): Promise<void> {
  installFakeApi(options);
  render(<App />);
  await screen.findByRole("heading", { level: 2, name: TITLE });
}

/** Inspects from the "Lugares" scene (the only place with inspect buttons). */
function inspect(index: number): void {
  goToScene("Lugares");
  fireEvent.click(
    screen.getByRole("button", { name: `Inspeccionar ${LOCATIONS[index].name}` }),
  );
}

function evidenceDescriptions(locationIndex: number): string[] {
  return EVIDENCE_BY_LOCATION[LOCATIONS[locationIndex].id].map(
    (e) => e.description,
  );
}

/** The ordered list that holds the discovered evidence. */
function evidenceItems(): HTMLElement[] {
  goToScene("Evidencias");
  const section = screen
    .getByRole("heading", { level: 3, name: "Evidencias descubiertas" })
    .closest("section");
  expect(section).not.toBeNull();
  const list = (section as HTMLElement).querySelector("ol");
  expect(list, "evidence must be rendered as an ordered list <ol>").not.toBeNull();
  return within(list as HTMLElement).getAllByRole("listitem");
}

describe("inspected locations counter (Issue #20, acceptance fixes)", () => {
  it("test_t11_counter_shows_zero_of_four_on_open", async () => {
    await openCaseFile();
    expect(screen.getByText("0 de 4 lugares inspeccionados")).toBeTruthy();
  });

  it("test_t11_counter_updates_after_each_inspection", async () => {
    await openCaseFile();
    inspect(0);
    await screen.findByText("1 de 4 lugares inspeccionados");
    expect(screen.queryByText("0 de 4 lugares inspeccionados")).toBeNull();
    inspect(1);
    await screen.findByText("2 de 4 lugares inspeccionados");
  });

  it("test_t11_counter_is_restored_on_reload", async () => {
    await openCaseFile({
      initiallyInspected: [LOCATIONS[1].id, LOCATIONS[0].id],
    });
    await screen.findByText("2 de 4 lugares inspeccionados");
  });
});

describe("numbered evidence in discovery order (Issue #20, acceptance fixes)", () => {
  it("test_t11_evidence_is_an_ordered_list_with_visible_numbered_labels", async () => {
    await openCaseFile();
    inspect(0);
    for (const description of evidenceDescriptions(0)) {
      await screen.findByText(description);
    }
    const items = evidenceItems();
    expect(items).toHaveLength(2);
    expect(items[0].textContent).toMatch(/Evidencia 1(?!\d)/);
    expect(items[0].textContent).toContain(evidenceDescriptions(0)[0]);
    expect(items[1].textContent).toMatch(/Evidencia 2(?!\d)/);
    expect(items[1].textContent).toContain(evidenceDescriptions(0)[1]);
  });

  it("test_t11_second_inspection_appends_at_the_end_with_next_number", async () => {
    await openCaseFile();
    // Inspect the second location first: its evidence must be number 1.
    inspect(1);
    await screen.findByText(evidenceDescriptions(1)[0]);
    inspect(0);
    for (const description of evidenceDescriptions(0)) {
      await screen.findByText(description);
    }
    const expected = [...evidenceDescriptions(1), ...evidenceDescriptions(0)];
    await waitFor(() => {
      expect(evidenceItems()).toHaveLength(expected.length);
    });
    const items = evidenceItems();
    expected.forEach((description, index) => {
      expect(items[index].textContent).toContain(description);
      expect(items[index].textContent).toMatch(
        new RegExp(`Evidencia ${String(index + 1)}(?!\\d)`),
      );
    });
  });

  it("test_t11_reload_keeps_discovery_order_numbering", async () => {
    await openCaseFile({
      initiallyInspected: [LOCATIONS[1].id, LOCATIONS[0].id],
    });
    const expected = [...evidenceDescriptions(1), ...evidenceDescriptions(0)];
    await waitFor(() => {
      expect(evidenceItems()).toHaveLength(expected.length);
    });
    const items = evidenceItems();
    expected.forEach((description, index) => {
      expect(items[index].textContent).toContain(description);
      expect(items[index].textContent).toMatch(
        new RegExp(`Evidencia ${String(index + 1)}(?!\\d)`),
      );
    });
  });

  it("test_t11_evidence_ids_never_appear_in_the_dom", async () => {
    await openCaseFile({
      initiallyInspected: [LOCATIONS[1].id, LOCATIONS[0].id],
    });
    await screen.findByText(/Evidencia 1(?!\d)/);
    const html = document.body.innerHTML.toLowerCase();
    const allEvidence = Object.values(EVIDENCE_BY_LOCATION).flat();
    expect(allEvidence.length).toBeGreaterThan(0);
    for (const evidence of allEvidence) {
      expect(html).not.toContain(evidence.id.toLowerCase());
    }
  });
});

describe("no pending-evidence count is revealed (Issue #20, acceptance fixes)", () => {
  it("test_t11_dom_has_no_pending_evidence_count_before_and_after_inspecting", async () => {
    await openCaseFile();
    const check = (): void => {
      const text = document.body.textContent;
      expect(text).not.toMatch(/pendientes?/i);
      expect(text).not.toMatch(/evidencias?\s+(restantes?|por descubrir|sin descubrir)/i);
      expect(text).not.toMatch(/\bde\s+[35]\s+evidencias?/i);
      expect(text).not.toMatch(/\bde\s+5\b/);
      expect(text).not.toMatch(/\bde\s+3\b/);
    };
    check();
    inspect(0);
    await screen.findByText("1 de 4 lugares inspeccionados");
    check();
    inspect(1);
    await screen.findByText("2 de 4 lugares inspeccionados");
    check();
  });
});
