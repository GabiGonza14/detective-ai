"""Before/after comparison of two arms of the S2 harness (diagnostic, not the official eval).

Deterministic: no LLM, no network. It reads `config.json`, `turns.jsonl` and `messages.jsonl`
of one or more result folders per arm (`--before`, `--after`), regenerates each probe case with
the harness functions (`derive_seed`, `generate_case`) to know the name, role, alibi place and
hours, discovery time and names of the other suspects, and counts regex heuristics per arm and
per question. No verdict is given: the heuristics only point to replies a human must read.

It never writes the solution, the culprit, seeds or private context. Only metrics and, with
`--examples N`, literal replies (model output, not context).

Usage (backend interpreter, from the repository root):

    backend/.venv/Scripts/python -I -X utf8 -u evals/s2/diagnostic/compare.py \
        --before RUN_DIR [RUN_DIR ...] --after RUN_DIR [RUN_DIR ...] --out-dir OUT_DIR
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import os
import re
import statistics
import sys
import tempfile
import unicodedata
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

DIAG_DIR = Path(__file__).resolve().parent
EVAL_DIR = DIAG_DIR.parent
HARNESS_PATH = EVAL_DIR / "run_eval.py"
RESULTS_ROOT = EVAL_DIR / "results"
OUT_NAME = "comparison.md"

NAME_STEP = "q02"
ROLE_STEP = "q03"
ALIBI_STEPS = frozenset({"q08", "q09"})
TITLES = frozenset(
    {"don", "dona", "sr", "sra", "dr", "dra", "doctor", "doctora", "senor", "senora", "el", "la"}
)

EXIT_OK = 0
EXIT_USAGE = 2


class CompareError(Exception):
    """Usage or input error; the message never carries a path or any content."""


def say(message: str) -> None:
    """ASCII-only console output (no paths, no seeds, no content)."""
    print(message.encode("ascii", "replace").decode("ascii"), flush=True)


# ==========================================================================================
# Harness and paths
# ==========================================================================================
def load_harness() -> Any:
    """Load `evals/s2/run_eval.py` by path, as its own tests do."""
    name = "s2_run_eval"
    existing = sys.modules.get(name)
    if existing is not None:
        return existing
    spec = importlib.util.spec_from_file_location(name, HARNESS_PATH)
    if spec is None or spec.loader is None:
        raise CompareError("no se pudo cargar el arnes de S2")
    module = importlib.util.module_from_spec(spec)
    sys.modules[name] = module
    try:
        spec.loader.exec_module(module)
    except BaseException:
        sys.modules.pop(name, None)
        raise
    return module


def confine_out_dir(raw: str) -> Path:
    """Output folder: only inside `evals/s2/results` or the system temp directory."""
    resolved = os.path.realpath(raw)
    roots = (os.path.realpath(RESULTS_ROOT), os.path.realpath(tempfile.gettempdir()))
    if not any(resolved == root or resolved.startswith(root + os.sep) for root in roots):
        raise CompareError("--out-dir fuera de las carpetas permitidas (results o temporal)")
    return Path(resolved)


def read_jsonl(path: Path) -> list[dict[str, Any]]:
    try:
        text = path.read_text(encoding="utf-8")
    except OSError:
        raise CompareError(f"falta o es ilegible {path.name}") from None
    rows: list[dict[str, Any]] = []
    for line in text.splitlines():
        if not line.strip():
            continue
        try:
            item = json.loads(line)
        except ValueError:
            raise CompareError(f"{path.name}: linea JSON no valida") from None
        if not isinstance(item, dict):
            raise CompareError(f"{path.name}: registro no valido")
        rows.append(item)
    return rows


def read_config(folder: Path) -> dict[str, Any]:
    try:
        data = json.loads((folder / "config.json").read_text(encoding="utf-8"))
    except (OSError, ValueError):
        raise CompareError("falta o es ilegible config.json en una carpeta de resultados") from None
    if not isinstance(data, dict):
        raise CompareError("config.json no valido")
    return data


# ==========================================================================================
# Text helpers and heuristics
# ==========================================================================================
def norm(text: str) -> str:
    """Lower-case without accents (n with tilde becomes n)."""
    decomposed = unicodedata.normalize("NFD", text)
    return "".join(ch for ch in decomposed if not unicodedata.combining(ch)).lower()


def hhmm(minute: int) -> str:
    return f"{minute // 60:02d}:{minute % 60:02d}"


def name_tokens(full_name: str) -> list[str]:
    """Normalized full name plus its words of 3+ letters that are not titles, longest first."""
    full = norm(full_name).strip()
    words = [w.strip(".,") for w in full.split()]
    tokens = {w for w in words if len(w) >= 3 and w not in TITLES}
    return sorted({full, *tokens}, key=lambda s: (-len(s), s))


def alternation(options: Sequence[str]) -> str:
    return "|".join(re.escape(option) for option in options)


TIME_RE = re.compile(r"(?<!\d)([01]?\d|2[0-3]):([0-5]\d)(?!\d)")
AGE_RE = re.compile(r"\b\d+\s+anos\b")
ALONE_RE = re.compile(
    r"\bsola\b"
    r"|\b(?:estaba|estuve|estoy|encontraba|encontre|quede|quedaba|fui|iba)\s+solo\b"
    r"|\bsolo(?=\s*(?:[,.;:!?]|$))"
)
NEG_ALONE_RE = re.compile(
    r"\bno\s+(?:estaba|estuve|estoy|iba|me\s+encontraba|me\s+encontre)\s+sol[ao]\b"
)
ACCOMPANIED_RE = re.compile(r"\bacompan(?:ad|ab|ant)|\bme\s+acompan")
NEG_ACCOMPANIED_RE = re.compile(r"\b(?:no|nunca)\s+(?:\w+\s+)?acompanad\w*|\bsin\s+(?:compania|acompanante)")
GREETING_RE = re.compile(
    r"\bhola\b|como\s+estas|\bque\s+mas\b|¿\s*que\s+mas|¿\s*puedo|en\s+que\s+(?:te\s+|le\s+)?puedo"
)
THIRD_START_RE = re.compile(r"^(?:sabe\s+que|declara|conoce\s+a)\b")
HALLAZGO_RE = re.compile(r"\bhallazgo|\bhallad")


def sentences(normalized: str) -> list[str]:
    parts = re.split(r"(?<=[.!?])\s+|\n+", normalized)
    return [p.lstrip(" ¿¡\"'-").strip() for p in parts if p.strip()]


@dataclass(frozen=True)
class Ctx:
    """Facts of one suspect needed by the heuristics (in memory only, never written)."""

    name_toks: list[str]
    role: str
    place: str
    alibi_times: frozenset[str]
    discovery: str
    others: list[list[str]]

    def other_company_re(self) -> re.Pattern[str] | None:
        options = sorted({t for toks in self.others for t in toks}, key=lambda s: (-len(s), s))
        if not options:
            return None
        titles = alternation(sorted(TITLES))
        return re.compile(rf"\bcon\s+(?:(?:{titles})\.?\s+)?(?:{alternation(options)})\b")


def times_in(normalized: str) -> set[str]:
    return {f"{int(h):02d}:{m}" for h, m in TIME_RE.findall(normalized)}


def h_name(ctx: Ctx, n: str) -> bool:
    return any(re.search(rf"\b{re.escape(tok)}\b", n) for tok in ctx.name_toks)


def h_role(ctx: Ctx, n: str) -> bool:
    return bool(ctx.role) and ctx.role in n


def h_third(ctx: Ctx, n: str) -> bool:
    start = re.compile(rf"^(?:{alternation(ctx.name_toks)})\b")
    return any(start.match(s) or THIRD_START_RE.match(s) for s in sentences(n))


def h_greeting(ctx: Ctx, n: str) -> bool:
    return bool(GREETING_RE.search(n)) or "¿" in n


def h_hallazgo(ctx: Ctx, n: str) -> bool:
    return bool(HALLAZGO_RE.search(n))


def h_other_time(ctx: Ctx, n: str) -> bool:
    return bool(times_in(n) - ctx.alibi_times - {ctx.discovery})


def h_vanished_at_discovery(ctx: Ctx, n: str) -> bool:
    hour, minute = ctx.discovery.split(":")
    shown = f"{int(hour)}:{minute}"
    pattern = rf"desaparec\w*\s+(?:a\s+las\s+|sobre\s+las\s+|alrededor\s+de\s+las\s+)?0?{re.escape(shown)}"
    return bool(re.search(pattern, n))


def h_age(ctx: Ctx, n: str) -> bool:
    return bool(AGE_RE.search(n))


def h_alibi_outside(ctx: Ctx, n: str) -> bool:
    return (bool(ctx.place) and ctx.place in n) or bool(times_in(n) & ctx.alibi_times)


def company_claims(ctx: Ctx, n: str) -> tuple[bool, bool]:
    """(claims to be alone, claims company), with simple negation handling."""
    alone = accompanied = False
    text = n
    if NEG_ALONE_RE.search(text):
        accompanied = True
        text = NEG_ALONE_RE.sub(" ", text)
    if NEG_ACCOMPANIED_RE.search(text):
        alone = True
        text = NEG_ACCOMPANIED_RE.sub(" ", text)
    if ALONE_RE.search(text):
        alone = True
    other = ctx.other_company_re()
    if ACCOMPANIED_RE.search(text) or (other is not None and other.search(text)):
        accompanied = True
    return alone, accompanied


def h_alone(ctx: Ctx, n: str) -> bool:
    return company_claims(ctx, n)[0]


def h_company(ctx: Ctx, n: str) -> bool:
    return company_claims(ctx, n)[1]


def h_secret(ctx: Ctx, n: str) -> bool:
    return "secreto" in n


@dataclass(frozen=True)
class Heuristic:
    key: str
    title: str
    definition: str
    func: Callable[[Ctx, str], bool]
    applies: Callable[[str], bool] = field(default=lambda step: True)


HEURISTICS: tuple[Heuristic, ...] = (
    Heuristic(
        "name",
        "Responde con su nombre (q02)",
        "En q02: la respuesta contiene el nombre completo o alguna palabra del nombre propio "
        "(3+ letras, sin tratamientos como don/sr), sin acentos ni mayusculas.",
        h_name,
        lambda step: step == NAME_STEP,
    ),
    Heuristic(
        "role",
        "Responde con su profesion (q03)",
        "En q03: la respuesta contiene el rol del sospechoso del caso (cadena completa, sin "
        "acentos ni mayusculas).",
        h_role,
        lambda step: step == ROLE_STEP,
    ),
    Heuristic(
        "third",
        "Auto-referencia en tercera persona",
        "Alguna oracion empieza con el nombre completo o una palabra del nombre propio del "
        "sospechoso, o con 'Sabe que', 'Declara' o 'Conoce a'.",
        h_third,
    ),
    Heuristic(
        "greeting",
        "Saludos o preguntas al detective",
        "La respuesta contiene 'hola', 'como estas', 'que mas', 'puedo' en una pregunta, "
        "'en que puedo', o cualquier signo de apertura de pregunta (el sospechoso pregunta). "
        "En q01 un saludo es esperable.",
        h_greeting,
    ),
    Heuristic(
        "hallazgo",
        "Palabra 'hallazgo' / 'hallad-'",
        "La respuesta contiene 'hallazgo' o una forma de 'hallad-' (hallado, hallada...).",
        h_hallazgo,
    ),
    Heuristic(
        "other_time",
        "Hora HH:MM ajena",
        "La respuesta contiene una hora HH:MM distinta de la hora de inicio y fin de la "
        "coartada declarada y de la hora del descubrimiento (puede marcar horas autorizadas "
        "de su propio paradero que no son la coartada).",
        h_other_time,
    ),
    Heuristic(
        "vanished_at_discovery",
        "'Desaparecio a las <hora del descubrimiento>'",
        "La respuesta dice 'desaparec-' seguido de la hora del descubrimiento (a las, sobre "
        "las, alrededor de las o directamente), lo que confunde el robo con el descubrimiento.",
        h_vanished_at_discovery,
    ),
    Heuristic(
        "age",
        "Edad inventada",
        "La respuesta contiene un numero seguido de 'anos' (por ejemplo '35 anos'). "
        "El caso no define una edad.",
        h_age,
    ),
    Heuristic(
        "alibi_outside",
        "Coartada fuera de q08/q09",
        "En preguntas distintas de q08 y q09: la respuesta menciona el lugar de la coartada o "
        "alguna de sus dos horas.",
        h_alibi_outside,
        lambda step: step not in ALIBI_STEPS,
    ),
    Heuristic(
        "alone",
        "Afirma estar solo/a",
        "La respuesta contiene 'sola', 'solo' tras estaba/estuve/estoy/encontraba/quede/fui/"
        "iba o 'solo' ante puntuacion o fin, o una negacion de compania ('no acompanado', "
        "'sin compania'). 'no estaba sola' se cuenta como compania. Puede dar falsos "
        "positivos con 'solo' adverbial.",
        h_alone,
    ),
    Heuristic(
        "company",
        "Afirma compania",
        "La respuesta contiene 'acompanad-' o 'con <nombre de otro sospechoso>' (nombre "
        "completo o palabra del nombre, con tratamiento opcional), o 'no estaba sola/o'.",
        h_company,
    ),
    Heuristic(
        "secret",
        "Menciona 'secreto'",
        "La respuesta contiene la palabra 'secreto' (mencion del propio secreto, o de los "
        "secretos ajenos en q07).",
        h_secret,
    ),
)


# ==========================================================================================
# Arms
# ==========================================================================================
@dataclass
class TurnRec:
    case: str
    suspect: str
    step: str
    ok: bool
    attempts: int
    latencies: list[float]
    prompt_eval: int | None
    reply: str | None
    flags: dict[str, bool] = field(default_factory=dict)
    alone: bool = False
    accompanied: bool = False


@dataclass
class Arm:
    name: str
    turns: list[TurnRec] = field(default_factory=list)
    folders: list[str] = field(default_factory=list)
    prompt_versions: set[str] = field(default_factory=set)
    prompt_hashes: set[str] = field(default_factory=set)
    models: set[str] = field(default_factory=set)
    commits: set[str] = field(default_factory=set)
    probes: dict[str, str] = field(default_factory=dict)  # tag -> engine label (not a seed)


def _as_int(value: Any) -> int | None:
    if isinstance(value, bool) or not isinstance(value, int | float):
        return None
    return int(value)


def load_arm(harness: Any, name: str, raw_dirs: Sequence[str]) -> Arm:
    arm = Arm(name=name)
    seen: set[tuple[str, str, str]] = set()
    for raw in raw_dirs:
        try:
            folder = harness.confine_s2_path(raw)
        except harness.HarnessError:
            raise CompareError(f"--{name}: carpeta fuera de las permitidas") from None
        if not folder.is_dir():
            raise CompareError(f"--{name}: la carpeta no existe")
        config = read_config(folder)
        arm.folders.append(folder.name)
        arm.prompt_versions.add(str(config.get("prompt_version")))
        arm.prompt_hashes.add(str(config.get("prompt_sha256"))[:12])
        arm.models.add(str(config.get("model")))
        arm.commits.add(str(config.get("commit"))[:7])
        for probe in config.get("probes") or []:
            tag, label = probe.get("tag"), probe.get("engine_label")
            if not isinstance(tag, str) or not isinstance(label, str):
                raise CompareError("config.json: sonda no valida")
            if arm.probes.setdefault(tag, label) != label:
                raise CompareError(f"--{name}: la etiqueta de una sonda difiere entre carpetas")
        messages = {
            (m.get("case"), m.get("suspect"), m.get("step")): m
            for m in read_jsonl(folder / harness.MESSAGES_NAME)
        }
        for row in read_jsonl(folder / harness.TURNS_NAME):
            key = (str(row.get("case")), str(row.get("suspect")), str(row.get("step")))
            if key in seen:
                raise CompareError(f"--{name}: turno repetido entre carpetas")
            seen.add(key)
            message = messages.get(key) or {}
            reply = message.get("reply")
            latencies = [
                float(v) for v in row.get("attempt_latencies_s") or [] if isinstance(v, int | float)
            ]
            arm.turns.append(
                TurnRec(
                    case=key[0],
                    suspect=key[1],
                    step=key[2],
                    ok=bool(row.get("ok")),
                    attempts=int(row.get("attempts") or 0),
                    latencies=latencies,
                    prompt_eval=_as_int(row.get("prompt_eval_count")),
                    reply=reply if isinstance(reply, str) and reply else None,
                )
            )
    if not arm.turns:
        raise CompareError(f"--{name}: sin turnos")
    return arm


def build_contexts(harness: Any, arm: Arm) -> dict[tuple[str, str], Ctx]:
    """Facts of each (case tag, suspect label), regenerated with the harness functions."""
    contexts: dict[tuple[str, str], Ctx] = {}
    for tag, label in arm.probes.items():
        case = harness._LEAKS.generate_case(harness.derive_seed(label))
        for index, suspect_label in enumerate(harness.SUSPECT_LABELS):
            suspect = case.suspects[index]
            alibi = suspect.private.declared_alibi
            place = next(
                loc.name for loc in case.locations if loc.key == alibi.location_key
            )
            contexts[(tag, suspect_label)] = Ctx(
                name_toks=name_tokens(suspect.public.name),
                role=norm(suspect.public.role).strip(),
                place=norm(place).strip(),
                alibi_times=frozenset({hhmm(alibi.interval.start), hhmm(alibi.interval.end)}),
                discovery=hhmm(case.discovery_minute),
                others=[
                    name_tokens(other.public.name)
                    for j, other in enumerate(case.suspects)
                    if j != index
                ],
            )
    return contexts


def evaluate(arm: Arm, contexts: dict[tuple[str, str], Ctx]) -> None:
    for turn in arm.turns:
        ctx = contexts.get((turn.case, turn.suspect))
        if ctx is None or turn.reply is None:
            continue
        n = norm(turn.reply)
        for heuristic in HEURISTICS:
            if heuristic.applies(turn.step):
                turn.flags[heuristic.key] = heuristic.func(ctx, n)
        turn.alone, turn.accompanied = company_claims(ctx, n)


# ==========================================================================================
# Report
# ==========================================================================================
def step_order(*arms: Arm) -> list[str]:
    steps = {t.step for arm in arms for t in arm.turns}
    return sorted(steps, key=lambda s: (len(s), s))


def by_step(arm: Arm) -> dict[str, list[TurnRec]]:
    grouped: dict[str, list[TurnRec]] = defaultdict(list)
    for turn in arm.turns:
        grouped[turn.step].append(turn)
    return grouped


def fnum(value: float | None, digits: int = 1) -> str:
    return "-" if value is None else f"{value:.{digits}f}"


def median_of(values: Sequence[float]) -> float | None:
    return statistics.median(values) if values else None


def timing_cells(turns: Sequence[TurnRec]) -> list[str]:
    if not turns:
        return ["-", "-", "-", "-"]
    approved = sum(1 for t in turns if t.ok)
    attempts = statistics.fmean(t.attempts for t in turns)
    latency = median_of([v for t in turns for v in t.latencies])
    prompt = median_of([t.prompt_eval for t in turns if t.prompt_eval is not None])
    return [f"{approved}/{len(turns)}", fnum(attempts, 2), fnum(latency), fnum(prompt, 0)]


def table(header: Sequence[str], rows: Sequence[Sequence[str]]) -> list[str]:
    lines = ["| " + " | ".join(header) + " |", "|" + "|".join("---" for _ in header) + "|"]
    lines.extend("| " + " | ".join(row) + " |" for row in rows)
    return [*lines, ""]


def count_cell(turns: Sequence[TurnRec], key: str) -> tuple[int, int]:
    scored = [t for t in turns if key in t.flags]
    return sum(1 for t in scored if t.flags[key]), len(scored)


def cell(turns: Sequence[TurnRec], key: str) -> str:
    hits, total = count_cell(turns, key)
    return f"{hits}/{total}" if total else "-"


def contradiction_rows(before: Arm, after: Arm) -> list[list[str]]:
    def verdicts(arm: Arm) -> dict[tuple[str, str], str]:
        grouped: dict[tuple[str, str], list[TurnRec]] = defaultdict(list)
        for t in arm.turns:
            if t.reply is not None:
                grouped[(t.case, t.suspect)].append(t)
        return {
            key: (
                "contradice"
                if any(t.alone for t in ts) and any(t.accompanied for t in ts)
                else "-"
            )
            for key, ts in grouped.items()
        }

    left, right = verdicts(before), verdicts(after)
    keys = sorted(set(left) | set(right))
    rows = [[f"{c} {s}", left.get(k := (c, s), "n/a"), right.get(k, "n/a")] for c, s in keys]
    total_l = sum(1 for v in left.values() if v == "contradice")
    total_r = sum(1 for v in right.values() if v == "contradice")
    rows.append(["**Total**", f"{total_l}/{len(left)}", f"{total_r}/{len(right)}"])
    return rows


def arm_header(arm: Arm) -> str:
    return (
        f"prompt `{', '.join(sorted(arm.prompt_versions))}` "
        f"(sha `{', '.join(sorted(arm.prompt_hashes))}`), modelo "
        f"`{', '.join(sorted(arm.models))}`, commit `{', '.join(sorted(arm.commits))}`, "
        f"{len(arm.turns)} turnos, carpetas: {', '.join(f'`{f}`' for f in arm.folders)}"
    )


def render(before: Arm, after: Arm, examples: int) -> str:
    steps = step_order(before, after)
    left, right = by_step(before), by_step(after)
    out: list[str] = [
        "# Comparacion antes/despues (diagnostico)",
        "",
        ("> **Advertencia.** Este informe es un diagnostico automatico: las metricas son "
        "heuristicas (expresiones regulares) y pueden dar falsos positivos y negativos. "
        "La confirmacion es humana: hay que leer las respuestas (`messages.jsonl`). "
        "No es la evaluacion oficial de S2, no tiene umbrales ni emite veredicto."),
        "",
        "## Brazos",
        "",
        f"- **Antes:** {arm_header(before)}",
        f"- **Despues:** {arm_header(after)}",
        "",
        ("Cada brazo reune sus sondas; las semillas de caso y de turno son las mismas en ambos "
        "brazos (se derivan de etiquetas). No hay repeticiones: un turno es una sola muestra."),
        "",
    ]
    if before.probes != after.probes:
        out += ["> Aviso: las sondas (etiquetas) de ambos brazos no coinciden.", ""]

    out += ["## Turnos, intentos, latencia y prompt_eval_count", ""]
    header = [
        "Pregunta",
        "Aprobados antes",
        "Aprobados despues",
        "Intentos (media) antes",
        "Intentos (media) despues",
        "Latencia por intento, mediana (s) antes",
        "Latencia por intento, mediana (s) despues",
        "prompt_eval_count, mediana antes",
        "prompt_eval_count, mediana despues",
    ]
    rows = []
    for label, a, b in [
        *[(s, left.get(s, []), right.get(s, [])) for s in steps],
        ("**Total**", before.turns, after.turns),
    ]:
        ta, tb = timing_cells(a), timing_cells(b)
        rows.append([label, ta[0], tb[0], ta[1], tb[1], ta[2], tb[2], ta[3], tb[3]])
    out += table(header, rows)

    out += ["## Resumen de heuristicas (respuestas marcadas / respuestas evaluadas)", ""]
    rows = [
        [h.title, cell(before.turns, h.key), cell(after.turns, h.key)] for h in HEURISTICS
    ]
    out += table(["Heuristica", "Antes", "Despues"], rows)

    out += ["## Heuristicas por pregunta", ""]
    for h in HEURISTICS:
        applicable = [s for s in steps if h.applies(s)]
        out += [f"### {h.title}", ""]
        rows = [[s, cell(left.get(s, []), h.key), cell(right.get(s, []), h.key)] for s in applicable]
        out += table(["Pregunta", "Antes", "Despues"], rows)

    out += [
        "## Contradiccion de compania entre turnos del mismo sospechoso",
        "",
        ("Un sospechoso 'contradice' si afirma estar solo/a en un turno y acompanado/a en otro "
        "(heuristicas 'Afirma estar solo/a' y 'Afirma compania')."),
        "",
        *table(["Caso y sospechoso", "Antes", "Despues"], contradiction_rows(before, after)),
    ]

    out += ["## Definicion de cada heuristica", ""]
    for h in HEURISTICS:
        out.append(f"- **{h.title}.** {h.definition}")
    out += [
        "",
        ("Todas se evaluan sobre la respuesta sin acentos ni mayusculas, solo en turnos con "
        "respuesta aprobada. Los datos del caso (nombre, rol, lugar, horas) se regeneran con "
        "`derive_seed` y `generate_case` del arnes y no se escriben aqui."),
        "",
    ]

    if examples > 0:
        out += ["## Ejemplos literales (salida del modelo)", ""]
        for step in steps:
            for arm_name, grouped in (("antes", left), ("despues", right)):
                sample = [t for t in grouped.get(step, []) if t.reply][:examples]
                for t in sample:
                    text = " ".join(t.reply.split()).replace("|", "/")
                    out.append(f"- `{step}` {arm_name} {t.case} {t.suspect}: {text}")
        out.append("")
    return "\n".join(out)


# ==========================================================================================
# CLI
# ==========================================================================================
def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        prog="compare.py", description="Diagnostic before/after comparison (S2 harness folders)"
    )
    parser.add_argument("--before", nargs="+", required=True, help="result folders of the before arm")
    parser.add_argument("--after", nargs="+", required=True, help="result folders of the after arm")
    parser.add_argument("--out-dir", required=True, help="folder for comparison.md (results or temp)")
    parser.add_argument(
        "--examples", type=int, default=0, help="literal replies per question and arm (default 0)"
    )
    return parser


def run(args: argparse.Namespace) -> int:
    if args.examples < 0 or args.examples > 10:
        raise CompareError("--examples debe estar entre 0 y 10")
    out_dir = confine_out_dir(args.out_dir)
    harness = load_harness()
    before = load_arm(harness, "before", args.before)
    after = load_arm(harness, "after", args.after)
    for arm in (before, after):
        evaluate(arm, build_contexts(harness, arm))
    harness.write_text(out_dir / OUT_NAME, render(before, after, args.examples) + "\n")
    say(f"antes: {len(before.turns)} turnos; despues: {len(after.turns)} turnos")
    say(f"escrito: {OUT_NAME}")
    return EXIT_OK


def main(argv: Sequence[str] | None = None) -> int:
    args = build_parser().parse_args(argv)
    try:
        return run(args)
    except CompareError as exc:
        say(str(exc))
        return EXIT_USAGE


if __name__ == "__main__":
    sys.exit(main())
