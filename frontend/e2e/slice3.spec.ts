import { expect, test } from "@playwright/test";
import type { Locator, Page } from "@playwright/test";

const VALID = "http://127.0.0.1:8765";

const GAME_URL =
  /\/games\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// Private keys that must never appear as keys of a pre-closure /api/ response.
const PRIVATE_KEYS = [
  "culprit",
  "method",
  "motive",
  "secret",
  "authorized_facts",
  "whereabouts",
  "seed",
  "timeline",
  "solution",
];

const INFERENCE_MESSAGE = "Hay una operación en curso. Espera a que termine.";
const VALIDATION_MESSAGE = "La acusación no es válida. Revisa los datos.";

interface ApiRecord {
  method: string;
  url: string;
  status: number;
  text: string;
}

interface Tracker {
  records: ApiRecord[];
  settle: () => Promise<void>;
}

interface CaseDto {
  title: string;
  suspects: { id: string; name: string; role: string }[];
  locations: { id: string; name: string; inspected: boolean }[];
}

interface ResultDto {
  verdict: string;
  score: number;
  culprit: { correct: boolean; points: number };
  motive: { correct: boolean; points: number };
  evidence: { points: number };
  accusation: { suspect_name: string; motive_label: string; reasoning: string };
  feedback: { source: "llm" | "fallback"; text: string; notice: string | null };
  solution: {
    culprit_name: string;
    method: string;
    motive: string;
    theft_time: string;
    timeline: string[];
  };
}

function trackApi(page: Page): Tracker {
  const records: ApiRecord[] = [];
  const pending: Promise<void>[] = [];
  page.on("response", (response) => {
    if (!new URL(response.url()).pathname.startsWith("/api/")) return;
    pending.push(
      response
        .text()
        .then((text) => {
          records.push({
            method: response.request().method(),
            url: response.url(),
            status: response.status(),
            text,
          });
        })
        .catch(() => undefined),
    );
  });
  return {
    records,
    settle: async () => {
      await Promise.all(pending);
    },
  };
}

function collectKeys(value: unknown, into: Set<string>): void {
  if (Array.isArray(value)) {
    for (const item of value) collectKeys(item, into);
  } else if (value !== null && typeof value === "object") {
    for (const [key, child] of Object.entries(value)) {
      into.add(key.toLowerCase());
      collectKeys(child, into);
    }
  }
}

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

function panel(page: Page): Locator {
  return page.getByRole("region", { name: "Interrogatorio" });
}

function form(page: Page): Locator {
  return page.getByRole("form", { name: "Acusación final" });
}

function resultRegion(page: Page): Locator {
  return page.getByRole("region", { name: "Resultado de la acusación", exact: true });
}

// Issue #57 (Noir V3): the game view shows one scene at a time, reached from the nav.
// A reload or a new tab opens an open case on "Oficina" and a closed one on "Resultados".
function sceneButton(page: Page, name: string): Locator {
  return page
    .getByRole("navigation", { name: "Escenas de la investigación", exact: true })
    .getByRole("button", { name, exact: true });
}

async function goToScene(page: Page, name: string): Promise<void> {
  const button = sceneButton(page, name);
  await button.click();
  await expect(button).toHaveAttribute("aria-current", "page");
}

// The old "Acusar" button is now the "Acusación" scene: enabled while the case is open.
function accuseButton(page: Page): Locator {
  return sceneButton(page, "Acusación");
}

function submitButton(page: Page): Locator {
  return form(page).getByRole("button", { name: "Presentar acusación" });
}

function inspectButtons(page: Page): Locator {
  return page.getByRole("button", { name: /^Inspeccionar / });
}

function evidenceCards(page: Page): Locator {
  return page.locator("ol.evidence-list > li");
}

async function createGame(
  page: Page,
  tracker: Tracker,
): Promise<{ gameUrl: string; caseDto: CaseDto }> {
  await page.goto(`${VALID}/`);
  await page.getByRole("button", { name: /Fácil/ }).click();
  await expect(page).toHaveURL(GAME_URL, { timeout: 30_000 });
  await goToScene(page, "Interrogatorio");
  await expect(panel(page)).toBeVisible();
  await tracker.settle();
  const matches = tracker.records.filter(
    (r) => r.method === "GET" && GAME_URL.test(new URL(r.url).pathname),
  );
  expect(matches.length).toBeGreaterThan(0);
  const caseDto = JSON.parse(matches[matches.length - 1].text) as CaseDto;
  expect(caseDto.suspects).toHaveLength(3);
  return { gameUrl: page.url(), caseDto };
}

async function inspectNext(page: Page): Promise<void> {
  await goToScene(page, "Lugares");
  const counter = page.getByText(/^\d+ de \d+ lugares inspeccionados$/);
  const [done, total] = (await counter.innerText()).match(/\d+/g)?.map(Number) ?? [0, 0];
  expect(done, "there must be a location left to inspect").toBeLessThan(total);
  await inspectButtons(page).first().click();
  await expect(counter).toHaveText(`${done + 1} de ${total} lugares inspeccionados`);
}

// Inspects locations one by one until at least `min` pieces of evidence are shown.
async function discoverEvidence(page: Page, min = 1): Promise<void> {
  await goToScene(page, "Evidencias");
  while ((await evidenceCards(page).count()) < min) {
    await inspectNext(page);
    await goToScene(page, "Evidencias");
  }
  expect(await evidenceCards(page).count()).toBeGreaterThanOrEqual(min);
}

async function openAccusation(page: Page): Promise<void> {
  await goToScene(page, "Acusación");
  await expect(form(page)).toBeVisible();
  // The motive catalog is loaded once the select has more than the placeholder.
  await expect
    .poll(async () => form(page).getByRole("combobox", { name: "Motivo" }).locator("option").count())
    .toBeGreaterThan(1);
}

interface FilledForm {
  suspectName: string;
  reasoning: string;
}

async function fillAccusation(
  page: Page,
  reasoning = "Las evidencias señalan a este sospechoso por su acceso y su motivo.",
): Promise<FilledForm> {
  const f = form(page);
  const radio = f.getByRole("group", { name: "Culpable" }).getByRole("radio").first();
  await radio.check();
  const suspectName = (await radio.locator("xpath=ancestor::label").innerText()).trim();
  await f.getByRole("combobox", { name: "Motivo" }).selectOption({ index: 1 });
  await f
    .getByRole("group", { name: /^Evidencias que sustentan/ })
    .getByRole("checkbox")
    .first()
    .check();
  await f.getByLabel("Tu razonamiento").fill(reasoning);
  await expect(submitButton(page)).toBeDisabled();
  await f.getByRole("checkbox", { name: /irreversible/ }).check();
  await expect(submitButton(page)).toBeEnabled();
  return { suspectName, reasoning };
}

async function submitAccusation(page: Page): Promise<ResultDto> {
  const responsePromise = page.waitForResponse(
    (r) => r.request().method() === "POST" && r.url().endsWith("/accusation"),
  );
  await submitButton(page).click();
  const response = await responsePromise;
  expect(response.ok(), `accusation status ${response.status()}`).toBe(true);
  const result = (await response.json()) as ResultDto;
  await expect(resultRegion(page)).toBeVisible();
  return result;
}

async function expectResultShown(page: Page, result: ResultDto): Promise<void> {
  const region = resultRegion(page);
  await expect(region.getByRole("heading", { level: 4, name: result.verdict, exact: true })).toBeVisible();
  // Own score line only: a direct child of the result. The feedback text may
  // repeat "Puntuación: N/100" inside its nested region, which is excluded here.
  await expect(region.locator(":scope > p").filter({ hasText: /^Puntuación:/ })).toHaveText(
    `Puntuación: ${result.score}/100`,
  );

  const label = (ok: boolean) => (ok ? "correcto" : "incorrecto");
  const breakdown = region.getByRole("region", { name: "Desglose", exact: true });
  await expect(breakdown).toContainText(
    `Culpable: ${label(result.culprit.correct)} (${result.culprit.points} puntos)`,
  );
  await expect(breakdown).toContainText(
    `Motivo: ${label(result.motive.correct)} (${result.motive.points} puntos)`,
  );
  await expect(breakdown).toContainText(`Evidencias: ${result.evidence.points} puntos`);

  // Feedback is checked without fixing its origin (llm or fallback).
  const feedback = region.getByRole("region", { name: "Retroalimentación", exact: true });
  expect(result.feedback.text.trim()).not.toBe("");
  await expect(feedback).toContainText(result.feedback.text);
  if (result.feedback.source === "fallback" && result.feedback.notice !== null) {
    await expect(feedback.getByRole("note")).toHaveText(result.feedback.notice);
  } else {
    await expect(feedback.getByRole("note")).toHaveCount(0);
  }

  const solution = region.getByRole("region", { name: "Solución revelada", exact: true });
  await expect(solution).toContainText(`Culpable: ${result.solution.culprit_name}`);
  await expect(solution).toContainText(`Método: ${result.solution.method}`);
  await expect(solution).toContainText(`Motivo: ${result.solution.motive}`);
  await expect(solution).toContainText(`Hora del robo: ${result.solution.theft_time}`);
  const timeline = solution.getByRole("list", { name: "Cronología" });
  await expect(timeline.getByRole("listitem")).toHaveCount(result.solution.timeline.length);
  for (const line of result.solution.timeline) {
    await expect(timeline).toContainText(line);
  }
}

async function expectClosedMode(page: Page, previousQuestion: string, name: string): Promise<void> {
  await goToScene(page, "Interrogatorio");
  await expect(
    page.getByText("La investigación está cerrada: ya no se pueden enviar mensajes."),
  ).toBeVisible();

  // Previous conversation still readable; sending is disabled.
  const button = panel(page).getByRole("button", {
    name: new RegExp(`^${escapeRegExp(name)}`),
  });
  await button.click();
  await expect(panel(page).getByText("Cargando la conversación…")).toHaveCount(0);
  await expect(page.getByRole("list", { name: `Conversación con ${name}` })).toContainText(
    previousQuestion,
  );
  await panel(page).getByLabel("Tu pregunta").fill("Una pregunta tardía");
  await expect(panel(page).getByRole("button", { name: "Enviar pregunta" })).toBeDisabled();

  // Inspection is disabled for every location not yet inspected.
  await goToScene(page, "Lugares");
  await expect(
    page.getByText("La investigación está cerrada: ya no se pueden inspeccionar lugares."),
  ).toBeVisible();
  const pending = inspectButtons(page);
  expect(await pending.count(), "a location must remain uninspected").toBeGreaterThan(0);
  for (const b of await pending.all()) {
    await expect(b).toBeDisabled();
  }

  // Case file and evidence remain visible; no new accusation is offered.
  await goToScene(page, "Expediente");
  await expect(page.getByRole("heading", { name: "Víctima" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Objeto robado" })).toBeVisible();
  await expect(page.getByRole("heading", { name: "Sospechosos" })).toBeVisible();
  await goToScene(page, "Evidencias");
  await expect(page.getByRole("heading", { name: "Evidencias descubiertas" })).toBeVisible();
  expect(await evidenceCards(page).count()).toBeGreaterThan(0);
  await expect(accuseButton(page)).toBeDisabled();
  await expect(form(page)).toHaveCount(0);
}

async function askOne(page: Page, name: string, question: string): Promise<void> {
  await goToScene(page, "Interrogatorio");
  await panel(page)
    .getByRole("button", { name: new RegExp(`^${escapeRegExp(name)}`) })
    .click();
  await expect(panel(page).getByText("Cargando la conversación…")).toHaveCount(0);
  await expect(panel(page).getByLabel("Tu pregunta")).toBeEnabled();
  const turn = page.waitForResponse(
    (r) => r.request().method() === "POST" && r.url().endsWith("/messages"),
  );
  await panel(page).getByLabel("Tu pregunta").fill(question);
  await panel(page).getByRole("button", { name: "Enviar pregunta" }).click();
  expect((await turn).status()).toBe(201);
  await expect(page.getByRole("list", { name: `Conversación con ${name}` })).toContainText(question);
}

async function fitsHorizontally(page: Page): Promise<boolean> {
  return page.evaluate(
    () => document.documentElement.scrollWidth <= document.documentElement.clientWidth,
  );
}

test.describe("slice 3 accusation and evaluation end to end (fake provider)", () => {
  test("full flow: accuse and see verdict, score, breakdown, feedback and revealed solution (AC-1, AC-3)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    await createGame(page, tracker);
    await discoverEvidence(page, 1);
    await expect(accuseButton(page)).toBeEnabled();
    await expect(resultRegion(page)).toHaveCount(0);

    await openAccusation(page);
    const filled = await fillAccusation(page);
    const result = await submitAccusation(page);

    expect(result.accusation.reasoning).toBe(filled.reasoning);
    expect(result.accusation.suspect_name).toBe(filled.suspectName);
    expect(result.score).toBeGreaterThanOrEqual(0);
    expect(result.score).toBeLessThanOrEqual(100);
    await expectResultShown(page, result);

    // The formulation is shown back to the player and the form is gone for good.
    await expect(resultRegion(page)).toContainText(
      `Acusaste a ${result.accusation.suspect_name} por: ${result.accusation.motive_label}`,
    );
    await expect(resultRegion(page)).toContainText(filled.reasoning);
    await expect(form(page)).toHaveCount(0);
    await expect(accuseButton(page)).toBeDisabled();
    await expect(sceneButton(page, "Resultados")).toHaveAttribute("aria-current", "page");
    await tracker.settle();
  });

  test("without discovered evidence the notice is shown and submission stays disabled", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    await createGame(page, tracker);
    expect(await evidenceCards(page).count()).toBe(0);

    await openAccusation(page);
    await expect(
      form(page).getByText(/Todavía no has descubierto evidencias\. Inspecciona lugares/),
    ).toBeVisible();

    const f = form(page);
    await f.getByRole("group", { name: "Culpable" }).getByRole("radio").first().check();
    await f.getByRole("combobox", { name: "Motivo" }).selectOption({ index: 1 });
    await f.getByLabel("Tu razonamiento").fill("Sin evidencias no debería poder enviarse.");
    await f.getByRole("checkbox", { name: /irreversible/ }).check();
    await expect(submitButton(page)).toBeDisabled();

    // No accusation request was made.
    await tracker.settle();
    expect(tracker.records.filter((r) => r.method === "POST" && r.url.endsWith("/accusation"))).toHaveLength(0);
  });

  test("reload and direct URL show the same saved results (AC-29)", async ({ page, context }) => {
    const tracker = trackApi(page);
    const { gameUrl } = await createGame(page, tracker);
    await discoverEvidence(page, 1);
    await openAccusation(page);
    await fillAccusation(page);
    const result = await submitAccusation(page);
    await expectResultShown(page, result);
    const before = await resultRegion(page).innerText();

    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    await expect(resultRegion(page)).toBeVisible();
    await expectResultShown(page, result);
    expect(await resultRegion(page).innerText()).toBe(before);

    const tab = await context.newPage();
    const second = trackApi(tab);
    await tab.goto(gameUrl);
    await expect(resultRegion(tab)).toBeVisible();
    await expectResultShown(tab, result);
    expect(await resultRegion(tab).innerText()).toBe(before);
    await expect(accuseButton(tab)).toBeDisabled();
    await expect(sceneButton(tab, "Resultados")).toHaveAttribute("aria-current", "page");

    await second.settle();
    const gets = second.records.filter(
      (r) => r.method === "GET" && r.url.endsWith("/accusation"),
    );
    expect(gets.length).toBeGreaterThan(0);
    expect(gets.every((r) => r.status === 200)).toBe(true);
  });

  test("closed mode: no messages, no inspection, but case file, evidence and conversations stay visible (AC-19)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    const { gameUrl, caseDto } = await createGame(page, tracker);
    const name = caseDto.suspects[0].name;
    const question = "Pregunta previa al cierre";
    await askOne(page, name, question);
    await discoverEvidence(page, 1);
    await openAccusation(page);
    await fillAccusation(page);
    await submitAccusation(page);

    await expectClosedMode(page, question, name);

    // The same holds after a reload (state rebuilt from the server).
    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    await expect(resultRegion(page)).toBeVisible();
    await expectClosedMode(page, question, name);
  });

  for (const scenario of [
    { status: 409, code: "INFERENCE_IN_PROGRESS", message: INFERENCE_MESSAGE },
    { status: 422, code: "VALIDATION_ERROR", message: VALIDATION_MESSAGE },
  ]) {
    test(`${scenario.status} ${scenario.code} shows the message and keeps what was written (AC-28)`, async ({
      page,
    }) => {
      const tracker = trackApi(page);
      await createGame(page, tracker);
      await discoverEvidence(page, 1);
      await openAccusation(page);
      const reasoning = "Razonamiento que debe conservarse tras el error.";
      const filled = await fillAccusation(page, reasoning);

      await page.route("**/api/games/*/accusation", async (route) => {
        if (route.request().method() !== "POST") {
          await route.fallback();
          return;
        }
        await route.fulfill({
          status: scenario.status,
          contentType: "application/json",
          body: JSON.stringify({ error: { code: scenario.code, message: scenario.message } }),
        });
      });
      await submitButton(page).click();

      const f = form(page);
      await expect(f.getByRole("alert")).toHaveText(scenario.message);
      await expect(f.getByLabel("Tu razonamiento")).toHaveValue(reasoning);
      await expect(
        f.getByRole("group", { name: "Culpable" }).getByRole("radio", { name: filled.suspectName }),
      ).toBeChecked();
      await expect(f.getByRole("checkbox", { name: /irreversible/ })).toBeChecked();
      await expect(submitButton(page)).toBeEnabled();
      await expect(resultRegion(page)).toHaveCount(0);

      // Retry once the failure is gone: the alert clears and the result appears.
      await page.unroute("**/api/games/*/accusation");
      const result = await submitAccusation(page);
      await expectResultShown(page, result);
      await expect(page.getByRole("alert")).toHaveCount(0);
    });
  }

  test("while the accusation is pending there is a loading state and no resubmission (AC-28)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    await createGame(page, tracker);
    await discoverEvidence(page, 1);
    await openAccusation(page);
    await fillAccusation(page);

    let release: () => void = () => undefined;
    const gate = new Promise<void>((resolve) => {
      release = resolve;
    });
    let posts = 0;
    await page.route("**/api/games/*/accusation", async (route) => {
      if (route.request().method() !== "POST") {
        await route.fallback();
        return;
      }
      posts += 1;
      await gate;
      await route.continue();
    });

    await submitButton(page).click();
    await expect(form(page).getByText("Evaluando tu acusación…")).toBeVisible();
    await expect(submitButton(page)).toBeDisabled();
    release();
    await expect(resultRegion(page)).toBeVisible();
    expect(posts).toBe(1);
  });

  test("before closing, neither the DOM nor the captured API responses contain the solution (AC-17)", async ({
    page,
  }) => {
    const tracker = trackApi(page);
    const { caseDto } = await createGame(page, tracker);
    await askOne(page, caseDto.suspects[0].name, "Pregunta para generar tráfico");
    await discoverEvidence(page, 1);

    const bodyText = () => page.evaluate(() => document.body.textContent ?? "");

    // Snapshot 1: case file open, accusation form not opened yet.
    const domBeforeForm = await bodyText();
    await openAccusation(page);
    await fillAccusation(page);
    // Snapshot 2: form open. The motive catalog legitimately lists every motive
    // label, so the motive text is only checked in snapshot 1.
    const domWithForm = await bodyText();
    await tracker.settle();
    // GET /api/motives holds the full catalog by design: excluded.
    const captured = tracker.records.filter(
      (r) => new URL(r.url).pathname !== "/api/motives",
    );
    expect(captured.length).toBeGreaterThan(0);

    const result = await submitAccusation(page);
    const { method, motive, timeline } = result.solution;
    // Very short strings could match unrelated text by chance.
    const significant = (s: string) => s.trim().length >= 8;
    const solutionStrings = [method, motive, ...timeline].filter(significant);
    expect(solutionStrings.length, "solution must have checkable text").toBeGreaterThan(0);

    for (const text of solutionStrings) {
      expect(domBeforeForm, `DOM before form leaks "${text}"`).not.toContain(text);
      for (const record of captured) {
        expect(record.text, `${record.method} ${record.url} leaks "${text}"`).not.toContain(text);
      }
    }
    for (const text of [method, ...timeline].filter(significant)) {
      expect(domWithForm, `DOM with form leaks "${text}"`).not.toContain(text);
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

  test("mobile viewport: form and results do not scroll horizontally", async ({ browser }) => {
    const context = await browser.newContext({ viewport: { width: 375, height: 812 } });
    const page = await context.newPage();
    const tracker = trackApi(page);
    await createGame(page, tracker);
    await discoverEvidence(page, 1);
    await openAccusation(page);
    await fillAccusation(page);
    expect(await fitsHorizontally(page), "form overflows horizontally").toBe(true);

    const result = await submitAccusation(page);
    await expectResultShown(page, result);
    expect(await fitsHorizontally(page), "results overflow horizontally").toBe(true);
    await context.close();
  });
});
