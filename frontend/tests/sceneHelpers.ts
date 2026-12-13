/*
 * Issue #57 (Noir V3): navigation helpers for the scene-based game view.
 *
 * The case view shows one scene at a time; the inactive scenes carry the
 * `hidden` attribute, so Testing Library role queries skip them. Tests that
 * interact with a panel must go to its scene first.
 */
import { fireEvent, screen, within } from "@testing-library/react";

export const SCENE_NAV_NAME = "Escenas de la investigación";

export const SCENE_NAMES = [
  "Oficina",
  "Expediente",
  "Interrogatorio",
  "Lugares",
  "Evidencias",
  "Cuaderno y pistas",
  "Acusación",
  "Resultados",
] as const;

export type SceneName = (typeof SCENE_NAMES)[number];

export function sceneNav(): HTMLElement {
  return screen.getByRole("navigation", { name: SCENE_NAV_NAME });
}

/** Navigation button by exact accessible name, looked up inside the scene nav. */
export function sceneButton(name: SceneName): HTMLButtonElement {
  return within(sceneNav()).getByRole("button", { name }) as HTMLButtonElement;
}

export function goToScene(name: SceneName): void {
  fireEvent.click(sceneButton(name));
}

/** Text matches that are not inside an inactive (`hidden`) scene. */
export function visibleByText(matcher: string | RegExp): HTMLElement[] {
  return screen
    .queryAllByText(matcher)
    .filter((element) => element.closest("[hidden]") === null);
}
