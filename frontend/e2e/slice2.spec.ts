import { expect, test } from "@playwright/test";
import type { Locator, Page } from "@playwright/test";

const VALID = "http://127.0.0.1:8765";

const GAME_URL =
  /\/games\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// Private keys that must never appear as keys of any /api/ response or in the HTML.
const PRIVATE_KEYS = [
  "culprit",
  "method",
  "motive",
  "secret",
  "authorized_facts",
  "whereabouts",
  "seed",
  "timeline",
];

const SUSPECT_UNAVAILABLE_MESSAGE =
  "El sospechoso no está disponible ahora. Inténtalo de nuevo.";
const REPLY_TIMEOUT_MESSAGE = "La respuesta tardó demasiado.";

interface ApiRecord {
  method: string;
  url: string;
  status: number;
  text: string;
}

interface CaseDto {
  title: string;
  suspects: { id: string; name: string; role: string }[];
}

interface TurnDto {
  index: number;
  player_message: string;
  suspect_reply: string;
  turns_remaining: number;
}

interface Exchange {
  question: string;
  reply: string;
}

function trackApi(page: Page): { records: ApiRecord[]; settle: () => Promise<void> } {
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

async function expectNoPrivateData(
  page: Page,
  tracker: { records: ApiRecord[]; settle: () => Promise<void> },
): Promise<void> {
  await tracker.settle();
  expect(tracker.records.length).toBeGreaterThan(0);
  for (const record of tracker.records) {
    const keys = new Set<string>();
    try {
      collectKeys(JSON.parse(record.text), keys);
    } catch {
      // Non-JSON body: nothing to inspect by key.
    }
    for (const key of PRIVATE_KEYS) {
      expect(keys.has(key), `${key} in ${record.url}`).toBe(false);
      expect(record.text, `quoted key ${key} in ${record.url}`).not.toMatch(
        new RegExp(`["']${key}["']\\s*:`, "i"),
      );
    }
  }
  const html = await page.content();
  for (const key of PRIVATE_KEYS) {
    expect(html, `quoted key ${key} in HTML`).not.toMatch(
      new RegExp(`["']${key}["']\\s*:`, "i"),
    );
  }
  expect(html.toLowerCase(), "seed in HTML").not.toContain("seed");
}

function lastJson<T>(records: ApiRecord[], predicate: (r: ApiRecord) => boolean): T {
  const matches = records.filter(predicate);
  expect(matches.length).toBeGreaterThan(0);
  return JSON.parse(matches[matches.length - 1].text) as T;
}

function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, "\\$&");
}

// Issue #57 (Noir V3): the game view shows one scene at a time, reached from the nav.
// A reload or a new tab always opens an open case on "Oficina".
async function goToScene(page: Page, name: string): Promise<void> {
  const button = page
    .getByRole("navigation", { name: "Escenas de la investigación", exact: true })
    .getByRole("button", { name, exact: true });
  await button.click();
  await expect(button).toHaveAttribute("aria-current", "page");
}

function panel(page: Page): Locator {
  return page.getByRole("region", { name: "Interrogatorio" });
}

function suspectButton(page: Page, name: string): Locator {
  return panel(page).getByRole("button", {
    name: new RegExp(`^${escapeRegExp(name)}`),
  });
}

function conversation(page: Page, name: string): Locator {
  return page.getByRole("list", { name: `Conversación con ${name}` });
}

async function remaining(page: Page): Promise<number> {
  const text = await panel(page).getByText(/^Preguntas restantes: \d+$/).innerText();
  return Number(text.replace(/\D+/g, ""));
}

async function createGame(page: Page): Promise<{ gameUrl: string; caseDto: CaseDto }> {
  const tracker = trackApi(page);
  await page.goto(`${VALID}/`);
  await page.getByRole("button", { name: /Fácil/ }).click();
  await expect(page).toHaveURL(GAME_URL, { timeout: 30_000 });
  await goToScene(page, "Interrogatorio");
  await expect(panel(page)).toBeVisible();
  await tracker.settle();
  const caseDto = lastJson<CaseDto>(
    tracker.records,
    (r) => r.method === "GET" && GAME_URL.test(new URL(r.url).pathname),
  );
  expect(caseDto.suspects).toHaveLength(3);
  return { gameUrl: page.url(), caseDto };
}

async function openSuspect(page: Page, name: string): Promise<void> {
  await suspectButton(page, name).click();
  await expect(suspectButton(page, name)).toHaveAttribute("aria-pressed", "true");
  await expectConversationLoaded(page, name);
  await expect(panel(page).getByLabel("Tu pregunta")).toBeEnabled();
}

// An empty <ol> has zero height, so Playwright reports it as hidden. Wait for the
// loading state to go away and for the list to be attached instead of visible.
async function expectConversationLoaded(page: Page, name: string): Promise<void> {
  await expect(panel(page).getByText("Cargando la conversación…")).toHaveCount(0);
  await expect(conversation(page, name)).toBeAttached();
}

async function ask(page: Page, name: string, question: string): Promise<Exchange> {
  const before = await remaining(page);
  const turnResponse = page.waitForResponse(
    (r) => r.request().method() === "POST" && r.url().endsWith("/messages"),
  );
  await panel(page).getByLabel("Tu pregunta").fill(question);
  await panel(page).getByRole("button", { name: "Enviar pregunta" }).click();
  const response = await turnResponse;
  expect(response.status()).toBe(201);
  const turn = (await response.json()) as TurnDto;
  expect(turn.player_message).toBe(question);
  expect(turn.suspect_reply.trim()).not.toBe("");

  const list = conversation(page, name);
  await expect(list).toContainText(question);
  await expect(list).toContainText(turn.suspect_reply);
  await expect(panel(page).getByText(`Preguntas restantes: ${before - 1}`)).toBeVisible();
  await expect(panel(page).getByLabel("Tu pregunta")).toHaveValue("");
  expect(turn.turns_remaining).toBe(before - 1);
  return { question, reply: turn.suspect_reply };
}

async function expectHistory(
  page: Page,
  name: string,
  exchanges: Exchange[],
): Promise<void> {
  const list = conversation(page, name);
  await expectConversationLoaded(page, name);
  await expect(list.getByRole("listitem")).toHaveCount(exchanges.length);
  for (const exchange of exchanges) {
    await expect(list).toContainText(exchange.question);
    await expect(list).toContainText(exchange.reply);
  }
}

test.describe("slice 2 interrogation end to end (fake provider)", () => {
  test("interrogates the 3 suspects, rebuilds histories on reload and direct access, keeps them separate", async ({
    page,
    context,
  }) => {
    const tracker = trackApi(page);
    const { gameUrl, caseDto } = await createGame(page);
    const names = caseDto.suspects.map((s) => s.name);
    expect(new Set(names).size).toBe(3);

    // One button per suspect, nothing loaded until one is chosen.
    await expect(panel(page).getByRole("button")).toHaveCount(3);
    await expect(panel(page).getByLabel("Tu pregunta")).toHaveCount(0);

    // Interrogate each suspect: answer visible, counter goes down.
    const history = new Map<string, Exchange[]>();
    for (const [i, name] of names.entries()) {
      await openSuspect(page, name);
      await expect(panel(page).getByText(/^Preguntas restantes: \d+$/)).toBeVisible();
      const first = await ask(page, name, `Pregunta uno al sospechoso ${i + 1}`);
      const second = await ask(page, name, `Pregunta dos al sospechoso ${i + 1}`);
      history.set(name, [first, second]);
      await expectHistory(page, name, [first, second]);
    }

    // Switching back and forth keeps every history separate.
    for (const name of [names[0], names[2], names[1], names[0]]) {
      await openSuspect(page, name);
      await expectHistory(page, name, history.get(name) ?? []);
      for (const other of names.filter((n) => n !== name)) {
        for (const exchange of history.get(other) ?? []) {
          await expect(conversation(page, name)).not.toContainText(exchange.question);
        }
      }
    }

    // Reload: histories are rebuilt from the server.
    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    await goToScene(page, "Interrogatorio");
    await expect(panel(page)).toBeVisible();
    for (const name of names) {
      await openSuspect(page, name);
      await expectHistory(page, name, history.get(name) ?? []);
      await expect(
        panel(page).getByText(`Preguntas restantes: ${(await remaining(page))}`),
      ).toBeVisible();
    }

    // Direct access by URL in a new tab.
    const tab = await context.newPage();
    const second = trackApi(tab);
    await tab.goto(gameUrl);
    await goToScene(tab, "Interrogatorio");
    await expect(panel(tab)).toBeVisible();
    for (const name of names) {
      await openSuspect(tab, name);
      await expectHistory(tab, name, history.get(name) ?? []);
    }

    await expectNoPrivateData(page, tracker);
    await expectNoPrivateData(tab, second);

    // The conversation GETs and the message POSTs were actually used.
    expect(
      tracker.records.filter((r) => r.method === "POST" && r.url.endsWith("/messages")),
    ).toHaveLength(6);
    expect(
      second.records.filter((r) => r.method === "GET" && r.url.endsWith("/conversation")),
    ).toHaveLength(3);
  });

  for (const scenario of [
    { status: 503, code: "SUSPECT_UNAVAILABLE", message: SUSPECT_UNAVAILABLE_MESSAGE },
    { status: 504, code: "REPLY_TIMEOUT", message: REPLY_TIMEOUT_MESSAGE },
  ]) {
    test(`${scenario.status} ${scenario.code} shows the backend message and keeps the typed text`, async ({
      page,
    }) => {
      const { caseDto } = await createGame(page);
      const name = caseDto.suspects[0].name;
      await openSuspect(page, name);
      const before = await remaining(page);

      await page.route("**/api/games/*/suspects/*/messages", async (route) => {
        if (route.request().method() !== "POST") {
          await route.fallback();
          return;
        }
        await route.fulfill({
          status: scenario.status,
          contentType: "application/json",
          body: JSON.stringify({
            error: { code: scenario.code, message: scenario.message },
          }),
        });
      });

      const question = "Una pregunta que debe conservarse";
      await panel(page).getByLabel("Tu pregunta").fill(question);
      await panel(page).getByRole("button", { name: "Enviar pregunta" }).click();

      await expect(panel(page).getByRole("alert")).toHaveText(scenario.message);
      await expect(panel(page).getByLabel("Tu pregunta")).toHaveValue(question);
      await expect(conversation(page, name).getByRole("listitem")).toHaveCount(0);
      await expect(panel(page).getByText(`Preguntas restantes: ${before}`)).toBeVisible();
      await expect(
        panel(page).getByRole("button", { name: "Enviar pregunta" }),
      ).toBeEnabled();

      // Once the failure is gone, the same text can be sent and the alert clears.
      await page.unroute("**/api/games/*/suspects/*/messages");
      const exchange = await ask(page, name, question);
      expect(exchange.reply.trim()).not.toBe("");
      await expect(panel(page).getByRole("alert")).toHaveCount(0);
    });
  }

  test("an error on one suspect does not leak into another", async ({ page }) => {
    const { caseDto } = await createGame(page);
    const [first, second] = caseDto.suspects.map((s) => s.name);
    await openSuspect(page, first);
    await page.route("**/api/games/*/suspects/*/messages", async (route) => {
      await route.fulfill({
        status: 503,
        contentType: "application/json",
        body: JSON.stringify({
          error: { code: "SUSPECT_UNAVAILABLE", message: SUSPECT_UNAVAILABLE_MESSAGE },
        }),
      });
    });
    await panel(page).getByLabel("Tu pregunta").fill("Texto pendiente");
    await panel(page).getByRole("button", { name: "Enviar pregunta" }).click();
    await expect(panel(page).getByRole("alert")).toHaveText(SUSPECT_UNAVAILABLE_MESSAGE);

    await openSuspect(page, second);
    await expect(panel(page).getByRole("alert")).toHaveCount(0);
    await expect(panel(page).getByLabel("Tu pregunta")).toHaveValue("");

    await openSuspect(page, first);
    await expect(panel(page).getByLabel("Tu pregunta")).toHaveValue("Texto pendiente");
  });

  test("mobile viewport keeps the interrogation panel without horizontal scroll", async ({
    browser,
  }) => {
    const context = await browser.newContext({
      viewport: { width: 375, height: 812 },
    });
    const page = await context.newPage();
    const { caseDto } = await createGame(page);
    const name = caseDto.suspects[0].name;
    await openSuspect(page, name);
    await ask(page, name, "Pregunta desde el móvil");
    const fits = await page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth,
    );
    expect(fits).toBe(true);
    await context.close();
  });
});
