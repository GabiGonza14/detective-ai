/*
 * Issue #59: deterministic generator of decorative suspect portraits (no AI).
 * It depends only on the name: nothing from the case can hint at the solution.
 */
export const HEADS = ["oval", "round", "square", "long"] as const;
export const SKIN_TONES = [
  "#f1c9a5",
  "#e0ac82",
  "#c39468",
  "#a8754d",
  "#8a5a3b",
  "#6b4429",
] as const;
export const HAIR_COLORS = [
  "#1b130d",
  "#3a2415",
  "#5e3a1d",
  "#8a5a2b",
  "#b98a4e",
  "#d9c79a",
  "#8f8a84",
  "#e6e2da",
  "#7a2a1c",
] as const;
export const CLOTH_COLORS = [
  "#26211c",
  "#2f4f7a",
  "#4a2e17",
  "#3d5a3c",
  "#5a2a2a",
  "#4f4b45",
  "#6b5a3a",
] as const;
export const ACCENT_COLORS = [
  "#8a1f18",
  "#d9b46a",
  "#2f4f7a",
  "#efe2c2",
  "#3d5a3c",
] as const;
export const BACKGROUND_COLORS = ["#2c3c55", "#3a2f4d", "#2d3a33", "#4a3a2a"] as const;
export const HAIR_STYLES = [
  "short",
  "side",
  "bald",
  "long",
  "bun",
  "curly",
  "slick",
  "bob",
] as const;
export const OUTFITS = ["tie", "turtleneck", "coat", "scarf", "vest"] as const;
export const BROWS = ["flat", "angry", "worried", "thick"] as const;
export const EYES = ["dots", "lids", "narrow", "wide"] as const;
export const NOSES = ["short", "long", "round", "hook"] as const;
export const MOUTHS = ["flat", "frown", "smirk", "tight", "open"] as const;
export const GLASSES = ["round", "square"] as const;

export interface PortraitFeatures {
  head: (typeof HEADS)[number];
  skin: (typeof SKIN_TONES)[number];
  hair: (typeof HAIR_COLORS)[number];
  cloth: (typeof CLOTH_COLORS)[number];
  accent: (typeof ACCENT_COLORS)[number];
  background: (typeof BACKGROUND_COLORS)[number];
  hairStyle: (typeof HAIR_STYLES)[number];
  outfit: (typeof OUTFITS)[number];
  brows: (typeof BROWS)[number];
  eyes: (typeof EYES)[number];
  nose: (typeof NOSES)[number];
  mouth: (typeof MOUTHS)[number];
  glasses: (typeof GLASSES)[number] | null;
  hat: boolean;
  earring: boolean;
  scar: boolean;
  mole: boolean;
}

// FNV-1a hash of the normalised name.
function hash(text: string): number {
  let h = 2166136261;
  for (const ch of text.trim().toLowerCase()) {
    h ^= ch.codePointAt(0) ?? 0;
    h = Math.imul(h, 16777619);
  }
  return h >>> 0;
}

// mulberry32 pseudo-random generator.
function rng(initial: number): () => number {
  let seed = initial;
  return () => {
    // Keep the seed in 32 bits; Math.imul and the shifts read the same bits.
    seed = (seed + 0x6d2b79f5) >>> 0;
    let t = Math.imul(seed ^ (seed >>> 15), 1 | seed);
    t = (t + Math.imul(t ^ (t >>> 7), 61 | t)) ^ t;
    return ((t ^ (t >>> 14)) >>> 0) / 4294967296;
  };
}

export function portraitFeatures(name: string): PortraitFeatures {
  const next = rng(hash(name));
  const pick = <T,>(items: readonly T[]): T => items[Math.floor(next() * items.length)];
  const chance = (p: number): boolean => next() < p;
  return {
    skin: pick(SKIN_TONES),
    hair: pick(HAIR_COLORS),
    cloth: pick(CLOTH_COLORS),
    accent: pick(ACCENT_COLORS),
    background: pick(BACKGROUND_COLORS),
    head: pick(HEADS),
    hairStyle: pick(HAIR_STYLES),
    outfit: pick(OUTFITS),
    brows: pick(BROWS),
    eyes: pick(EYES),
    nose: pick(NOSES),
    mouth: pick(MOUTHS),
    glasses: chance(0.3) ? pick(GLASSES) : null,
    hat: chance(0.18),
    earring: chance(0.18),
    scar: chance(0.1),
    mole: chance(0.2),
  };
}
