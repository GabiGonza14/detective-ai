import { expect, test } from "@playwright/test";
import type { Page } from "@playwright/test";

const VALID = "http://127.0.0.1:8765";
const UNAVAILABLE = "http://127.0.0.1:8766";

const GAME_URL =
  /\/games\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

const PRIVATE_KEYS = [
  "seed",
  "culprit",
  "method",
  "motive",
  "timeline",
  "alibi",
  "secret",
  "stance",
  "points_to",
  "evidence_count",
  "theft_time",
];

interface ApiRecord {
  method: string;
  url: string;
  status: number;
  text: string;
  requestBody: string | null;
}

interface PublicEvidence {
  id: string;
  location_id: string;
  description: string;
}

interface CaseDto {
  title: string;
  origin: string;
  locations: { id: string; name: string; description: string }[];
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
            requestBody: response.request().postData(),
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
  pages: { page: Page; records: ApiRecord[]; settle: () => Promise<void> }[],
): Promise<void> {
  for (const { page, records, settle } of pages) {
    await settle();
    expect(records.length).toBeGreaterThan(0);
    for (const record of records) {
      expect(record.text.toLowerCase()).not.toContain("seed");
      const keys = new Set<string>();
      try {
        collectKeys(JSON.parse(record.text), keys);
      } catch {
        // Non-JSON body: nothing to inspect by key.
      }
      for (const key of PRIVATE_KEYS) {
        expect(keys.has(key), `${key} in ${record.url}`).toBe(false);
      }
      if (record.requestBody !== null) {
        expect(record.requestBody.toLowerCase()).not.toContain("seed");
        const requestKeys = new Set<string>();
        try {
          collectKeys(JSON.parse(record.requestBody), requestKeys);
        } catch {
          // Non-JSON request body: nothing to inspect by key.
        }
        for (const key of PRIVATE_KEYS) {
          expect(requestKeys.has(key), `${key} in request body of ${record.url}`).toBe(
            false,
          );
        }
      }
    }
    const html = await page.content();
    for (const key of PRIVATE_KEYS) {
      expect(html, `quoted key ${key} in HTML`).not.toMatch(
        new RegExp(`["']${key}["']\\s*:`, "i"),
      );
    }
    for (const key of ["seed", "points_to", "evidence_count", "theft_time"]) {
      expect(html.toLowerCase(), `${key} in HTML`).not.toContain(key);
    }
    const visible = await page.locator("body").innerText();
    expect(visible).not.toMatch(/coartada/i);
  }
}

function lastJson<T>(records: ApiRecord[], predicate: (r: ApiRecord) => boolean): T {
  const matches = records.filter(predicate);
  expect(matches.length).toBeGreaterThan(0);
  return JSON.parse(matches[matches.length - 1].text) as T;
}

// Issue #57 (Noir V3): the game view shows one scene at a time, reached from the nav.
async function goToScene(page: Page, name: string): Promise<void> {
  const button = page
    .getByRole("navigation", { name: "Escenas de la investigación", exact: true })
    .getByRole("button", { name, exact: true });
  await button.click();
  await expect(button).toHaveAttribute("aria-current", "page");
}

// Leaves the page on the "Lugares" scene.
async function expectCaseFile(page: Page, caseDto: CaseDto): Promise<void> {
  await expect(
    page.getByRole("heading", { level: 2, name: caseDto.title }),
  ).toBeVisible();
  await expect(page.locator("body")).toContainText(
    /Hora del hallazgo\D*\d{2}:\d{2}/,
  );
  await goToScene(page, "Lugares");
  for (const location of caseDto.locations) {
    await expect(page.getByText(location.description, { exact: true })).toBeVisible();
  }
}

test.describe("slice 1 end to end (fake provider, valid)", () => {
  test("full flow, reload and direct access keep inspected locations", async ({
    page,
    context,
  }) => {
    const first = trackApi(page);

    await page.goto(`${VALID}/`);
    await expect(page.getByRole("heading", { level: 1, name: "Detective AI" })).toBeVisible();
    const easy = page.getByRole("button", { name: /Fácil/ });
    await expect(easy).toBeEnabled();
    await expect(page.getByRole("button", { name: /Medio/ })).toBeEnabled();
    await expect(page.getByRole("button", { name: /Difícil/ })).toBeEnabled();
    await expect(page.getByText("Próximamente")).toHaveCount(0);

    const caseResponse = page.waitForResponse(
      (r) => r.request().method() === "GET" && GAME_URL.test(new URL(r.url()).pathname),
      { timeout: 30_000 },
    );
    await easy.click();
    await expect(page).toHaveURL(GAME_URL, { timeout: 30_000 });
    const gameUrl = page.url();

    await caseResponse;
    await first.settle();
    const caseDto = lastJson<CaseDto>(
      first.records,
      (r) => r.method === "GET" && GAME_URL.test(new URL(r.url).pathname),
    );
    await expectCaseFile(page, caseDto);
    // Fake server: the case is labelled as template-based, never as an LLM case.
    expect(caseDto.origin).toBe("template");
    await expect(page.locator("body")).toContainText("Caso por plantillas");
    expect(caseDto.locations).toHaveLength(4);
    await expect(page.getByRole("button", { name: /^Inspeccionar / })).toHaveCount(4);

    const post = first.records.find(
      (r) => r.method === "POST" && new URL(r.url).pathname === "/api/games",
    );
    expect(post?.status).toBe(201);

    // Inspect the first location.
    const target = caseDto.locations[0];
    const inspectionResponse = page.waitForResponse(
      (r) => r.request().method() === "POST" && r.url().endsWith("/inspection"),
    );
    await page.getByRole("button", { name: `Inspeccionar ${target.name}` }).click();
    await expect(page.getByText("Inspeccionado", { exact: true })).toHaveCount(1);
    await inspectionResponse;
    await first.settle();
    const inspection = lastJson<{ location_id: string; evidence: PublicEvidence[] }>(
      first.records,
      (r) => r.method === "POST" && r.url.endsWith("/inspection"),
    );
    expect(inspection.location_id).toBe(target.id);
    await goToScene(page, "Evidencias");
    for (const evidence of inspection.evidence) {
      await expect(page.getByText(evidence.description, { exact: true })).toBeVisible();
    }

    // Reload: same URL, same state.
    await page.reload();
    await expect(page).toHaveURL(gameUrl);
    await expectCaseFile(page, caseDto);
    await expect(page.getByText("Inspeccionado", { exact: true })).toHaveCount(1);
    await goToScene(page, "Evidencias");
    for (const evidence of inspection.evidence) {
      await expect(page.getByText(evidence.description, { exact: true })).toBeVisible();
    }

    // Direct access in a new tab.
    const tab = await context.newPage();
    const second = trackApi(tab);
    await tab.goto(gameUrl);
    await expectCaseFile(tab, caseDto);
    await expect(tab.getByText("Inspeccionado", { exact: true })).toHaveCount(1);
    await goToScene(tab, "Evidencias");
    for (const evidence of inspection.evidence) {
      await expect(tab.getByText(evidence.description, { exact: true })).toBeVisible();
    }

    await expectNoPrivateData([
      { page, ...first },
      { page: tab, ...second },
    ]);
  });

  test("mobile viewport keeps the case file visible without horizontal scroll", async ({
    browser,
  }) => {
    const context = await browser.newContext({
      viewport: { width: 375, height: 812 },
    });
    const page = await context.newPage();
    await page.goto(`${VALID}/`);
    await page.getByRole("button", { name: /Fácil/ }).click();
    await expect(page).toHaveURL(GAME_URL, { timeout: 30_000 });
    await expect(page.getByRole("heading", { level: 2 })).toBeVisible();
    await expect(page.locator("body")).toContainText(/Hora del hallazgo/);
    const fits = await page.evaluate(
      () =>
        document.documentElement.scrollWidth <=
        document.documentElement.clientWidth,
    );
    expect(fits).toBe(true);
    await context.close();
  });
});

test.describe("slice 1 end to end (fake provider, unavailable)", () => {
  test("unavailable generator shows the error and creates no game", async ({
    page,
  }) => {
    await page.goto(`${UNAVAILABLE}/`);
    await page.getByRole("button", { name: /Fácil/ }).click();
    await expect(page.getByRole("alert")).toContainText(
      "El generador no está disponible. Inténtalo de nuevo.",
      { timeout: 30_000 },
    );
    expect(new URL(page.url()).pathname).toBe("/");
    await expect(page.getByRole("heading", { level: 2 })).toHaveCount(0);
  });
});
