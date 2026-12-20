"""Review the P0.4 documents only. No agent, product, parser or project execution."""
from pathlib import Path
import re
from time import perf_counter

DOCS = Path(__file__).resolve().parents[2]
BOOK = DOCS / "acceptance"


def require(condition, reason):
    if not condition:
        raise ValueError(reason)


def records(text, width):
    result = {}
    for line in text.splitlines():
        if not line.startswith("| Q"):
            continue
        row = [part.strip() for part in line.strip("|").split("|")]
        require(len(row) == width and all(row), f"Incomplete fields for {row[0]}")
        require(row[0] not in result, f"Duplicate {row[0]}")
        result[row[0]] = row[1:]
    return result


def check(questions, key):
    q, k = records(questions, 2), records(key, 5)
    ids = {f"Q{i:02d}" for i in range(1, 27)}
    require(q.keys() == k.keys() == ids, "Question/key mismatch for v1")
    require(len({v[0] for v in q.values()}) == len(ids), "Duplicate prompt")
    require(not re.search(r"answer-key|fixtures\.md|RESULTS\.md|\b[HF]\d\d\b", questions, re.I),
            "Evaluator material referenced from questions")
    for number in range(1, 13):
        require(k[f"Q{number:02d}"][0].startswith(f"H{number:02d},"),
                f"Wrong history input for Q{number:02d}")
    facts = set(re.findall(r"\bF\d\d\b", " ".join(row[2] for row in k.values())))
    require(facts == {f"F{i:02d}" for i in range(1, 13)}, "Evidence mapping incomplete")
    return ids, facts


def main():
    started = perf_counter()
    prompts = (BOOK / "questions.md").read_text(encoding="utf8")
    answers = (BOOK / "answer-key.md").read_text(encoding="utf8")
    ids, facts = check(prompts, answers)
    fixture = (DOCS / "fixtures.md").read_text(encoding="utf8")
    roadmap = (DOCS.parent / "ROADMAP.md").read_text(encoding="utf8")
    require(facts <= set(re.findall(r"\bF\d\d\b", fixture)), "Unknown fixture fact")
    require(set(re.findall(r"^\| (H\d\d) ", roadmap, re.M)) == {f"H{i:02d}" for i in range(1, 13)},
            "History matrix has changed")
    first = next(line for line in answers.splitlines() if line.startswith("| Q01 "))
    mutations = [
        (prompts, answers.replace(first, "")),
        (prompts, answers + "\n" + first),
        (prompts + "\n[spoiler](answer-key.md)", answers),
        (prompts, answers.replace("H01,", "H02,", 1)),
        (prompts, answers.replace("F12", "F11")),
        (prompts, answers.replace(first, first.rsplit("|", 2)[0] + "| |")),
    ]
    for i, (q, k) in enumerate(mutations, 1):
        try:
            check(q, k)
        except ValueError:
            continue
        raise ValueError(f"Invalid in-memory edit accepted: {i}")
    print(f"PASS: {len(ids)} pairs, H01-H12, F01-F12, {len(mutations)} negative controls")
    print(f"Document checks only ({(perf_counter()-started)*1000:.2f} ms). No product cases executed.")


if __name__ == "__main__":
    main()
