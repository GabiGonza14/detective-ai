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
    const cards = locationCards(page);
    await expect(cards).toHaveCount(4);
    const boxes: Box[] = [];
    for (let i = 0; i < 4; i += 1) boxes.push(await box(cards.nth(i)));
    expect(clusters(boxes.map((b) => b.x), 1)).toHaveLength(1);
    expect(clusters(boxes.map((b) => b.y), 2)).toHaveLength(4);
    expect(await noHorizontalOverflow(page)).toBe(true);
  });
});

test.describe("counter and numbered evidence (fake provider)", () => {
  test("inspecting shows Evidencia 1 and the counter, and reload keeps both", async ({
    page,
  }) => {
    await createCase(page);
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
    await expect(
      page.getByText(`${String(inspected)} de 4 lugares inspeccionados`),
    ).toBeVisible();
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
