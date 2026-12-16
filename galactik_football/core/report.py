"""AI match report (Arabic + English) grounded ONLY on stats.json, at zero cost.

Providers (all free; see configs/default.yaml -> report):
  - template : no AI, deterministic text filled from the stats (offline, always works)
  - groq / gemini / openrouter : free API keys, OpenAI-compatible chat endpoint
  - ollama : a local model on this machine (offline, slow on a CPU laptop)

Safety net: every number written in an AI report must exist in the facts given to it.
If not, the model gets the list of invented numbers and rewrites; after `max_retries` failed
attempts the template report is used instead, so a report is always produced and never
contains a made-up number.
"""

from __future__ import annotations

import json
import logging
import os
import re
from collections.abc import Callable
from typing import Any

log = logging.getLogger(__name__)

ChatFn = Callable[[list[dict[str, str]]], str]

ARABIC_DIGITS = str.maketrans("٠١٢٣٤٥٦٧٨٩٫", "0123456789.")
NUMBER_RE = re.compile(r"(?<![\w.])-?\d+(?:[.,]\d+)?(?![\w])")
LIST_MARKER_RE = re.compile(r"^\s*(?:\d+[.)]|#+)\s", re.MULTILINE)

TEAM_NAMES = {"ar": ("الفريق الأول", "الفريق الثاني"), "en": ("Team A", "Team B")}


# ----------------------------------------------------------------------------- facts


def build_facts(
    stats: dict[str, Any],
    min_visible_s: float = 5.0,
    top_n: int = 5,
    team_names: tuple[str, str] | None = None,
) -> dict[str, Any]:
    """The only information the report may use: a small, clean subset of stats.json.

    Left out on purpose: track counts (an ID switch counts a player twice) and the formation
    label (unreliable with a moving broadcast camera).
    """
    meta = stats["meta"]
    names = team_names or ("team_0", "team_1")
    teams = {}
    for t in (0, 1):
        src = stats["teams"][f"team_{t}"]
        passes = src.get("passes") or {}
        shape = src.get("shape_avg") or {}
        teams[names[t]] = {
            k: v
            for k, v in {
                "possession_pct": src.get("possession_pct"),
                "passes_completed": passes.get("completed"),
                "passes_attempted": passes.get("attempted"),
                "pass_accuracy_pct": passes.get("accuracy_pct"),
                "avg_pass_length_m": passes.get("avg_length_m"),
                "total_distance_m": src.get("total_distance_m"),
                "sprints": src.get("sprints"),
                "shots": src.get("shots"),
                "avg_width_m": shape.get("width_m"),
                "avg_depth_m": shape.get("depth_m"),
                "attacks_towards": src.get("attacks_towards"),
            }.items()
            if v is not None
        }
    players = [p for p in stats.get("players", []) if (p.get("visible_s") or 0) >= min_visible_s]

    def top(key: str) -> list[dict[str, Any]]:
        ranked = sorted((p for p in players if p.get(key)), key=lambda p: -p[key])[:top_n]
        return [
            {"id": p["id"], "team": names[p["team"]], key: p[key], "visible_s": p["visible_s"]}
            for p in ranked
        ]

    return {
        "match": {
            "duration_analyzed_s": meta.get("duration_analyzed_s"),
            "camera": "broadcast" if meta["pitch"]["source"] == "keypoints" else "fixed",
        },
        "teams": teams,
        "top_distance": top("distance_m"),
        "top_speed": top("top_speed_kmh"),
        "most_touches": top("touches"),
        "most_passes_completed": top("passes_completed"),
        "space_control_pct": (
            {
                names[0]: stats["space_control_pct"]["team_0"],
                names[1]: stats["space_control_pct"]["team_1"],
            }
            if stats.get("space_control_pct")
            else None
        ),  # fmt: skip
        "caveats": [
            "Player numbers are tracking IDs, not shirt numbers.",
            "Physical stats only cover the time each player was visible on camera.",
            "Short clip: no goals, cards or substitutions are known.",
        ],
    }


# ----------------------------------------------------------------------------- numbers


def numbers_in(text: str) -> list[float]:
    """All numbers written in a text (Arabic-Indic digits too), list markers excluded."""
    text = LIST_MARKER_RE.sub(" ", text.translate(ARABIC_DIGITS))
    out = []
    for m in NUMBER_RE.findall(text):
        try:
            out.append(float(m.replace(",", ".")))
        except ValueError:
            continue
    return out


def allowed_numbers(facts: Any) -> set[float]:
    """Every number in the facts, plus its common roundings (93.04 -> 93.0, 93)."""
    vals: set[float] = set()

    def walk(x: Any) -> None:
        if isinstance(x, bool):
            return
        if isinstance(x, int | float):
            vals.update({float(x), round(float(x), 1), float(round(float(x)))})
        elif isinstance(x, dict):
            for v in x.values():
                walk(v)
        elif isinstance(x, list | tuple):
            for v in x:
                walk(v)
        elif isinstance(x, str):
            vals.update(numbers_in(x))

    walk(facts)
    return vals


def invented_numbers(text: str, facts: Any, always_ok: set[float] | None = None) -> list[float]:
    """Numbers in the text that are not in the facts (`always_ok`: e.g. 0, 1, 2 used in prose)."""
    ok = allowed_numbers(facts) | (always_ok or set())
    return sorted({n for n in numbers_in(text) if n not in ok and round(n, 1) not in ok})


FORBIDDEN_RE = re.compile(
    r"\bgoals?\b(?!\s*-?keep)|\bscored?\b|\bscoreline\b"
    r"|\b(?:yellow|red) cards?\b|\bpenalt(?:y|ies)\b"
    r"|هدف|أهداف|اهداف|سجّل|سجل|كارت|بطاقة|ضربة جزاء|بلنتي|النتيجة",
    re.IGNORECASE,
)


def forbidden_claims(text: str) -> list[str]:
    """Event words the data cannot support (goals, cards, penalties, the score)."""
    return sorted({m.group(0).lower() for m in FORBIDDEN_RE.finditer(text)})


# ----------------------------------------------------------------------------- prompt


SECTIONS = {
    "ar": [
        "ملخص الماتش",
        "الاستحواذ والسيطرة",
        "أبرز اللاعبين",
        "الأرقام البدنية",
        "ملاحظات تكتيكية",
        "أهم الأرقام",
    ],
    "en": [
        "Summary",
        "Possession & control",
        "Standout players",
        "Physical numbers",
        "Tactical notes",
        "Key numbers",
    ],
}


def build_messages(facts: dict[str, Any], lang: str) -> list[dict[str, str]]:
    sections = "\n".join(f"## {s}" for s in SECTIONS[lang])
    if lang == "ar":
        style = (
            "اكتب بالعربية الفصحى البسيطة بنبرة معلّق رياضي خفيفة (ممكن لمسة مصرية بسيطة). "
            "اكتب الأرقام بالأرقام الإنجليزية 0-9."
        )
    else:
        style = "Write in English, in a lively but factual sports-commentator tone."
    system = (
        "You are a football analyst writing a short match report from tracking data.\n"
        "STRICT RULES:\n"
        "1. Use ONLY the facts in the JSON. Never invent goals, cards, scores, names, minutes "
        "or any number that is not in the JSON.\n"
        "2. Players are referred to as 'player #ID' (tracking IDs, not shirt numbers).\n"
        "3. Copy numbers exactly as given (you may round to whole numbers). Do not compute new "
        "numbers (no sums, differences or averages of your own).\n"
        "4. If something is not in the facts, do not mention it.\n"
        "5. Mention once that physical stats only cover the time players were on camera.\n"
        f"6. {style}\n"
        "7. Markdown, these sections in this order, 2-4 sentences each, the last one a table:\n"
        f"{sections}"
    )
    user = "Facts (JSON):\n" + json.dumps(facts, ensure_ascii=False, indent=1)
    return [{"role": "system", "content": system}, {"role": "user", "content": user}]


# ----------------------------------------------------------------------------- providers


def read_secret(name: str) -> str:
    """Environment variable, else a KEY=VALUE line in the project's .env (gitignored)."""
    if os.environ.get(name):
        return os.environ[name]
    from galactik_football.core.config import PROJECT_ROOT

    env = PROJECT_ROOT / ".env"
    if env.exists():
        for line in env.read_text(encoding="utf-8-sig").splitlines():
            k, sep, v = line.partition("=")
            if sep and k.strip() == name:
                return v.strip().strip('"').strip("'")
    return ""


def make_chat(cfg: dict[str, Any]) -> ChatFn | None:
    """OpenAI-compatible chat function for the configured provider, or None (template)."""
    name = cfg["provider"]
    if name in (None, "", "none", "template"):
        return None
    p = cfg["providers"][name]
    key = read_secret(p["api_key_env"]) if p.get("api_key_env") else "none"
    if not key:
        log.warning("report: %s selected but %s is not set -> template report", name,
                    p["api_key_env"])  # fmt: skip
        return None
    url = p["base_url"].rstrip("/") + "/chat/completions"

    def chat(messages: list[dict[str, str]]) -> str:
        import requests

        r = requests.post(
            url,
            headers={"Authorization": f"Bearer {key}", "Content-Type": "application/json"},
            json={"model": p["model"], "messages": messages, "temperature": cfg["temperature"]},
            timeout=cfg["timeout_s"],
        )
        r.raise_for_status()
        return r.json()["choices"][0]["message"]["content"]

    return chat


# ----------------------------------------------------------------------------- template


def template_report(facts: dict[str, Any], lang: str) -> str:
    """Deterministic report from the facts only: no AI, always correct, never invents."""
    a, b = list(facts["teams"])
    ta, tb = facts["teams"][a], facts["teams"][b]
    dur = facts["match"].get("duration_analyzed_s")
    lead = a if ta.get("possession_pct", 0) >= tb.get("possession_pct", 0) else b
    lp = facts["teams"][lead].get("possession_pct")

    def g(d: dict, k: str) -> Any:
        v = d.get(k)
        return "-" if v is None else v

    def first(key: str) -> dict[str, Any] | None:
        return facts[key][0] if facts.get(key) else None

    dist, speed, touch = first("top_distance"), first("top_speed"), first("most_touches")
    sc = facts.get("space_control_pct") or {}
    s = SECTIONS[lang]
    if lang == "ar":
        lines = [
            f"## {s[0]}",
            f"تحليل {dur} ثانية من الماتش. {lead} كان صاحب الكورة أغلب الوقت بنسبة استحواذ {lp}%.",
            f"## {s[1]}",
            f"{a}: استحواذ {g(ta, 'possession_pct')}% و{g(ta, 'passes_completed')} تمريرة صحيحة "
            f"من {g(ta, 'passes_attempted')}. {b}: استحواذ {g(tb, 'possession_pct')}% "
            f"و{g(tb, 'passes_completed')} تمريرة صحيحة من {g(tb, 'passes_attempted')}.",
        ]
        if sc:
            lines.append(f"السيطرة على المساحة: {a} {sc.get(a)}% مقابل {b} {sc.get(b)}%.")
        lines.append(f"## {s[2]}")
        if dist:
            lines.append(f"- اللاعب #{dist['id']} ({dist['team']}): أكتر مسافة، "
                         f"{dist['distance_m']} متر.")  # fmt: skip
        if speed:
            lines.append(f"- اللاعب #{speed['id']} ({speed['team']}): أعلى سرعة، "
                         f"{speed['top_speed_kmh']} كم/س.")  # fmt: skip
        if touch:
            lines.append(f"- اللاعب #{touch['id']} ({touch['team']}): أكتر لمسات، "
                         f"{touch['touches']}.")  # fmt: skip
        lines += [
            f"## {s[3]}",
            f"المسافة الكلية: {a} {g(ta, 'total_distance_m')} متر، {b} "
            f"{g(tb, 'total_distance_m')} متر. السبرنتات: {a} {g(ta, 'sprints')}، "
            f"{b} {g(tb, 'sprints')}. الأرقام دي محسوبة على الوقت اللي اللاعيبة كانوا ظاهرين "
            "فيه في الكاميرا بس.",
            f"## {s[4]}",
            f"متوسط عرض {a} {g(ta, 'avg_width_m')} متر وعمقه {g(ta, 'avg_depth_m')} متر، "
            f"و{b} عرضه {g(tb, 'avg_width_m')} متر وعمقه {g(tb, 'avg_depth_m')} متر.",
            f"## {s[5]}",
            f"| | {a} | {b} |",
            "|---|---|---|",
        ]
        rows = [("الاستحواذ %", "possession_pct"), ("تمريرات صحيحة", "passes_completed"),
                ("دقة التمرير %", "pass_accuracy_pct"), ("المسافة (م)", "total_distance_m"),
                ("سبرنت", "sprints"), ("تسديدات", "shots")]  # fmt: skip
    else:
        lines = [
            f"## {s[0]}",
            f"{dur} seconds analyzed. {lead} had the ball most of the time with {lp}% possession.",
            f"## {s[1]}",
            f"{a}: {g(ta, 'possession_pct')}% possession, {g(ta, 'passes_completed')} of "
            f"{g(ta, 'passes_attempted')} passes completed. {b}: {g(tb, 'possession_pct')}% "
            f"possession, {g(tb, 'passes_completed')} of {g(tb, 'passes_attempted')} passes "
            "completed.",
        ]
        if sc:
            lines.append(f"Space control: {a} {sc.get(a)}% vs {b} {sc.get(b)}%.")
        lines.append(f"## {s[2]}")
        if dist:
            lines.append(f"- Player #{dist['id']} ({dist['team']}): most distance, "
                         f"{dist['distance_m']} m.")  # fmt: skip
        if speed:
            lines.append(f"- Player #{speed['id']} ({speed['team']}): top speed, "
                         f"{speed['top_speed_kmh']} km/h.")  # fmt: skip
        if touch:
            lines.append(f"- Player #{touch['id']} ({touch['team']}): most touches, "
                         f"{touch['touches']}.")  # fmt: skip
        lines += [
            f"## {s[3]}",
            f"Total distance: {a} {g(ta, 'total_distance_m')} m, {b} "
            f"{g(tb, 'total_distance_m')} m. Sprints: {a} {g(ta, 'sprints')}, {b} "
            f"{g(tb, 'sprints')}. Physical numbers only cover the time players were on camera.",
            f"## {s[4]}",
            f"{a} averaged {g(ta, 'avg_width_m')} m wide and {g(ta, 'avg_depth_m')} m deep; "
            f"{b} {g(tb, 'avg_width_m')} m wide and {g(tb, 'avg_depth_m')} m deep.",
            f"## {s[5]}",
            f"| | {a} | {b} |",
            "|---|---|---|",
        ]
        rows = [("Possession %", "possession_pct"), ("Passes completed", "passes_completed"),
                ("Pass accuracy %", "pass_accuracy_pct"), ("Distance (m)", "total_distance_m"),
                ("Sprints", "sprints"), ("Shots", "shots")]  # fmt: skip
    lines += [f"| {label} | {g(ta, k)} | {g(tb, k)} |" for label, k in rows]
    return "\n".join(lines) + "\n"


# ----------------------------------------------------------------------------- main entry


def generate_report(
    stats: dict[str, Any], lang: str, cfg: dict[str, Any], chat: ChatFn | None = None
) -> tuple[str, dict[str, Any]]:
    """(markdown, info). Uses `chat` (or the configured provider); validates every number."""
    facts = build_facts(stats, cfg["min_visible_s"], cfg["top_players"], TEAM_NAMES[lang])
    chat = chat if chat is not None else make_chat(cfg)
    always_ok = {float(v) for v in cfg["always_ok_numbers"]}
    info: dict[str, Any] = {"provider": cfg["provider"] if chat else "template", "attempts": 0}
    if chat is None:
        return template_report(facts, lang), info
    messages = build_messages(facts, lang)
    for attempt in range(1, cfg["max_retries"] + 2):
        info["attempts"] = attempt
        try:
            text = chat(messages)
        except Exception as e:  # network / quota / bad key: never block the pipeline
            log.warning("report: provider error (%s) -> template report", e)
            info.update(provider="template", error=str(e))
            return template_report(facts, lang), info
        bad = invented_numbers(text, facts, always_ok)
        claims = forbidden_claims(text)
        if not bad and not claims:
            return text.strip() + "\n", info
        log.warning("report: attempt %d invented %s %s, retrying", attempt, bad, claims)
        problems = []
        if bad:
            problems.append(
                "these numbers are NOT in the facts: " + ", ".join(f"{n:g}" for n in bad)
            )
        if claims:
            problems.append("goals, cards, penalties and the score are unknown; remove: "
                            + ", ".join(claims))  # fmt: skip
        messages = [*messages, {"role": "assistant", "content": text}, {"role": "user", "content": (
            "Problems: " + "; ".join(problems)
            + ". Rewrite the whole report using only the facts in the JSON."
        )}]  # fmt: skip
    info.update(provider="template", fallback="invented content after retries")
    return template_report(facts, lang), info
