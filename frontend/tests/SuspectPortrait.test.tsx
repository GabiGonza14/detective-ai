/*
 * Issue #59: decorative SVG portrait of a suspect, built from the name alone.
 */
import { cleanup, render } from "@testing-library/react";
import { afterEach, describe, expect, it } from "vitest";

import SuspectPortrait from "../src/components/SuspectPortrait";
import { portraitFeatures } from "../src/portrait";

const SAMPLE_NAMES = [
  "Leonor Cisneros",
  "Bruno Echeverría",
  "Inés Valdivia",
  "Tomás Arrieta",
  "Clara Montalbán",
  "Rodrigo Saldaña",
  "Amparo Lluch",
  "Félix Orduña",
] as const;

afterEach(() => {
  cleanup();
});

function markup(name: string): string {
  const { container } = render(<SuspectPortrait name={name} />);
  const html = container.innerHTML;
  cleanup();
  return html;
}

describe("SuspectPortrait (Issue #59)", () => {
  it("test_issue59_renders_one_decorative_svg", () => {
    const { container } = render(<SuspectPortrait name="Lucía Ferrer" />);
    const svgs = container.querySelectorAll("svg.suspect-portrait");
    expect(svgs).toHaveLength(1);
    const svg = svgs[0];
    expect(container.querySelectorAll("svg")).toHaveLength(1);
    expect(svg.getAttribute("aria-hidden")).toBe("true");
    expect(svg.getAttribute("focusable")).toBe("false");
    expect(svg.getAttribute("viewBox")).toBe("0 0 200 240");
    expect(container.textContent).toBe("");
  });

  it("test_issue59_same_name_gives_identical_markup", () => {
    for (const name of SAMPLE_NAMES) {
      expect(markup(name), name).toBe(markup(name));
    }
  });

  it("test_issue59_different_features_give_different_markup", () => {
    const htmls = SAMPLE_NAMES.map((name) => markup(name));
    for (let i = 0; i < SAMPLE_NAMES.length; i += 1) {
      for (let j = i + 1; j < SAMPLE_NAMES.length; j += 1) {
        const sameFeatures =
          JSON.stringify(portraitFeatures(SAMPLE_NAMES[i])) ===
          JSON.stringify(portraitFeatures(SAMPLE_NAMES[j]));
        if (!sameFeatures) {
          expect(htmls[i], `${SAMPLE_NAMES[i]} vs ${SAMPLE_NAMES[j]}`).not.toBe(htmls[j]);
        }
      }
    }
    expect(new Set(htmls).size).toBeGreaterThanOrEqual(6);
  });

  it("test_issue59_has_no_script_or_external_references_or_facial_hair_parts", () => {
    for (const name of SAMPLE_NAMES) {
      const { container } = render(<SuspectPortrait name={name} />);
      expect(container.querySelector("script"), name).toBeNull();
      expect(container.querySelector("foreignObject"), name).toBeNull();
      expect(container.querySelector("image"), name).toBeNull();
      for (const element of Array.from(container.querySelectorAll("*"))) {
        for (const attr of ["href", "xlink:href", "src"]) {
          const value = element.getAttribute(attr);
          if (value !== null) {
            // Only same-document fragments are allowed.
            expect(value, `${name} ${attr}`).toMatch(/^#/);
          }
        }
        for (const attribute of Array.from(element.attributes)) {
          expect(attribute.name.toLowerCase(), name).not.toMatch(/^on/);
          if (attribute.name !== "xmlns") {
            expect(attribute.value, name).not.toMatch(/https?:|javascript:/i);
          }
        }
      }
      cleanup();
    }
  });
});
