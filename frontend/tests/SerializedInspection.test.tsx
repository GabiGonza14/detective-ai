import {
  cleanup,
  fireEvent,
  render,
  screen,
  waitFor,
} from "@testing-library/react";
import { afterEach, beforeEach, describe, expect, it, vi } from "vitest";

import App from "../src/App";
import {
  GAME_ID,
  LOCATIONS,
  TITLE,
  deferred,
  errorResponse,
  installFakeApi,
  jsonResponse,
} from "./helpers";
import { goToScene } from "./sceneHelpers";

beforeEach(() => {
  window.history.replaceState(null, "", `/games/${GAME_ID}`);
});

afterEach(() => {
  cleanup();
  vi.unstubAllGlobals();
  window.history.replaceState(null, "", "/");
});

/**
 * Opens the case file with a fake API whose inspection POST stays pending
 * until the returned deferred is resolved.
 */
async function openWithPendingInspection(): Promise<{
  pending: ReturnType<typeof deferred<Response>>;
  inspectionCalls: () => number;
}> {
  const { fetchMock } = installFakeApi();
  const fallback = fetchMock.getMockImplementation();
  expect(fallback).toBeDefined();
  const pending = deferred<Response>();
  let inspections = 0;
  fetchMock.mockImplementation(
    async (input: RequestInfo | URL, init?: RequestInit) => {
      const url = typeof input === "string" ? input : input instanceof URL ? input.href : input.url;
      const isInspection =
        (init?.method ?? "GET").toUpperCase() === "POST" &&
        /\/locations\/[^/]+\/inspection$/.test(url);
      if (isInspection) {
        inspections += 1;
        return pending.promise;
      }
      return (fallback as (i: RequestInfo | URL, r?: RequestInit) => Promise<Response>)(
        input,
        init,
      );
    },
  );
  render(<App />);
  await screen.findByRole("heading", { level: 2, name: TITLE });
  goToScene("Lugares");
  return { pending, inspectionCalls: () => inspections };
}

function button(index: number): HTMLButtonElement {
  return screen.getByRole("button", {
    name: `Inspeccionar ${LOCATIONS[index].name}`,
  }) as HTMLButtonElement;
}

function othersAre(disabled: boolean): void {
  for (let i = 1; i < LOCATIONS.length; i += 1) {
    expect(button(i).disabled, `button ${String(i)}`).toBe(disabled);
  }
}

describe("serialized inspections (Issue #20, reviewer finding)", () => {
  it("test_issue20_all_inspect_buttons_disabled_while_one_is_in_flight_then_reenabled", async () => {
    const { pending, inspectionCalls } = await openWithPendingInspection();
    othersAre(false);

    fireEvent.click(button(0));

    await waitFor(() => {
      othersAre(true);
    });
    expect(button(0).disabled).toBe(true);

    // A click on a disabled button must not start a second inspection.
    fireEvent.click(button(1));
    expect(inspectionCalls()).toBe(1);

    pending.resolve(
      jsonResponse(200, { location_id: LOCATIONS[0].id, evidence: [] }),
    );

    await waitFor(() => {
      othersAre(false);
    });
  });

  it("test_issue20_all_inspect_buttons_reenabled_after_a_failed_inspection", async () => {
    const { pending } = await openWithPendingInspection();

    fireEvent.click(button(0));
    await waitFor(() => {
      othersAre(true);
    });

    pending.resolve(errorResponse(500, "INTERNAL_ERROR", "Error interno."));

    await waitFor(() => {
      othersAre(false);
    });
    // A failed inspection leaves the location available for another try.
    expect(button(0).disabled).toBe(false);
  });
});
