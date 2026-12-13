import { expect, test } from "@playwright/test";
import type { Locator, Page } from "@playwright/test";
import {
  GAME_URL,
  PRIVATE_KEYS,
  VALID,
  accuse,
  askOne,
  collectKeys,
  discoverEvidence,
  escapeRegExp,
  goToScene,
  interrogation,
  resultRegion,
  trackApi,
  waitForPost,
} from "./helpers";
import type { CaseDto, Tracker } from "./helpers";

// S4-T13 (B3): Medium end to end with the fake provider (AC-15 B3, AC-19a, AC-20, AC-24a).

function hintsRegion(page: Page): Locator {
  return page.getByRole("region", { name: "Pistas", exact: true });
}

function notesRegion(page: Page): Locator {
  return page.getByRole("region", { name: "Notas", exact: true });
}

function hintButton(page: Page): Locator {
  return hintsRegion(page).getByRole("button", { name: /^Pedir pista/ });
}

function obtainedHints(page: Page): Locator {
  return hintsRegion(page).getByRole("list", { name: "Pistas obtenidas" }).getByRole("listitem");
}

async function createMediumGame(
  page: Page,
  tracker: Tracker,
): Promise<{ gameUrl: string; caseDto: CaseDto }> {
  await page.goto(`${VALID}/`);
  const medium = page.getByRole("button", { name: /^Medio/ });
  await expect(medium).toBeEnabled();
  await medium.click();
  await expect(page).toHaveURL(GAME_URL, { timeout: 30_000 });
  await goToScene(page, "Interrogatorio");
  await expect(interrogation(page)).toBeVisible();
  await expect(notesRegion(page).getByText("Cargando notas…")).toHaveCount(0);
  await expect(hintsRegion(page).getByText("Cargando pistas…")).toHaveCount(0);
  await tracker.settle();
  const matches = tracker.records.filter(
    (r) => r.method === "GET" && GAME_URL.test(new URL(r.url).pathname),
  );
  expect(matches.length).toBeGreaterThan(0);
  const caseDto = JSON.parse(matches[matches.length - 1].text) as CaseDto & { level?: string };
  expect(caseDto.level).toBe("medium");
  return { gameUrl: page.url(), caseDto };
}

test.describe("slice 4 Medium level end to end (fake provider)", () => {
  test("Medio: case file with four suspects and level, interrogation and the single hint (AC-19a, AC-24a)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    const { gameUrl, caseDto } = await createMediumGame(page, tracker);

    // Case file: level shown and four suspects, each one with an interrogation button.
    await expect(page.getByText("Nivel: Medio")).toBeVisible();
    expect(caseDto.suspects).toHaveLength(4);
    for (const suspect of caseDto.suspects) {
      await expect(
        interrogation(page).getByRole("button", {
          name: new RegExp(`^${escapeRegExp(suspect.name)}`),
        }),
      ).toHaveCount(1);
    }

    // Interrogation: the first and the fourth suspect answer.
    await askOne(page, caseDto.suspects[0].name, "¿Dónde estabas durante el robo?");
    await askOne(page, caseDto.suspects[3].name, "¿Qué viste esa noche?");

    // Hints: exactly one, then none remaining.
    await goToScene(page, "Cuaderno y pistas");
    await expect(hintButton(page)).toHaveText(/^Pedir pista \(1 restantes?\)$/);
    const created = waitForPost(page, "/hints");
    await hintButton(page).click();
    expect((await created).status()).toBe(201);
    await expect(obtainedHints(page)).toHaveCount(1);
    await expect(hintButton(page)).toHaveText(/^Pedir pista \(0 restantes?\)$/);
    await expect(hintButton(page)).toBeDisabled();

    // The hint and the empty counter survive a reload.
    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    await goToScene(page, "Interrogatorio");
    await expect(interrogation(page)).toBeVisible();
    await goToScene(page, "Cuaderno y pistas");
    await expect(hintsRegion(page).getByText("Cargando pistas…")).toHaveCount(0);
    await expect(obtainedHints(page)).toHaveCount(1);
    await expect(hintButton(page)).toHaveText(/^Pedir pista \(0 restantes?\)$/);
    await expect(hintButton(page)).toBeDisabled();
  });

  test("Medio: accusation closes the game; no solution in the DOM or the API before it (AC-20)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    const { gameUrl, caseDto } = await createMediumGame(page, tracker);
    await askOne(page, caseDto.suspects[1].name, "Cuéntame tu versión de los hechos.");
    await discoverEvidence(page, 1);

    await goToScene(page, "Cuaderno y pistas");
    const hinted = waitForPost(page, "/hints");
    await hintButton(page).click();
    expect((await hinted).status()).toBe(201);
    await expect(obtainedHints(page)).toHaveCount(1);

    // Reload so that the case, notes and hints are fetched again before closing.
    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    await goToScene(page, "Interrogatorio");
    await expect(interrogation(page)).toBeVisible();
    await expect(hintsRegion(page).getByText("Cargando pistas…")).toHaveCount(0);
    await expect(resultRegion(page)).toHaveCount(0);
    const domBefore = await page.evaluate(() => document.body.textContent ?? "");
    await tracker.settle();
    // GET /api/motives holds the full catalog by design: excluded.
    const captured = tracker.records.filter((r) => new URL(r.url).pathname !== "/api/motives");
    expect(captured.length).toBeGreaterThan(0);
    expect(captured.some((r) => r.url.endsWith("/hints"))).toBe(true);
    expect(captured.some((r) => r.url.endsWith("/messages"))).toBe(true);

    const result = await accuse(page);
    expect(result.score).toBeGreaterThanOrEqual(0);
    expect(result.score).toBeLessThanOrEqual(100);

    const { method, motive, timeline } = result.solution;
    const solutionStrings = [method, motive, ...timeline].filter((s) => s.trim().length >= 8);
    expect(solutionStrings.length, "solution must have checkable text").toBeGreaterThan(0);
    for (const text of solutionStrings) {
      expect(domBefore, `game DOM leaks "${text}"`).not.toContain(text);
      for (const record of captured) {
        expect(record.text, `${record.method} ${record.url} leaks "${text}"`).not.toContain(text);
      }
    }
    for (const record of captured) {
      const keys = new Set<string>();
      try {
        collectKeys(JSON.parse(record.text), keys);
      } catch {
        // Non-JSON body: nothing to inspect by key.
      }
      for (const key of PRIVATE_KEYS) {
        expect(keys.has(key), `key ${key} in ${record.method} ${record.url}`).toBe(false);
      }
    }

    // After the closing the view moves to "Resultados": one hint used, no more hint requests.
    const region = resultRegion(page);
    await expect(region.getByRole("region", { name: "Solución revelada", exact: true })).toBeVisible();
    await expect(region.locator(":scope > p").filter({ hasText: /^Pistas usadas:/ })).toHaveText(
      "Pistas usadas: 1",
    );
    await expect(hintButton(page)).toHaveCount(0);
  });
});
