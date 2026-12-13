/*
 * Issue #59: pure generator of suspect portraits (no AI).
 * Contract: portraitFeatures(name) is deterministic, depends only on the name,
 * stays inside the exported allowed sets and has no facial hair, sweat or
 * nervousness features.
 */
import { describe, expect, it } from "vitest";

import {
  ACCENT_COLORS,
  BACKGROUND_COLORS,
  BROWS,
  CLOTH_COLORS,
  EYES,
  GLASSES,
  HAIR_COLORS,
  HAIR_STYLES,
  HEADS,
  MOUTHS,
  NOSES,
  OUTFITS,
  SKIN_TONES,
  portraitFeatures,
} from "../src/portrait";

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

const EXPECTED_KEYS = [
  "accent",
  "background",
  "brows",
  "cloth",
  "earring",
  "eyes",
  "glasses",
  "hair",
  "hairStyle",
  "hat",
  "head",
  "mole",
  "mouth",
  "nose",
  "outfit",
  "scar",
  "skin",
];

const EXTRA_NAMES = [...SAMPLE_NAMES, "Lucía Ferrer", "Martín Ibarra", "A", "", "Ñandú Ça"];

describe("portraitFeatures (Issue #59)", () => {
  it("test_issue59_allowed_sets_have_the_contract_values", () => {
    expect([...HEADS]).toEqual(["oval", "round", "square", "long"]);
    expect([...HAIR_STYLES]).toEqual([
      "short", "side", "bald", "long", "bun", "curly", "slick", "bob",
    ]);
    expect([...OUTFITS]).toEqual(["tie", "turtleneck", "coat", "scarf", "vest"]);
    expect([...BROWS]).toEqual(["flat", "angry", "worried", "thick"]);
    expect([...EYES]).toEqual(["dots", "lids", "narrow", "wide"]);
    expect([...NOSES]).toEqual(["short", "long", "round", "hook"]);
    expect([...MOUTHS]).toEqual(["flat", "frown", "smirk", "tight", "open"]);
    expect([...GLASSES]).toEqual(["round", "square"]);
    expect(SKIN_TONES).toHaveLength(6);
    expect(HAIR_COLORS).toHaveLength(9);
    expect(CLOTH_COLORS.length).toBeGreaterThan(1);
    expect(ACCENT_COLORS.length).toBeGreaterThan(1);
    expect(BACKGROUND_COLORS.length).toBeGreaterThan(1);
  });

  it("test_issue59_same_name_gives_deep_equal_features", () => {
    for (const name of EXTRA_NAMES) {
      expect(portraitFeatures(name)).toEqual(portraitFeatures(name));
    }
  });

  it("test_issue59_depends_only_on_the_name", () => {
    // The generator takes a single argument: no role, description or state.
    expect(portraitFeatures).toHaveLength(1);
    const extra = portraitFeatures as unknown as (...args: unknown[]) => unknown;
    expect(extra("Lucía Ferrer", { role: "culpable", culprit: true })).toEqual(
      portraitFeatures("Lucía Ferrer"),
    );
  });

  it("test_issue59_values_stay_inside_the_allowed_sets", () => {
    for (const name of EXTRA_NAMES) {
      const f = portraitFeatures(name);
      expect(HEADS, name).toContain(f.head);
      expect(SKIN_TONES, name).toContain(f.skin);
      expect(HAIR_COLORS, name).toContain(f.hair);
      expect(CLOTH_COLORS, name).toContain(f.cloth);
      expect(ACCENT_COLORS, name).toContain(f.accent);
      expect(BACKGROUND_COLORS, name).toContain(f.background);
      expect(HAIR_STYLES, name).toContain(f.hairStyle);
      expect(OUTFITS, name).toContain(f.outfit);
      expect(BROWS, name).toContain(f.brows);
      expect(EYES, name).toContain(f.eyes);
      expect(NOSES, name).toContain(f.nose);
      expect(MOUTHS, name).toContain(f.mouth);
      expect([null, ...GLASSES], name).toContain(f.glasses);
      for (const flag of [f.hat, f.earring, f.scar, f.mole]) {
        expect(typeof flag, name).toBe("boolean");
      }
    }
  });

  it("test_issue59_has_exactly_the_contract_keys_without_facial_hair_or_sweat", () => {
    for (const name of EXTRA_NAMES) {
      const keys = Object.keys(portraitFeatures(name)).sort();
      expect(keys, name).toEqual(EXPECTED_KEYS);
      for (const key of keys) {
        expect(key.toLowerCase(), name).not.toMatch(
          /mustache|moustache|beard|sweat|nerv/,
        );
      }
    }
  });

  it("test_issue59_sample_names_give_at_least_six_distinct_feature_sets", () => {
    const distinct = new Set(
      SAMPLE_NAMES.map((name) => JSON.stringify(portraitFeatures(name))),
    );
    expect(distinct.size).toBeGreaterThanOrEqual(6);
  });
});
