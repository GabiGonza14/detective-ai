import { expect, test } from "@playwright/test";
import type { Locator, Page } from "@playwright/test";

const VALID = "http://127.0.0.1:8765";

const GAME_URL =
  /\/games\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

interface Box {
  x: number;
  y: number;
  width: number;
  height: number;
}

async function box(locator: Locator): Promise<Box> {
  const result = await locator.boundingBox();
  expect(result, "element must be rendered").not.toBeNull();
  return result as Box;
}

/** Groups values that differ by at most `tolerance` and returns one per group. */
function clusters(values: number[], tolerance: number): number[] {
  const sorted = [...values].sort((a, b) => a - b);
  const groups: number[] = [];
  for (const value of sorted) {
    if (groups.length === 0 || value - groups[groups.length - 1] > tolerance) {
      groups.push(value);
    }
  }
  return groups;
}

function spread(values: number[]): number {
  return Math.max(...values) - Math.min(...values);
}

async function createCase(page: Page): Promise<void> {
  await page.goto(`${VALID}/`);
  await page.getByRole("button", { name: /Fácil/ }).click();
  await expect(page).toHaveURL(GAME_URL, { timeout: 30_000 });
  await expect(page.getByRole("heading", { level: 2 })).toBeVisible();
}

// Issue #57 (Noir V3): the game view shows one scene at a time, reached from the nav.
const SCENE_NAV_NAME = "Escenas de la investigación";

const SCENES = [
  "Oficina",
  "Expediente",
  "Interrogatorio",
  "Lugares",
  "Evidencias",
  "Cuaderno y pistas",
  "Acusación",
  "Resultados",
] as const;

function sceneButton(page: Page, name: string): Locator {
  return page
    .getByRole("navigation", { name: SCENE_NAV_NAME, exact: true })
    .getByRole("button", { name, exact: true });
}

async function goToScene(page: Page, name: string): Promise<void> {
  const button = sceneButton(page, name);
  await button.click();
  await expect(button).toHaveAttribute("aria-current", "page");
}

/** Makes the longest scenes long: every location inspected and several notes saved. */
async function fillTheInvestigation(page: Page): Promise<void> {
  await goToScene(page, "Lugares");
  const inspectButtons = page.getByRole("button", { name: /^Inspeccionar / });
  const total = await inspectButtons.count();
  expect(total).toBeGreaterThan(0);
  for (let i = 0; i < total; i += 1) {
    // An inspected location loses its "Inspeccionar" button, so the first one is always pending.
    await inspectButtons.first().click();
    await expect(
      page.getByText(`${String(i + 1)} de ${String(total)} lugares inspeccionados`),
    ).toBeVisible();
  }
  await goToScene(page, "Cuaderno y pistas");
  const notes = page.getByRole("region", { name: "Notas", exact: true });
  for (let i = 1; i <= 3; i += 1) {
    const text = `Nota de maquetación número ${String(i)}`;
    await notes.getByLabel("Nueva nota").fill(text);
    await notes.getByRole("button", { name: "Añadir nota" }).click();
    await expect(notes.getByRole("list", { name: "Notas guardadas" })).toContainText(text);
  }
}

/** Names of the scenes whose nav button is enabled (every scene but "Resultados" in an open case). */
async function availableScenes(page: Page): Promise<string[]> {
  const available: string[] = [];
  for (const name of SCENES) {
    if (await sceneButton(page, name).isEnabled()) available.push(name);
  }
  return available;
}

function locationCards(page: Page): Locator {
  return page
    .getByRole("listitem")
    .filter({ has: page.getByRole("heading", { level: 4 }) });
}

function levelCards(page: Page): Locator {
  return page.getByRole("listitem").filter({
    has: page.getByRole("button", { name: /Fácil|Medio|Difícil/ }),
  });
}

async function noHorizontalOverflow(page: Page): Promise<boolean> {
  return page.evaluate(
    () =>
      document.documentElement.scrollWidth <=
      document.documentElement.clientWidth,
  );
}

test.describe("layout on desktop 1280x800", () => {
  test.use({ viewport: { width: 1280, height: 800 } });

  test("location cards form a 2x2 grid", async ({ page }) => {
    await createCase(page);
    await goToScene(page, "Lugares");
    const cards = locationCards(page);
    await expect(cards).toHaveCount(4);
    const boxes: Box[] = [];
    for (let i = 0; i < 4; i += 1) boxes.push(await box(cards.nth(i)));
    expect(clusters(boxes.map((b) => b.x), 2)).toHaveLength(2);
    expect(clusters(boxes.map((b) => b.y), 2)).toHaveLength(2);
  });

  test("inspect buttons are pinned to the bottom of equal-height rows", async ({
    page,
  }) => {
    await createCase(page);
    await goToScene(page, "Lugares");
    const cards = locationCards(page);
    await expect(cards).toHaveCount(4);
    const cardBoxes: Box[] = [];
    const buttonBoxes: Box[] = [];
    for (let i = 0; i < 4; i += 1) {
      cardBoxes.push(await box(cards.nth(i)));
      buttonBoxes.push(
        await box(cards.nth(i).getByRole("button", { name: /^Inspeccionar / })),
      );
    }
    const gaps = cardBoxes.map(
      (c, i) => c.y + c.height - (buttonBoxes[i].y + buttonBoxes[i].height),
    );
    // Same distance from the card's bottom edge in every card.
    expect(spread(gaps)).toBeLessThanOrEqual(2);
    // Pinned to the bottom: only padding and border remain below the button.
    for (const gap of gaps) expect(gap).toBeLessThanOrEqual(24);
    // Within a row, cards are equally tall and buttons end at the same height.
    for (const rowY of clusters(cardBoxes.map((b) => b.y), 2)) {
      const row = cardBoxes
        .map((c, i) => ({ c, b: buttonBoxes[i] }))
        .filter(({ c }) => Math.abs(c.y - rowY) <= 2);
      expect(row).toHaveLength(2);
      expect(spread(row.map(({ c }) => c.height))).toBeLessThanOrEqual(2);
      expect(spread(row.map(({ b }) => b.y + b.height))).toBeLessThanOrEqual(2);
    }
  });

  test("level selector cards have the same height", async ({ page }) => {
    await page.goto(`${VALID}/`);
    const cards = levelCards(page);
    await expect(cards).toHaveCount(3);
    const heights: number[] = [];
    const buttonHeights: number[] = [];
    for (let i = 0; i < 3; i += 1) {
      heights.push((await box(cards.nth(i))).height);
      buttonHeights.push((await box(cards.nth(i).getByRole("button"))).height);
    }
    expect(spread(heights)).toBeLessThanOrEqual(1);
    expect(spread(buttonHeights)).toBeLessThanOrEqual(1);
  });

  test("the page does not scroll vertically in any available scene (Issue #57)", async ({
    page,
  }) => {
    await createCase(page);
    await fillTheInvestigation(page);
    const scenes = await availableScenes(page);
    // An open case offers every scene except "Resultados".
    expect(scenes).toEqual(SCENES.filter((name) => name !== "Resultados"));
    for (const name of scenes) {
      await goToScene(page, name);
      const metrics = await page.evaluate(() => ({
        scrollHeight: document.documentElement.scrollHeight,
        clientHeight: document.documentElement.clientHeight,
      }));
      expect(
        metrics.scrollHeight,
        `scene ${name}: scrollHeight ${String(metrics.scrollHeight)} > clientHeight ${String(metrics.clientHeight)}`,
      ).toBeLessThanOrEqual(metrics.clientHeight);
    }
  });

  test("the room shows the portrait of the selected suspect without page scroll (Issue #59)", async ({
    page,
  }) => {
    await createCase(page);
    await goToScene(page, "Interrogatorio");
    const room = page.locator(".interrogation-room");
    await expect(room.locator(".suspect-portrait")).toHaveCount(0);
    await page
      .getByRole("region", { name: "Interrogatorio", exact: true })
      .locator("button.interrogation-suspect")
      .first()
      .click();
    const portrait = room.locator(".suspect-portrait");
    await expect(portrait).toHaveCount(1);
    await expect(portrait).toBeVisible();
    const size = await box(portrait);
    expect(size.width).toBeGreaterThan(40);
    expect(size.height).toBeGreaterThan(40);
    const metrics = await page.evaluate(() => ({
      scrollHeight: document.documentElement.scrollHeight,
      clientHeight: document.documentElement.clientHeight,
    }));
    expect(metrics.scrollHeight).toBeLessThanOrEqual(metrics.clientHeight);
  });

  test("Acusación with portraits does not scroll the page (Issue #61)", async ({ page }) => {
    await createCase(page);
    await goToScene(page, "Acusación");
    const group = page
      .getByRole("form", { name: "Acusación final" })
      .getByRole("group", { name: "Culpable" });
    await expect(group.locator(".suspect-portrait").first()).toBeVisible();
    const metrics = await page.evaluate(() => ({
      scrollHeight: document.documentElement.scrollHeight,
      clientHeight: document.documentElement.clientHeight,
    }));
    expect(metrics.scrollHeight).toBeLessThanOrEqual(metrics.clientHeight);
  });

  test("a scene taller than the viewport scrolls inside its own container (Issue #57)", async ({
    page,
  }) => {
    await createCase(page);
    await fillTheInvestigation(page);
    // "Acusación" is the tallest scene at 1280x800 (the form overflows the stage with margin).
    await goToScene(page, "Acusación");
    const submit = page
      .getByRole("form", { name: "Acusación final" })
      .getByRole("button", { name: "Presentar acusación" });
    await expect(submit).toBeAttached();
    // Guard against a vacuous pass: the stage must really overflow before scrolling.
    const stage = page.locator(".scene-stage");
    const overflow = await stage.evaluate((el) => ({
      scrollHeight: el.scrollHeight,
      clientHeight: el.clientHeight,
    }));
    expect(
      overflow.scrollHeight,
      `.scene-stage must overflow in "Acusación": scrollHeight ${String(overflow.scrollHeight)}, clientHeight ${String(overflow.clientHeight)}`,
    ).toBeGreaterThan(overflow.clientHeight);
    await submit.scrollIntoViewIfNeeded();
    await expect(submit).toBeInViewport();
    // The document itself never moved: the scene container did the scrolling.
    expect(await page.evaluate(() => window.scrollY)).toBe(0);
  });

  test("the case header and the scene nav stay in view while changing scenes (Issue #57)", async ({
    page,
  }) => {
    await createCase(page);
    await fillTheInvestigation(page);
    for (const name of ["Oficina", "Evidencias", "Cuaderno y pistas"]) {
      await goToScene(page, name);
      await expect(page.getByRole("heading", { level: 2 })).toBeInViewport();
      await expect(page.getByRole("button", { name: "Nueva investigación" })).toBeInViewport();
      await expect(sceneButton(page, name)).toBeInViewport();
    }
  });
});

test.describe("layout on mobile 375x812", () => {
  test.use({ viewport: { width: 375, height: 812 } });

  test("selector has no horizontal overflow", async ({ page }) => {
    await page.goto(`${VALID}/`);
    await expect(page.getByRole("button", { name: /Fácil/ })).toBeVisible();
    expect(await noHorizontalOverflow(page)).toBe(true);
  });

  test("location cards stack in one column without horizontal overflow", async ({
    page,
  }) => {
    await createCase(page);
    await goToScene(page, "Lugares");
    const cards = locationCards(page);
    await expect(cards).toHaveCount(4);
    const boxes: Box[] = [];
    for (let i = 0; i < 4; i += 1) boxes.push(await box(cards.nth(i)));
    expect(clusters(boxes.map((b) => b.x), 1)).toHaveLength(1);
    expect(clusters(boxes.map((b) => b.y), 2)).toHaveLength(4);
    expect(await noHorizontalOverflow(page)).toBe(true);
  });

  test("no scene overflows horizontally (Issue #57)", async ({ page }) => {
    await createCase(page);
    await fillTheInvestigation(page);
    for (const name of await availableScenes(page)) {
      await goToScene(page, name);
      expect(await noHorizontalOverflow(page), `scene ${name} overflows horizontally`).toBe(true);
    }
  });

  test("Expediente with portraits has no horizontal overflow (Issue #59)", async ({ page }) => {
    await createCase(page);
    await goToScene(page, "Expediente");
    await expect(page.locator(".suspect-card .suspect-portrait").first()).toBeVisible();
    expect(await noHorizontalOverflow(page)).toBe(true);
  });

  test("Acusación with portraits has no horizontal overflow (Issue #61)", async ({ page }) => {
    await createCase(page);
    await goToScene(page, "Acusación");
    await expect(page.locator(".accusation-option .suspect-portrait").first()).toBeVisible();
    expect(await noHorizontalOverflow(page)).toBe(true);
  });

  test("the scene nav stays reachable at the bottom as a bar (Issue #57)", async ({ page }) => {
    await createCase(page);
    const nav = page.getByRole("navigation", { name: SCENE_NAV_NAME, exact: true });
    await expect(nav).toBeInViewport();
    const navBox = await box(nav);
    const viewport = page.viewportSize();
    expect(viewport).not.toBeNull();
    // A bottom bar sits in the lower half of the screen and spans most of the width.
    expect(navBox.y).toBeGreaterThan((viewport?.height ?? 0) / 2);
    expect(navBox.width).toBeGreaterThanOrEqual((viewport?.width ?? 0) * 0.9);
    await goToScene(page, "Evidencias");
    await expect(nav).toBeInViewport();
  });
});

test.describe("counter and numbered evidence (fake provider)", () => {
  test("inspecting shows Evidencia 1 and the counter, and reload keeps both", async ({
    page,
  }) => {
    await createCase(page);
    await goToScene(page, "Lugares");
    await expect(page.getByText("0 de 4 lugares inspeccionados")).toBeVisible();

    const inspectButtons = page.getByRole("button", { name: /^Inspeccionar / });
    const label = page.getByText(/Evidencia 1(?!\d)/);
    let inspected = 0;
    // Inspect locations in order until the first evidence appears.
    while (inspected < 4 && (await label.count()) === 0) {
      await inspectButtons.first().click();
      inspected += 1;
      await expect(
        page.getByText(`${String(inspected)} de 4 lugares inspeccionados`),
      ).toBeVisible();
    }
    await goToScene(page, "Evidencias");
    await expect(label.first()).toBeVisible();
    expect(inspected).toBeGreaterThanOrEqual(1);

    const list = page.locator("ol").filter({ hasText: /Evidencia 1(?!\d)/ });
    const before = await list.locator("li").allInnerTexts();
    expect(before.length).toBeGreaterThanOrEqual(1);
    before.forEach((text, index) => {
      expect(text).toMatch(new RegExp(`Evidencia ${String(index + 1)}(?!\\d)`));
    });

    await page.reload();
    await expect(page.getByRole("heading", { level: 2 })).toBeVisible();
    await goToScene(page, "Lugares");
    await expect(
      page.getByText(`${String(inspected)} de 4 lugares inspeccionados`),
    ).toBeVisible();
    await goToScene(page, "Evidencias");
    await expect(label.first()).toBeVisible();
    const after = await page
      .locator("ol")
      .filter({ hasText: /Evidencia 1(?!\d)/ })
      .locator("li")
      .allInnerTexts();
    expect(after).toEqual(before);
  });

  test("a new fake game is labelled Caso por plantillas", async ({ page }) => {
    await createCase(page);
    await expect(page.locator("body")).toContainText("Caso por plantillas");
  });
});
