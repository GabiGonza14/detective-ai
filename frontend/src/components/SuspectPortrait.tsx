import type { ReactNode } from "react";

import { portraitFeatures } from "../portrait";
import type { PortraitFeatures } from "../portrait";

/*
 * Issue #59: decorative SVG portrait built from the suspect name alone.
 * Only React elements: no raw HTML, scripts, images or links.
 */
const INK = "#0b0806";
const LINE = { stroke: INK, strokeWidth: 4, strokeLinejoin: "round" } as const;
const HEAD_WIDTH = { oval: 44, round: 48, square: 46, long: 40 } as const;
const HEAD_HEIGHT = { oval: 54, round: 50, square: 52, long: 60 } as const;
const GUIDE_LINES = [30, 60, 90, 120, 150, 180] as const;
const CX = 100;
const CY = 104;

function Hair({ f, L, R, T, hw, hh }: Readonly<{
  f: PortraitFeatures;
  L: number;
  R: number;
  T: number;
  hw: number;
  hh: number;
}>): ReactNode {
  const cap = `M${L - 2} ${CY - 6} Q${L - 4} ${T - 8} ${CX} ${T - 10} Q${R + 4} ${T - 8} ${R + 2} ${CY - 6} Q${R - 6} ${T + 22} ${CX} ${T + 20} Q${L + 6} ${T + 22} ${L - 2} ${CY - 6} Z`;
  const capPath = <path d={cap} fill={f.hair} {...LINE} />;
  switch (f.hairStyle) {
    case "short":
    case "long":
    case "bob":
      return capPath;
    case "side":
      return (
        <>
          {capPath}
          <path
            d={`M${CX - 14} ${T - 8} Q${L + 4} ${T + 8} ${L + 2} ${CY - 18} Q${L + 20} ${T + 26} ${CX + 8} ${T + 14} Z`}
            fill={f.hair}
            {...LINE}
          />
        </>
      );
    case "slick":
      return (
        <>
          {capPath}
          <path
            d={`M${CX - 20} ${T + 2} Q${CX} ${T - 6} ${CX + 22} ${T + 4}`}
            stroke="#fff"
            strokeOpacity={0.45}
            strokeWidth={3}
            fill="none"
            strokeLinecap="round"
          />
        </>
      );
    case "bun":
      return (
        <>
          <circle cx={CX} cy={T - 14} r={16} fill={f.hair} {...LINE} />
          {capPath}
        </>
      );
    case "curly":
      return (
        <g fill={f.hair} {...LINE}>
          {Array.from({ length: 9 }, (_, i) => {
            const a = Math.PI * (1 + i / 8);
            return (
              <circle
                key={i}
                cx={(CX + Math.cos(a) * (hw + 2)).toFixed(1)}
                cy={(CY - 8 + Math.sin(a) * (hh + 2)).toFixed(1)}
                r={13}
              />
            );
          })}
        </g>
      );
    default:
      return (
        <>
          <path
            d={`M${L + 2} ${CY - 4} Q${L + 6} ${CY - 24} ${L + 14} ${CY - 30} M${R - 2} ${CY - 4} Q${R - 6} ${CY - 24} ${R - 14} ${CY - 30}`}
            stroke={f.hair}
            strokeWidth={7}
            fill="none"
            strokeLinecap="round"
          />
          <path
            d={`M${CX - 16} ${T + 10} q10 -6 22 -2`}
            stroke="#fff"
            strokeOpacity={0.4}
            strokeWidth={3}
            fill="none"
            strokeLinecap="round"
          />
        </>
      );
  }
}

function Outfit({ f }: Readonly<{ f: PortraitFeatures }>): ReactNode {
  switch (f.outfit) {
    case "tie":
      return (
        <>
          <path d="M74 172 L100 204 L126 172 L116 166 H84 Z" fill="#efe2c2" {...LINE} />
          <path
            d="M94 180 H106 L110 226 L100 238 L90 226 Z"
            fill={f.accent === "#efe2c2" ? "#8a1f18" : f.accent}
            {...LINE}
          />
        </>
      );
    case "turtleneck":
      return (
        <>
          <path d="M80 166 Q100 178 120 166 L122 184 Q100 196 78 184 Z" fill={f.cloth} {...LINE} />
          <path
            d="M84 176 Q100 186 116 176"
            stroke="#000"
            strokeOpacity={0.35}
            strokeWidth={2}
            fill="none"
          />
        </>
      );
    case "coat":
      return (
        <>
          <path d="M76 168 L100 214 L88 240 M124 168 L100 214 L112 240" fill="none" {...LINE} />
          <path d="M76 168 L60 200 L84 196 Z M124 168 L140 200 L116 196 Z" fill={f.cloth} {...LINE} />
          <circle cx={100} cy={226} r={3.5} fill={f.accent} stroke={INK} strokeWidth={2} />
        </>
      );
    case "scarf":
      return (
        <>
          <path d="M76 168 Q100 186 124 168 L128 184 Q100 202 72 184 Z" fill={f.accent} {...LINE} />
          <path d="M108 188 L116 232 L100 230 Z" fill={f.accent} {...LINE} />
        </>
      );
    default:
      return (
        <>
          <path d="M80 170 L100 196 L120 170" fill="#efe2c2" {...LINE} />
          <path d="M70 176 L100 210 L130 176 L136 240 H64 Z" fill={f.accent} {...LINE} />
          <g fill={INK}>
            <circle cx={100} cy={218} r={2.5} />
            <circle cx={100} cy={230} r={2.5} />
          </g>
        </>
      );
  }
}

function Eyes({ eyes, ey }: Readonly<{ eyes: PortraitFeatures["eyes"]; ey: number }>): ReactNode {
  const lids = `M${CX - 30} ${ey - 2} h16 M${CX + 14} ${ey - 2} h16`;
  switch (eyes) {
    case "dots":
      return (
        <>
          <circle cx={CX - 22} cy={ey} r={4.5} fill={INK} />
          <circle cx={CX + 22} cy={ey} r={4.5} fill={INK} />
        </>
      );
    case "lids":
      return (
        <>
          <circle cx={CX - 22} cy={ey + 1} r={4.5} fill={INK} />
          <circle cx={CX + 22} cy={ey + 1} r={4.5} fill={INK} />
          <path d={lids} stroke={INK} strokeWidth={4} strokeLinecap="round" />
        </>
      );
    case "narrow":
      return (
        <path
          d={`M${CX - 30} ${ey} h16 M${CX + 14} ${ey} h16`}
          stroke={INK}
          strokeWidth={5}
          strokeLinecap="round"
        />
      );
    default:
      return (
        <>
          <circle cx={CX - 22} cy={ey} r={7} fill="#fffdf5" stroke={INK} strokeWidth={2.5} />
          <circle cx={CX + 22} cy={ey} r={7} fill="#fffdf5" stroke={INK} strokeWidth={2.5} />
          <circle cx={CX - 21} cy={ey + 1} r={3} fill={INK} />
          <circle cx={CX + 23} cy={ey + 1} r={3} fill={INK} />
        </>
      );
  }
}

function Glasses({ f, L, R, ey }: Readonly<{ f: PortraitFeatures; L: number; R: number; ey: number }>): ReactNode {
  if (f.glasses === "round") {
    return (
      <g fill="#bcd3e4" fillOpacity={0.25} stroke={INK} strokeWidth={3.5}>
        <circle cx={CX - 22} cy={ey} r={13} />
        <circle cx={CX + 22} cy={ey} r={13} />
        <path
          d={`M${CX - 9} ${ey} h18 M${L + 2} ${ey - 4} L${CX - 35} ${ey} M${R - 2} ${ey - 4} L${CX + 35} ${ey}`}
          fill="none"
        />
      </g>
    );
  }
  if (f.glasses === "square") {
    return (
      <g fill="#bcd3e4" fillOpacity={0.25} stroke={INK} strokeWidth={3.5}>
        <rect x={CX - 36} y={ey - 10} width={28} height={20} rx={3} />
        <rect x={CX + 8} y={ey - 10} width={28} height={20} rx={3} />
        <path
          d={`M${CX - 8} ${ey - 2} h16 M${L + 2} ${ey - 6} L${CX - 36} ${ey - 4} M${R - 2} ${ey - 6} L${CX + 36} ${ey - 4}`}
          fill="none"
        />
      </g>
    );
  }
  return null;
}

function Hat({ f, L, R, T }: Readonly<{ f: PortraitFeatures; L: number; R: number; T: number }>): ReactNode {
  const felt = f.cloth === "#26211c" ? "#4a3a2c" : "#26211c";
  return (
    <>
      <path
        d={`M${L - 20} ${T + 22} Q${CX} ${T + 6} ${R + 20} ${T + 22} Q${CX} ${T + 34} ${L - 20} ${T + 22} Z`}
        fill={felt}
        {...LINE}
      />
      <path
        d={`M${L + 2} ${T + 20} Q${L + 4} ${T - 26} ${CX} ${T - 28} Q${R - 4} ${T - 26} ${R - 2} ${T + 20} Q${CX} ${T + 12} ${L + 2} ${T + 20} Z`}
        fill={felt}
        {...LINE}
      />
      <path
        d={`M${L + 4} ${T + 8} Q${CX} ${T} ${R - 4} ${T + 8} L${R - 3} ${T + 16} Q${CX} ${T + 8} ${L + 3} ${T + 16} Z`}
        fill={f.accent}
      />
      <path
        d={`M${CX - 16} ${T - 24} q16 10 32 0`}
        stroke="#000"
        strokeOpacity={0.4}
        strokeWidth={3}
        fill="none"
      />
    </>
  );
}

export default function SuspectPortrait({ name }: Readonly<{ name: string }>) {
  const f = portraitFeatures(name);
  const hw = HEAD_WIDTH[f.head];
  const hh = HEAD_HEIGHT[f.head];
  const L = CX - hw;
  const R = CX + hw;
  const T = CY - hh;
  const ey = CY - 2;
  const ny = CY + 8;
  const my = CY + 34;
  const by = CY - 14;

  const browPath = {
    flat: `M${CX - 32} ${by} h20 M${CX + 12} ${by} h20`,
    angry: `M${CX - 32} ${by - 4} L${CX - 12} ${by + 2} M${CX + 12} ${by + 2} L${CX + 32} ${by - 4}`,
    worried: `M${CX - 32} ${by + 2} L${CX - 12} ${by - 4} M${CX + 12} ${by - 4} L${CX + 32} ${by + 2}`,
    thick: `M${CX - 33} ${by} q10 -6 21 0 M${CX + 12} ${by} q11 -6 21 0`,
  }[f.brows];
  let browColor = INK;
  if (f.hairStyle === "bald" || f.hair === "#e6e2da") browColor = "#3a2415";
  else if (f.hair === "#d9c79a") browColor = "#8a5a2b";

  const nosePath = {
    short: `M${CX + 2} ${ny} l-6 14 h10`,
    long: `M${CX + 2} ${ny - 6} l-8 24 h12`,
    round: `M${CX - 6} ${ny + 14} q6 6 12 0`,
    hook: `M${CX} ${ny - 4} q10 14 2 20 h-8`,
  }[f.nose];

  const mouthPath = {
    flat: `M${CX - 14} ${my} h28`,
    frown: `M${CX - 14} ${my + 4} q14 -10 28 0`,
    smirk: `M${CX - 14} ${my} q16 4 28 -6`,
    tight: `M${CX - 9} ${my} h18`,
    open: `M${CX - 10} ${my - 2} q10 12 20 0 z`,
  }[f.mouth];

  return (
    <svg
      className="suspect-portrait"
      viewBox="0 0 200 240"
      aria-hidden="true"
      focusable="false"
    >
      <g className="portrait-backdrop">
        <rect width={200} height={240} fill={f.background} />
        {GUIDE_LINES.map((y) => (
          <path
            key={y}
            d={`M0 ${y}H200`}
            stroke="#fff"
            strokeOpacity={0.12}
            strokeWidth={1.5}
          />
        ))}
      </g>

      {f.hairStyle === "long" && (
        <path
          d={`M${L - 6} ${CY - 10} Q${L - 10} ${T - 4} ${CX} ${T - 8} Q${R + 10} ${T - 4} ${R + 6} ${CY - 10} L${R + 10} ${CY + 66} L${L - 10} ${CY + 66} Z`}
          fill={f.hair}
          {...LINE}
        />
      )}
      {f.hairStyle === "bob" && (
        <path
          d={`M${L - 8} ${CY + 30} Q${L - 12} ${T - 6} ${CX} ${T - 8} Q${R + 12} ${T - 6} ${R + 8} ${CY + 30} Z`}
          fill={f.hair}
          {...LINE}
        />
      )}

      <path d="M14 240 Q22 176 100 166 Q178 176 186 240 Z" fill={f.cloth} {...LINE} />
      <rect
        x={86}
        y={CY + hh - 16}
        width={28}
        height={170 - (CY + hh - 16)}
        fill={f.skin}
        {...LINE}
      />
      <Outfit f={f} />

      <ellipse cx={L + 1} cy={CY + 4} rx={7} ry={11} fill={f.skin} {...LINE} />
      <ellipse cx={R - 1} cy={CY + 4} rx={7} ry={11} fill={f.skin} {...LINE} />
      {f.earring && (
        <circle cx={L - 1} cy={CY + 18} r={3.5} fill="#d9b46a" stroke={INK} strokeWidth={2} />
      )}
      {f.head === "square" ? (
        <rect x={L} y={T} width={hw * 2} height={hh * 2} rx={26} fill={f.skin} {...LINE} />
      ) : (
        <ellipse cx={CX} cy={CY} rx={hw} ry={hh} fill={f.skin} {...LINE} />
      )}
      <path
        d={`M${R - 4} ${CY - hh * 0.6} Q${R + 2} ${CY + 10} ${CX + 10} ${CY + hh - 4} Q${R - 16} ${CY + 10} ${R - 4} ${CY - hh * 0.6} Z`}
        fill="#000"
        opacity={0.16}
      />

      {!f.hat && <Hair f={f} L={L} R={R} T={T} hw={hw} hh={hh} />}

      <path d={browPath} stroke={browColor} strokeWidth={f.brows === "thick" ? 8 : 5} fill="none" strokeLinecap="round" />

      <g className="eyes">
        <Eyes eyes={f.eyes} ey={ey} />
      </g>
      <Glasses f={f} L={L} R={R} ey={ey} />

      <path d={nosePath} stroke={INK} strokeWidth={4} fill="none" strokeLinecap="round" strokeLinejoin="round" />
      <path
        d={mouthPath}
        stroke={INK}
        strokeWidth={4.5}
        fill={f.mouth === "open" ? "#5a2a2a" : "none"}
        strokeLinecap="round"
        strokeLinejoin="round"
      />

      {f.scar && (
        <path
          d={`M${CX + 24} ${CY + 10} l10 18 M${CX + 26} ${CY + 16} l6 -3 M${CX + 29} ${CY + 22} l6 -3`}
          stroke="#8a1f18"
          strokeWidth={2.5}
          strokeLinecap="round"
        />
      )}
      {f.mole && <circle cx={CX - 26} cy={CY + 22} r={2.5} fill="#3a2415" />}

      {f.hat && <Hat f={f} L={L} R={R} T={T} />}
    </svg>
  );
}
