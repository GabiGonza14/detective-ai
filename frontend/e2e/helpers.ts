// Helpers shared by the end-to-end specs written from slice 4 on (slices 1 to 3 keep their own).
import { expect } from "@playwright/test";
import type { Locator, Page, Response } from "@playwright/test";

export const VALID = "http://127.0.0.1:8765";

export const GAME_URL =
  /\/games\/[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}$/i;

// Private keys that must never appear as keys of a pre-closure /api/ response.
export const PRIVATE_KEYS = [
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

export interface ApiRecord {
  method: string;
  url: string;
  status: number;
  text: string;
}

export interface Tracker {
  records: ApiRecord[];
  settle: () => Promise<void>;
}

export interface CaseDto {
  title: string;
  suspects: { id: string; name: string; role: string }[];
}

export interface ResultDto {
  verdict: string;
  score: number;
  solution: { method: string; motive: string; timeline: string[] };
}

export function trackApi(page: Page): Tracker {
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

export function collectKeys(value: unknown, into: Set<string>): void {
  if (Array.isArray(value)) {
    for (const item of value) collectKeys(item, into);
  } else if (value !== null && typeof value === "object") {
    for (const [key, child] of Object.entries(value)) {
      into.add(key.toLowerCase());
      collectKeys(child, into);
    }
  }
}

export function escapeRegExp(text: string): string {
  return text.replace(/[.*+?^${}()|[\]\\]/g, String.raw`\$&`);
}

export function waitForPost(page: Page, suffix: string): Promise<Response> {
  return page.waitForResponse(
    (r) => r.request().method() === "POST" && r.url().endsWith(suffix),
  );
}

export function waitForGamesList(page: Page): Promise<Response> {
  return page.waitForResponse(
    (r) => r.request().method() === "GET" && new URL(r.url()).pathname === "/api/games",
  );
}

// Issue #57 (Noir V3): the game view shows one scene at a time, reached from this nav.
export const SCENE_NAV_NAME = "Escenas de la investigación";

export type SceneName =
  | "Oficina"
  | "Expediente"
  | "Interrogatorio"
  | "Lugares"
  | "Evidencias"
  | "Cuaderno y pistas"
  | "Acusación"
  | "Resultados";

export function sceneNav(page: Page): Locator {
  return page.getByRole("navigation", { name: SCENE_NAV_NAME, exact: true });
}

export function sceneButton(page: Page, name: SceneName): Locator {
  return sceneNav(page).getByRole("button", { name, exact: true });
}

export async function goToScene(page: Page, name: SceneName): Promise<void> {
  const button = sceneButton(page, name);
  await button.click();
  await expect(button).toHaveAttribute("aria-current", "page");
}

export function interrogation(page: Page): Locator {
  return page.getByRole("region", { name: "Interrogatorio" });
}

export function conversationOf(page: Page, name: string): Locator {
  return page.getByRole("list", { name: `Conversación con ${name}` });
}

export function resultRegion(page: Page): Locator {
  return page.getByRole("region", { name: "Resultado de la acusación", exact: true });
}

export function accusationForm(page: Page): Locator {
  return page.getByRole("form", { name: "Acusación final" });
}

export function evidenceCards(page: Page): Locator {
  return page.locator("ol.evidence-list > li");
}

export function inspectedCounter(page: Page): Locator {
  return page.getByText(/^\d+ de \d+ lugares inspeccionados$/);
}

export async function inspectOne(page: Page): Promise<{ done: number; total: number }> {
  await goToScene(page, "Lugares");
  const counter = inspectedCounter(page);
  const [done, total] = (await counter.innerText()).match(/\d+/g)?.map(Number) ?? [0, 0];
  expect(done, "there must be a location left to inspect").toBeLessThan(total);
  await page.getByRole("button", { name: /^Inspeccionar / }).first().click();
  await expect(counter).toHaveText(`${done + 1} de ${total} lugares inspeccionados`);
  return { done: done + 1, total };
}

export async function discoverEvidence(page: Page, min = 1): Promise<void> {
  await goToScene(page, "Evidencias");
  if ((await evidenceCards(page).count()) >= min) return;
  await inspectOne(page);
  await discoverEvidence(page, min);
}

export async function selectSuspect(page: Page, name: string): Promise<void> {
  await goToScene(page, "Interrogatorio");
  await interrogation(page)
    .getByRole("button", { name: new RegExp(`^${escapeRegExp(name)}`) })
    .click();
  await expect(interrogation(page).getByText("Cargando la conversación…")).toHaveCount(0);
}

export async function askOne(page: Page, name: string, question: string): Promise<void> {
  await selectSuspect(page, name);
  await expect(interrogation(page).getByLabel("Tu pregunta")).toBeEnabled();
  const turn = waitForPost(page, "/messages");
  await interrogation(page).getByLabel("Tu pregunta").fill(question);
  await interrogation(page).getByRole("button", { name: "Enviar pregunta" }).click();
  expect((await turn).status()).toBe(201);
  await expect(conversationOf(page, name)).toContainText(question);
}

export async function accuse(page: Page): Promise<ResultDto> {
  await goToScene(page, "Acusación");
  const f = accusationForm(page);
  await expect(f).toBeVisible();
  await expect
    .poll(() => f.getByRole("combobox", { name: "Motivo" }).locator("option").count())
    .toBeGreaterThan(1);
  await f.getByRole("group", { name: "Culpable" }).getByRole("radio").first().check();
  await f.getByRole("combobox", { name: "Motivo" }).selectOption({ index: 1 });
  await f
    .getByRole("group", { name: /^Evidencias que sustentan/ })
    .getByRole("checkbox")
    .first()
    .check();
  await f.getByLabel("Tu razonamiento").fill("Las evidencias señalan a este sospechoso.");
  await f.getByRole("checkbox", { name: /irreversible/ }).check();
  const responsePromise = waitForPost(page, "/accusation");
  await f.getByRole("button", { name: "Presentar acusación" }).click();
  const response = await responsePromise;
  expect(response.ok(), `accusation status ${response.status()}`).toBe(true);
  const result = (await response.json()) as ResultDto;
  await expect(resultRegion(page)).toBeVisible();
  return result;
}
