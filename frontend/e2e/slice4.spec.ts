import { expect, test } from "@playwright/test";
import type { Locator, Page } from "@playwright/test";
import {
  GAME_URL,
  PRIVATE_KEYS,
  VALID,
  accuse,
  askOne,
  collectKeys,
  conversationOf,
  discoverEvidence,
  evidenceCards,
  goToScene,
  inspectOne,
  inspectedCounter,
  interrogation,
  resultRegion,
  selectSuspect,
  trackApi,
  waitForGamesList,
  waitForPost,
} from "./helpers";
import type { CaseDto, Tracker } from "./helpers";

interface GameSummaryDto {
  game_id: string;
  title: string;
  closed: boolean;
  verdict: string | null;
  score: number | null;
  hints_used: number;
}

function notesRegion(page: Page): Locator {
  return page.getByRole("region", { name: "Notas", exact: true });
}

function hintsRegion(page: Page): Locator {
  return page.getByRole("region", { name: "Pistas", exact: true });
}

function hintButton(page: Page): Locator {
  return hintsRegion(page).getByRole("button", { name: /^Pedir pista/ });
}

function obtainedHints(page: Page): Locator {
  return hintsRegion(page).getByRole("list", { name: "Pistas obtenidas" }).getByRole("listitem");
}

function savedNotes(page: Page): Locator {
  return notesRegion(page).getByRole("list", { name: "Notas guardadas" });
}

async function createGame(
  page: Page,
  tracker: Tracker,
): Promise<{ gameUrl: string; gameId: string; caseDto: CaseDto }> {
  await page.goto(`${VALID}/`);
  await page.getByRole("button", { name: /^Fácil/ }).click();
  await expect(page).toHaveURL(GAME_URL, { timeout: 30_000 });
  await waitLoaded(page);
  await tracker.settle();
  const matches = tracker.records.filter(
    (r) => r.method === "GET" && GAME_URL.test(new URL(r.url).pathname),
  );
  expect(matches.length).toBeGreaterThan(0);
  const caseDto = JSON.parse(matches[matches.length - 1].text) as CaseDto;
  expect(caseDto.suspects).toHaveLength(3);
  const gameUrl = page.url();
  return { gameUrl, gameId: gameUrl.split("/").pop() ?? "", caseDto };
}

// Leaves the game on the "Cuaderno y pistas" scene (a reload always returns to "Oficina").
async function waitLoaded(page: Page): Promise<void> {
  await goToScene(page, "Interrogatorio");
  await expect(interrogation(page)).toBeVisible();
  await goToScene(page, "Cuaderno y pistas");
  await expect(notesRegion(page)).toBeVisible();
  await expect(notesRegion(page).getByText("Cargando notas…")).toHaveCount(0);
  await expect(hintsRegion(page).getByText("Cargando pistas…")).toHaveCount(0);
}

async function addNote(page: Page, text: string): Promise<void> {
  await goToScene(page, "Cuaderno y pistas");
  const created = waitForPost(page, "/notes");
  await notesRegion(page).getByLabel("Nueva nota").fill(text);
  await notesRegion(page).getByRole("button", { name: "Añadir nota" }).click();
  expect((await created).ok()).toBe(true);
  await expect(savedNotes(page)).toContainText(text);
}

async function askHint(page: Page): Promise<void> {
  await goToScene(page, "Cuaderno y pistas");
  const before = await obtainedHints(page).count();
  const created = waitForPost(page, "/hints");
  await hintButton(page).click();
  expect((await created).status()).toBe(201);
  await expect(obtainedHints(page)).toHaveCount(before + 1);
}

interface Progress {
  done: number;
  total: number;
  evidenceCount: number;
  suspectName: string;
  questions: string[];
  note: string;
  hintText: string;
}

// Builds a game with 1 inspection (at least 1 evidence), 2 turns, 1 note and 1 hint.
async function buildProgress(page: Page, tracker: Tracker): Promise<{
  gameUrl: string;
  gameId: string;
  caseDto: CaseDto;
  progress: Progress;
}> {
  const created = await createGame(page, tracker);
  const suspectName = created.caseDto.suspects[0].name;
  const questions = ["Primera pregunta de la sesión", "Segunda pregunta de la sesión"];
  const note = "Nota del detective: revisar las coartadas";

  const inspected = await inspectOne(page);
  await askOne(page, suspectName, questions[0]);
  await askOne(page, suspectName, questions[1]);
  await addNote(page, note);
  await expect(hintButton(page)).toHaveText("Pedir pista (3 restantes)");
  await askHint(page);
  await expect(hintButton(page)).toHaveText("Pedir pista (2 restantes)");
  const hintText = (await obtainedHints(page).first().innerText()).trim();
  expect(hintText).not.toBe("");

  return {
    ...created,
    progress: {
      done: inspected.done,
      total: inspected.total,
      evidenceCount: await evidenceCards(page).count(),
      suspectName,
      questions,
      note,
      hintText,
    },
  };
}

async function expectRestored(page: Page, p: Progress): Promise<void> {
  await waitLoaded(page);
  await goToScene(page, "Lugares");
  await expect(inspectedCounter(page)).toHaveText(
    `${p.done} de ${p.total} lugares inspeccionados`,
  );
  await goToScene(page, "Evidencias");
  await expect(evidenceCards(page)).toHaveCount(p.evidenceCount);
  await selectSuspect(page, p.suspectName);
  const conversation = conversationOf(page, p.suspectName);
  for (const q of p.questions) {
    await expect(conversation).toContainText(q);
  }
  await goToScene(page, "Cuaderno y pistas");
  await expect(savedNotes(page)).toContainText(p.note);
  await expect(obtainedHints(page)).toHaveCount(1);
  await expect(obtainedHints(page).first()).toHaveText(p.hintText);
  await expect(hintButton(page)).toHaveText("Pedir pista (2 restantes)");
}

// Row of the saved list for `gameId`, located by the order of GET /api/games.
async function openHomeAndFindRow(page: Page, gameId: string): Promise<{
  row: Locator;
  summary: GameSummaryDto;
}> {
  const listResponse = waitForGamesList(page);
  await page.getByRole("button", { name: "Nueva investigación" }).click();
  await expect(page).toHaveURL(`${VALID}/`);
  // The saved list lives on its own page, reached from the main menu.
  await page.getByRole("link", { name: /Archivo de casos/ }).click();
  await expect(page).toHaveURL(`${VALID}/archive`);
  const games = (await (await listResponse).json()) as GameSummaryDto[];
  const index = games.findIndex((g) => g.game_id === gameId);
  expect(index, "the game must appear in the saved list").toBeGreaterThanOrEqual(0);
  const list = page.getByRole("list", { name: "Investigaciones guardadas" });
  await expect(list).toBeVisible();
  return { row: list.getByRole("listitem").nth(index), summary: games[index] };
}

test.describe("slice 4 notes, hints, saved games and levels end to end (fake provider)", () => {
  test("restoration: reload and opening from the list restore everything (AC-10, AC-28)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    const { gameUrl, gameId, progress } = await buildProgress(page, tracker);
    await tracker.settle();
    const sizeBefore = tracker.records.length;

    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    await expectRestored(page, progress);

    // Back to the start: the open game is listed and opens with everything restored.
    const { row, summary } = await openHomeAndFindRow(page, gameId);
    expect(summary.closed).toBe(false);
    await expect(row).toContainText("Abierta");
    await expect(row).toContainText("Nivel: Fácil");
    await row.getByRole("button").click();
    await expect(page).toHaveURL(gameUrl);
    await expectRestored(page, progress);

    // Restoring never calls the AI: no generation, turn or hint was requested.
    await tracker.settle();
    const after = tracker.records.slice(sizeBefore);
    expect(after.length).toBeGreaterThan(0);
    expect(after.filter((r) => r.method === "POST")).toHaveLength(0);
  });

  test("persistence: inspection, turn, note and hint survive a reload each (AC-12)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    const { gameUrl, caseDto } = await createGame(page, tracker);
    const name = caseDto.suspects[1].name;

    // Inspection.
    const inspected = await inspectOne(page);
    const evidenceAfterInspect = await evidenceCards(page).count();
    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    await waitLoaded(page);
    await goToScene(page, "Lugares");
    await expect(inspectedCounter(page)).toHaveText(
      `${inspected.done} de ${inspected.total} lugares inspeccionados`,
    );
    await goToScene(page, "Evidencias");
    await expect(evidenceCards(page)).toHaveCount(evidenceAfterInspect);

    // Turn.
    const question = "Pregunta que debe persistir";
    await askOne(page, name, question);
    await page.reload();
    await waitLoaded(page);
    await selectSuspect(page, name);
    await expect(conversationOf(page, name)).toContainText(question);

    // Note.
    const note = "Nota que debe persistir";
    await addNote(page, note);
    await page.reload();
    await waitLoaded(page);
    await expect(savedNotes(page)).toContainText(note);

    // Hint.
    await askHint(page);
    const hintText = (await obtainedHints(page).first().innerText()).trim();
    await page.reload();
    await waitLoaded(page);
    await expect(obtainedHints(page)).toHaveCount(1);
    await expect(obtainedHints(page).first()).toHaveText(hintText);
    await expect(hintButton(page)).toHaveText("Pedir pista (2 restantes)");
  });

  test("hint limit: three distinct hints, then none remaining (AC-23)", async ({ page }) => {
    const tracker = trackApi(page);
    const { gameUrl } = await createGame(page, tracker);
    await expect(hintButton(page)).toHaveText("Pedir pista (3 restantes)");
    for (let i = 0; i < 3; i += 1) {
      await askHint(page);
    }
    await expect(hintButton(page)).toHaveText("Pedir pista (0 restantes)");
    await expect(hintButton(page)).toBeDisabled();
    const texts = await obtainedHints(page).allInnerTexts();
    expect(new Set(texts.map((t) => t.trim())).size).toBe(3);

    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    await waitLoaded(page);
    await expect(obtainedHints(page)).toHaveCount(3);
    await expect(hintButton(page)).toHaveText("Pedir pista (0 restantes)");
    await expect(hintButton(page)).toBeDisabled();
  });

  test("note error keeps what was written and shows the message (AC-33)", async ({ page }) => {
    const tracker = trackApi(page);
    await createGame(page, tracker);
    const text = "Texto que no debe perderse";
    await page.route("**/api/games/*/notes", async (route) => {
      if (route.request().method() !== "POST") {
        await route.fallback();
        return;
      }
      await route.fulfill({
        status: 422,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "VALIDATION_ERROR", message: "La nota no es válida." },
        }),
      });
    });
    await notesRegion(page).getByLabel("Nueva nota").fill(text);
    await notesRegion(page).getByRole("button", { name: "Añadir nota" }).click();
    await expect(notesRegion(page).getByRole("alert")).toHaveText("La nota no es válida.");
    await expect(notesRegion(page).getByLabel("Nueva nota")).toHaveValue(text);
    await expect(notesRegion(page).getByRole("button", { name: "Añadir nota" })).toBeEnabled();

    // Retry once the failure is gone.
    await page.unroute("**/api/games/*/notes");
    await notesRegion(page).getByRole("button", { name: "Añadir nota" }).click();
    await expect(savedNotes(page)).toContainText(text);
    await expect(notesRegion(page).getByRole("alert")).toHaveCount(0);
  });

  test("closed game: read-only notes and hints, result with hints used, list with verdict and score (AC-11, AC-12, AC-28)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    const { gameUrl, gameId, progress } = await buildProgress(page, tracker);
    await discoverEvidence(page, 1);
    const result = await accuse(page);
    expect(result.score).toBeGreaterThanOrEqual(0);

    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    // A closed game opens directly on the "Resultados" scene.
    await expect(resultRegion(page)).toBeVisible();
    await waitLoaded(page);

    // Notes: visible, without any editing control.
    await expect(savedNotes(page)).toContainText(progress.note);
    await expect(notesRegion(page).getByLabel("Nueva nota")).toHaveCount(0);
    await expect(notesRegion(page).getByRole("button", { name: "Añadir nota" })).toHaveCount(0);
    await expect(
      notesRegion(page).getByRole("button", { name: /^(Editar|Borrar)/ }),
    ).toHaveCount(0);

    // Hints: visible, without the request button.
    await expect(obtainedHints(page)).toHaveCount(1);
    await expect(obtainedHints(page).first()).toHaveText(progress.hintText);
    await expect(hintButton(page)).toHaveCount(0);

    // Result shows verdict, score and hints used.
    await goToScene(page, "Resultados");
    const region = resultRegion(page);
    await expect(region.getByRole("heading", { level: 4, name: result.verdict, exact: true })).toBeVisible();
    await expect(region.locator(":scope > p").filter({ hasText: /^Puntuación:/ })).toHaveText(
      `Puntuación: ${result.score}/100`,
    );
    await expect(region.locator(":scope > p").filter({ hasText: /^Pistas usadas:/ })).toHaveText(
      "Pistas usadas: 1",
    );
    await expect(region.getByRole("region", { name: "Solución revelada", exact: true })).toBeVisible();

    // The list shows the closed game with verdict, score and hints used.
    const { row, summary } = await openHomeAndFindRow(page, gameId);
    expect(summary.closed).toBe(true);
    await expect(row).toContainText("Cerrada");
    await expect(row).toContainText(`Veredicto: ${result.verdict}`);
    await expect(row).toContainText(`Puntuación: ${result.score}/100`);
    await expect(row).toContainText("Pistas usadas: 1");

    // Opening it from the list keeps it read-only with the result shown.
    await row.getByRole("button").click();
    await expect(page).toHaveURL(gameUrl);
    await expect(resultRegion(page)).toBeVisible();
    await waitLoaded(page);
    await expect(savedNotes(page)).toContainText(progress.note);
    await expect(notesRegion(page).getByLabel("Nueva nota")).toHaveCount(0);
    await expect(hintButton(page)).toHaveCount(0);
    await expect(obtainedHints(page)).toHaveCount(1);
  });

  test("level selector: Fácil, Medio and Difícil available with description, none coming soon (AC-15)", async ({
    page,
  }) => {
    await page.goto(`${VALID}/`);
    const easy = page.getByRole("button", { name: /^Fácil/ });
    const medium = page.getByRole("button", { name: /^Medio/ });
    const hard = page.getByRole("button", { name: /^Difícil/ });

    await expect(easy).toBeEnabled();
    await expect(easy).toContainText("hasta 3 pistas");
    await expect(easy).not.toContainText("Próximamente");

    await expect(medium).toBeEnabled();
    await expect(medium).toContainText("Cuatro sospechosos");
    await expect(medium).toContainText("1 pista");
    await expect(medium).not.toContainText("Próximamente");

    await expect(hard).toBeEnabled();
    await expect(hard).toContainText("Cinco sospechosos");
    await expect(hard).toContainText("sin pistas");
    await expect(hard).not.toContainText("Próximamente");
    await expect(page.getByText("Próximamente")).toHaveCount(0);

    // The chosen level is shown in the case file.
    await easy.click();
    await expect(page).toHaveURL(GAME_URL, { timeout: 30_000 });
    await expect(page.getByText("Nivel: Fácil")).toBeVisible();
  });

  test("before closing, neither the DOM nor the API responses contain the solution (AC-10, AC-33)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    const { gameUrl } = await buildProgress(page, tracker);
    await discoverEvidence(page, 1);

    // Reload so that notes, hints and the list are fetched again.
    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    await waitLoaded(page);
    const listResponse = waitForGamesList(page);
    await page.getByRole("button", { name: "Nueva investigación" }).click();
    await listResponse;
    await page.getByRole("link", { name: /Archivo de casos/ }).click();
    await expect(page.getByRole("list", { name: "Investigaciones guardadas" })).toBeVisible();
    const domHome = await page.evaluate(() => document.body.textContent ?? "");
    await page.goto(gameUrl);
    await waitLoaded(page);
    const domGame = await page.evaluate(() => document.body.textContent ?? "");

    await tracker.settle();
    // GET /api/motives holds the full catalog by design: excluded.
    const captured = tracker.records.filter((r) => new URL(r.url).pathname !== "/api/motives");
    expect(captured.length).toBeGreaterThan(0);
    expect(captured.some((r) => r.url.endsWith("/notes"))).toBe(true);
    expect(captured.some((r) => r.url.endsWith("/hints"))).toBe(true);
    expect(captured.some((r) => new URL(r.url).pathname === "/api/games")).toBe(true);

    const result = await accuse(page);
    const { method, motive, timeline } = result.solution;
    const significant = (s: string) => s.trim().length >= 8;
    const solutionStrings = [method, motive, ...timeline].filter(significant);
    expect(solutionStrings.length, "solution must have checkable text").toBeGreaterThan(0);

    for (const text of solutionStrings) {
      expect(domGame, `game DOM leaks "${text}"`).not.toContain(text);
      expect(domHome, `home DOM leaks "${text}"`).not.toContain(text);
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
  });
});
