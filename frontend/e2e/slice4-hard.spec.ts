import { expect, test } from "@playwright/test";
import type { Locator, Page } from "@playwright/test";
import {
  GAME_URL,
  VALID,
  accuse,
  accusationForm,
  askOne,
  discoverEvidence,
  escapeRegExp,
  goToScene,
  interrogation,
  sceneButton,
  trackApi,
} from "./helpers";
import type { CaseDto, Tracker } from "./helpers";

// S4-T18 (B4): Hard end to end with the fake provider (AC-15 B4, AC-19b, AC-20, AC-24c).

function hintsRegion(page: Page): Locator {
  return page.getByRole("region", { name: "Pistas", exact: true });
}

async function createHardGame(
  page: Page,
  tracker: Tracker,
): Promise<{ gameUrl: string; caseDto: CaseDto }> {
  await page.goto(`${VALID}/`);
  const hard = page.getByRole("button", { name: /^Difícil/ });
  await expect(hard).toBeEnabled();
  await hard.click();
  await expect(page).toHaveURL(GAME_URL, { timeout: 30_000 });
  await goToScene(page, "Interrogatorio");
  await expect(interrogation(page)).toBeVisible();
  await expect(hintsRegion(page).getByText("Cargando pistas…")).toHaveCount(0);
  await tracker.settle();
  const matches = tracker.records.filter(
    (r) => r.method === "GET" && GAME_URL.test(new URL(r.url).pathname),
  );
  expect(matches.length).toBeGreaterThan(0);
  const caseDto = JSON.parse(matches[matches.length - 1].text) as CaseDto & { level?: string };
  expect(caseDto.level).toBe("hard");
  return { gameUrl: page.url(), caseDto };
}

test.describe("slice 4 Hard level end to end (fake provider)", () => {
  test("selector: the three levels are available with a description and none is «Próximamente» (AC-15)", async ({
    page,
  }) => {
    await page.goto(`${VALID}/`);
    const hard = page.getByRole("button", { name: /^Difícil/ });
    await expect(page.getByRole("button", { name: /^Fácil/ })).toBeEnabled();
    await expect(page.getByRole("button", { name: /^Medio/ })).toBeEnabled();
    await expect(hard).toBeEnabled();
    await expect(hard).toContainText("Cinco sospechosos");
    await expect(hard).toContainText("sin pistas");
    await expect(page.getByText("Próximamente")).toHaveCount(0);
  });

  test("Difícil: five suspects, no hints and interrogation of an evasive-capable suspect (AC-19b, AC-24c)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    const { caseDto } = await createHardGame(page, tracker);

    await expect(page.getByText("Nivel: Difícil")).toBeVisible();
    expect(caseDto.suspects).toHaveLength(5);
    for (const suspect of caseDto.suspects) {
      await expect(
        interrogation(page).getByRole("button", {
          name: new RegExp(`^${escapeRegExp(suspect.name)}`),
        }),
      ).toHaveCount(1);
    }

    // Hints: the panel says there are none and offers no action.
    await goToScene(page, "Cuaderno y pistas");
    await expect(hintsRegion(page).getByText("Este nivel no tiene pistas")).toBeVisible();
    await expect(hintsRegion(page).getByRole("button", { name: /^Pedir pista/ })).toHaveCount(0);

    // Interrogation of the first and the last suspect.
    await askOne(page, caseDto.suspects[0].name, "¿Dónde estabas durante el robo?");
    await askOne(page, caseDto.suspects[4].name, "¿Qué viste esa noche?");
  });

  test("Difícil: the accusation form offers the five suspects and closes the game (AC-20)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    const { caseDto } = await createHardGame(page, tracker);
    await askOne(page, caseDto.suspects[2].name, "Cuéntame tu versión de los hechos.");
    await discoverEvidence(page, 1);

    await goToScene(page, "Acusación");
    const form = accusationForm(page);
    await expect(form).toBeVisible();
    await expect(form.getByRole("group", { name: "Culpable" }).getByRole("radio")).toHaveCount(5);
    await form.getByRole("button", { name: "Cancelar" }).click();
    await expect(form).toHaveCount(0);
    await expect(sceneButton(page, "Oficina")).toHaveAttribute("aria-current", "page");

    const result = await accuse(page);
    expect(result.score).toBeGreaterThanOrEqual(0);
    expect(result.score).toBeLessThanOrEqual(100);
    await expect(hintsRegion(page).getByRole("button", { name: /^Pedir pista/ })).toHaveCount(0);
  });
});
