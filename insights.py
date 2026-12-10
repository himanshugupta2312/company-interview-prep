"""Question ranking and prep-path generation.

Everything here works on the question dictionaries produced by ``app.py``.
"""

from __future__ import annotations

import re
from collections import defaultdict
from typing import Iterable

# Higher weight = more recent. Upstream frequencies are normalised to 0-100 inside
# each company/window file, so they can be blended directly.
WINDOW_BONUS = {"Last 30 days": 0.5, "Last 3 months": 0.25}

# First match wins, so specific patterns come before broad ones.
PATTERNS: tuple[tuple[str, str, frozenset[str]], ...] = (
    ("dp", "Dynamic programming", frozenset({"Dynamic Programming", "Memoization", "Knapsack Problem", "DP on Trees"})),
    ("graphs", "Graphs & grids", frozenset({"Graph Theory", "Union-Find", "Topological Sort", "Shortest Path", "Directed Acyclic Graph", "Breadth-First Search", "Depth-First Search", "Matrix"})),
    ("trees", "Trees & tries", frozenset({"Tree", "Binary Tree", "Binary Search Tree", "Trie"})),
    ("backtracking", "Backtracking", frozenset({"Backtracking", "Bitmask"})),
    ("binary-search", "Binary search", frozenset({"Binary Search"})),
    ("windows", "Two pointers & sliding window", frozenset({"Two Pointers", "Sliding Window"})),
    ("linked-list", "Linked lists", frozenset({"Linked List", "Doubly-Linked List"})),
    ("stack-heap", "Stacks, queues & heaps", frozenset({"Stack", "Monotonic Stack", "Monotonic Queue", "Queue", "Heap (Priority Queue)"})),
    ("design", "Data-structure design", frozenset({"Design", "Data Stream", "Iterator", "Ordered Set"})),
    ("greedy", "Greedy & intervals", frozenset({"Greedy"})),
    ("math-bits", "Math & bit tricks", frozenset({"Math", "Bit Manipulation", "Number Theory", "Geometry", "Combinatorics"})),
    ("arrays", "Arrays, strings & hashing", frozenset({"Array", "String", "Hash Table", "Sorting", "Prefix Sum", "Counting"})),  # also the fallback
)
# Learning order for the plan: foundations first, dp/graphs last.
PATTERN_ORDER = ("arrays", "windows", "binary-search", "linked-list", "stack-heap", "trees",
                 "greedy", "backtracking", "graphs", "dp", "design", "math-bits")
PATTERN_LABELS = {key: label for key, label, _ in PATTERNS}
MAX_PER_PATTERN = 6
CANONICAL_BONUS = 0.3
CORE_PATTERNS = frozenset({"arrays", "windows", "binary-search", "trees", "graphs", "dp"})

# difficulty mix (easy, medium, hard), system-design count, behavioral count,
# and the share of study time that goes to coding.
LEVELS = {
    "junior": {"mix": (0.40, 0.50, 0.10), "design": 0, "behavioral": 6, "coding_share": 0.90},
    "mid": {"mix": (0.20, 0.60, 0.20), "design": 2, "behavioral": 6, "coding_share": 0.75},
    "senior": {"mix": (0.10, 0.60, 0.30), "design": 4, "behavioral": 8, "coding_share": 0.60},
    "staff": {"mix": (0.05, 0.55, 0.40), "design": 6, "behavioral": 8, "coding_share": 0.50},
}
CORE_DESIGN_ORDER = ("rate limiter", "url shortener", "news feed", "chat", "key-value", "notification",
                     "web crawler", "message queue", "autocomplete", "youtube")
MINUTES_PER_QUESTION = 45


def normalize_title(title: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", title.casefold()).strip()


def _slug(url: str) -> str:
    match = re.search(r"leetcode\.com/problems/([a-z0-9-]+)", url or "", re.IGNORECASE)
    return match.group(1).casefold() if match else ""


def all_time_frequency(question: dict) -> float:
    value = question.get("window_freq", {}).get("All time")
    if value is None:
        try:
            value = float(question.get("frequency") or 0)
        except ValueError:
            value = 0.0
    return float(value)


def score(question: dict) -> float:
    """All-time frequency, nudged up when the question is in the recent lists."""
    windows = question.get("window_freq", {})
    return all_time_frequency(question) + sum(
        bonus * windows.get(window, 0.0) for window, bonus in WINDOW_BONUS.items()
    )


def annotate_questions(leetcode: list[dict]) -> None:
    """Add cross-company popularity and a 'trending' flag to each question in place."""
    by_link: dict[str, list[tuple[str, float]]] = defaultdict(list)
    for question in leetcode:
        by_link[_slug(question["link"]) or normalize_title(question["title"])].append(
            (question["company"], all_time_frequency(question))
        )
    for question in leetcode:
        askers = sorted(
            by_link[_slug(question["link"]) or normalize_title(question["title"])],
            key=lambda pair: -pair[1],
        )
        question["company_count"] = len(askers)
        question["asked_by"] = [name for name, _ in askers if name != question["company"]][:4]
        question["trending"] = "Last 30 days" in question.get("time_windows", [])


# A topic tag counts for more in a specific pattern than in the broad arrays bucket,
# so "Array, Hash Table" stays in arrays but "Array, Dynamic Programming" is DP.
PATTERN_WEIGHT = {"arrays": 1.0, "backtracking": 2.0}


def pattern_of(question: dict) -> str:
    topics = set(question.get("topics", []))
    best, best_score = "arrays", 0.0
    for key, _, members in PATTERNS:  # earlier patterns win ties
        matched = len(topics & members) * PATTERN_WEIGHT.get(key, 1.5)
        if matched > best_score:
            best, best_score = key, matched
    return best


def _allocate(weights: dict[str, float], budget: int, cap: int = MAX_PER_PATTERN,
              keep_all: bool = False) -> dict[str, int]:
    """Split ``budget`` questions across patterns in proportion to ``weights``."""
    total = sum(weights.values())
    if not total:
        return {}
    ideal = {key: budget * w / total for key, w in weights.items()}
    # Skip patterns that would get less than ~half a question, unless budget is generous.
    # Topics the user picked are always kept.
    chosen = ideal if keep_all else {key: v for key, v in ideal.items() if v >= 0.5} or ideal
    alloc = {key: min(cap, max(1, int(v))) for key, v in chosen.items()}
    while sum(alloc.values()) < budget:
        candidates = [k for k in alloc if alloc[k] < cap]
        if not candidates:
            break
        alloc[max(candidates, key=lambda k: ideal[k] - alloc[k])] += 1
    # Coverage guarantee: the core patterns get at least two questions on a normal budget.
    if budget >= 20:
        for key in CORE_PATTERNS & weights.keys():
            alloc[key] = max(2, alloc.get(key, 0))
    while sum(alloc.values()) > budget:
        floor = 2 if budget >= 20 else 1
        candidates = [k for k in alloc if alloc[k] > (floor if k in CORE_PATTERNS else 1)] or list(alloc)
        victim = min(candidates, key=lambda k: ideal[k] - alloc[k])
        alloc[victim] -= 1
        if not alloc[victim]:
            del alloc[victim]
    return alloc


def _pick(candidates: list[dict], count: int, mix: tuple[float, float, float]) -> list[dict]:
    """Top-scoring questions, steered toward the difficulty mix, easiest first."""
    ranked = sorted(candidates, key=lambda q: -q["_score"])
    quotas = {"Easy": round(count * mix[0]), "Medium": round(count * mix[1])}
    quotas["Hard"] = max(0, count - sum(quotas.values()))
    chosen: list[dict] = []
    for difficulty, quota in quotas.items():
        chosen += [q for q in ranked if q["difficulty"] == difficulty][:quota]
    for question in ranked:  # backfill when a difficulty has too few questions
        if len(chosen) >= count:
            break
        if question not in chosen:
            chosen.append(question)
    order = {"Easy": 0, "Medium": 1, "Hard": 2}
    return sorted(chosen[:count], key=lambda q: (order.get(q["difficulty"], 1), -q["_score"]))


def _candidates(leetcode: list[dict], company: str | None) -> list[dict]:
    """Coding candidates. Without a company, merge all companies' lists by popularity."""
    pool = [q for q in leetcode if "Database" not in q.get("topics", []) and q.get("link")]
    if company:
        # Questions many companies ask are the safer investment than one-off hard problems.
        return [
            {**q, "_score": score(q) + CANONICAL_BONUS * min(q.get("company_count", 1), 100)}
            for q in pool
            if q["company"].casefold() == company.casefold()
        ]
    merged: dict[str, dict] = {}
    for question in pool:
        key = _slug(question["link"]) or normalize_title(question["title"])
        entry = merged.setdefault(key, {**question, "_score": 0.0, "company": None})
        entry["_score"] += score(question)
    return list(merged.values())


def _design_order(question: dict, keywords: tuple[str, ...]) -> tuple[int, int, str]:
    text = question["search_text"]
    relevant = 0 if keywords and any(word in text for word in keywords) else 1
    core = next((i for i, word in enumerate(CORE_DESIGN_ORDER) if word in text), len(CORE_DESIGN_ORDER))
    return relevant, core, question["title"].casefold()


def build_path(
    leetcode: list[dict],
    general: list[dict],
    *,
    company: str | None,
    level: str,
    weeks: int,
    hours_per_week: int,
    role_keywords: tuple[str, ...] = (),
    topics: tuple[str, ...] = (),
) -> dict:
    config = LEVELS[level]
    weeks = min(12, max(1, weeks))
    hours_per_week = min(40, max(2, hours_per_week))
    total_hours = weeks * hours_per_week
    budget = min(60, max(12, round(total_hours * config["coding_share"] * 60 / MINUTES_PER_QUESTION)))

    candidates = _candidates(leetcode, company)
    if not candidates:
        raise ValueError("No coding questions are available for that company.")
    by_pattern: dict[str, list[dict]] = defaultdict(list)
    for question in candidates:
        by_pattern[pattern_of(question)].append(question)
    if topics:
        by_pattern = {key: qs for key, qs in by_pattern.items() if key in topics}
        if not by_pattern:
            raise ValueError("No coding questions in the selected topics for that company.")
    weights = {key: sum(q["_score"] for q in qs) for key, qs in by_pattern.items()}
    # With only a few topics selected, each one may take more than the usual cap.
    cap = max(MAX_PER_PATTERN, -(-budget // len(by_pattern)))
    allocation = _allocate(weights, budget, cap, keep_all=bool(topics))

    patterns = []
    for key in sorted(allocation, key=lambda k: PATTERN_ORDER.index(k) if k in PATTERN_ORDER else 99):
        picked = _pick(by_pattern[key], allocation[key], config["mix"])
        share = weights[key] / sum(weights.values())
        patterns.append({
            "pattern": key,
            "label": PATTERN_LABELS[key],
            "share": round(share * 100),
            "questions": [_public(q) for q in picked],
        })

    design = sorted((q for q in general if q["type"] == "system-design"),
                    key=lambda q: _design_order(q, role_keywords))
    # The first three upstream notes are fundamentals, not interview questions.
    design = [q for q in design if not re.match(r"^(chapter \d+:\s*)?(scale from zero|back-of-the-envelope|a framework for system design)", q["title"].strip(), re.I)]
    behavioral = [q for q in general if q["type"] == "behavioral"][: config["behavioral"]]
    design_picks = design[: config["design"]]

    weekly = _schedule(patterns, design_picks, behavioral, weeks)
    questions_total = sum(len(p["questions"]) for p in patterns)
    return {
        "company": company,
        "level": level,
        "weeks": weeks,
        "hours_per_week": hours_per_week,
        "coding_count": questions_total,
        "design_count": len(design_picks),
        "behavioral_count": len(behavioral),
        "patterns": patterns,
        "weekly_plan": weekly,
        "notes": _notes(company, level, questions_total),
    }


def _public(question: dict) -> dict:
    return {
        "title": question["title"],
        "difficulty": question["difficulty"],
        "link": question["link"],
        "topics": question.get("topics", [])[:3],
        "frequency": round(all_time_frequency(question), 1),
        "trending": bool(question.get("trending")),
        "company_count": question.get("company_count", 1),
        "asked_by": question.get("asked_by", []),
    }


def _schedule(patterns: list[dict], design: list[dict], behavioral: list[dict], weeks: int) -> list[dict]:
    """Spread coding across the weeks, keep the final week for mocks when there is room."""
    coding_weeks = weeks - 1 if weeks >= 3 else weeks
    flat = [(p["label"], q) for p in patterns for q in p["questions"]]
    plan = [{"week": i + 1, "focus": "", "coding": [], "other": []} for i in range(weeks)]
    per_week = -(-len(flat) // coding_weeks)
    for index, (label, question) in enumerate(flat):
        plan[min(index // per_week, coding_weeks - 1)]["coding"].append({"pattern": label, **question})
    for week in plan:
        labels = list(dict.fromkeys(item["pattern"] for item in week["coding"]))
        week["focus"] = ", ".join(labels[:3]) if labels else "Mock interviews & review"
    later = plan[max(0, weeks - max(1, -(-weeks // 2))):]
    for index, question in enumerate(design):
        later[index % len(later)]["other"].append({"kind": "System design", "title": question["title"], "link": question["link"]})
    for index, question in enumerate(behavioral):
        plan[index % weeks]["other"].append({"kind": "Behavioral", "title": question["title"], "link": ""})
    plan[-1]["other"].append({"kind": "Mock", "title": "Do a timed mock interview and redo the two questions you struggled with most", "link": ""})
    return plan


def _notes(company: str | None, level: str, coding_count: int) -> list[str]:
    notes = [
        f"{coding_count} coding questions, chosen by how often "
        + (f"{company} asks them" if company else "companies ask them")
        + ", with the most recent lists weighted higher.",
        "Solve each one without hints first, then redo any you could not finish in 30 minutes a few days later.",
    ]
    if not company:
        notes.append("No company selected: this is a general path built from questions many companies ask.")
    if level in ("senior", "staff"):
        notes.append("At this level, system design and behavioral rounds usually carry more weight than extra coding practice.")
    return notes
