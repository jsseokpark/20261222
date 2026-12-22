"""ID 검사의 공통 로직: notes/FEATURE_MAP.md와 테스트 파일의 주석이 서로 맞는지 본다(규칙은 CLAUDE.md 「이름 규칙」).

테스트 칸이 빈 행(아직 테스트를 만들기 전인 기능)의 테스트는 확인하지 않는다. 기능 ID의 형식 · 중복은 그 행도 본다.
"""

import ast
import re
from collections import Counter
from pathlib import Path

APP = Path(__file__).resolve().parents[2]
MAP_FILE = APP / "notes" / "FEATURE_MAP.md"
DOMAINS = "CATALOG|PRICING|PICKUP|COMMON"
FEATURE_ID = re.compile(rf"F-(?:{DOMAINS})-(?!000)\d{{3}}")
TEST_ID = re.compile(rf"T-(?:{DOMAINS})-(?!000)\d{{3}}-(?:FUNC|REG|INT|PERF)-(?!000)\d{{3}}")
ANY_ID = re.compile(r"(?<![\w-])[FT]-[A-Z]+-[\w-]+")


def map_rows():
    """「기능」 표의 행: [(기능 ID, 기능 이름, [테스트 칸의 항목])]."""
    rows, inside = [], False
    for line in MAP_FILE.read_text(encoding="utf-8").splitlines():
        if not line.startswith("|"):
            inside = False
            continue
        cells = [cell.strip() for cell in line.strip().strip("|").split("|")]
        if cells[0] == "기능 ID":
            inside = True
        elif inside and not set(cells[0]) <= set("-: "):
            entries = [entry.strip() for entry in cells[3].split("<br>") if entry.strip()]
            rows.append((cells[0], cells[1], entries))
    return rows


def test_functions(problem):
    """test_<problem>_features.py · _problem.py의 테스트: {라벨: 바로 위 주석 줄(없으면 빈 글자)}."""
    found = {}
    for app in ("catalog", "reservations"):
        for kind in ("features", "problem"):
            file = APP / app / "tests" / f"test_{problem}_{kind}.py"
            if not file.exists():
                continue
            source = file.read_text(encoding="utf-8")
            lines = source.splitlines()
            for node in ast.parse(source).body:
                if not isinstance(node, ast.ClassDef):
                    continue
                for item in node.body:
                    if isinstance(item, (ast.FunctionDef, ast.AsyncFunctionDef)) and item.name.startswith("test_"):
                        first = min([item.lineno] + [d.lineno for d in item.decorator_list])
                        above = lines[first - 2].strip()
                        label = f"{app}.tests.{file.stem}.{node.name}.{item.name}"
                        found[label] = above[1:].strip() if above.startswith("#") else ""
    return found


def map_errors():
    """매핑 파일 자체의 잘못: ID 형식, 중복, 기능 ID와 테스트 ID의 어긋남."""
    errors, feature_ids, test_ids, labels = [], [], [], []
    rows = map_rows()
    if not rows:
        return [f"{MAP_FILE.name}: 「기능」 표를 읽지 못했다"]
    for feature_id, _, entries in rows:
        feature_ids.append(feature_id)
        if not FEATURE_ID.fullmatch(feature_id):
            errors.append(f"기능 ID 형식: {feature_id}")
        for entry in entries:
            test_id, _, label = (part.strip() for part in entry.partition("→"))
            label = label.strip("`")
            test_ids.append(test_id)
            labels.append(label)
            if not TEST_ID.fullmatch(test_id):
                errors.append(f"테스트 ID 형식: {test_id}")
            elif not test_id.startswith("T" + feature_id[1:] + "-"):
                errors.append(f"기능 ID와 테스트 ID가 어긋남: {feature_id} · {test_id}")
            if not label:
                errors.append(f"테스트 이름이 없음: {test_id}")
    for name, values in (("기능 ID", feature_ids), ("테스트 ID", test_ids), ("테스트 이름", labels)):
        errors += [f"{name} 중복: {value}" for value, count in Counter(values).items() if value and count > 1]
    return errors


def comment_errors(problem, ids_required):
    """매핑과 그 문제의 테스트 주석이 어긋나는 곳. ids_required면 테스트마다 주석에 ID가 있어야 한다."""
    errors = []
    listed = {}  # 라벨 → (기능 ID, 기능 이름, 테스트 ID)
    for feature_id, name, entries in map_rows():
        for entry in entries:
            test_id, _, label = (part.strip() for part in entry.partition("→"))
            listed[label.strip("`")] = (feature_id, name, test_id)

    tests = test_functions(problem)
    module = re.compile(rf"\.test_{problem}_(features|problem)\.")
    errors += [f"매핑에 있는 테스트가 없음: {label}" for label in listed if module.search(label) and label not in tests]

    for label, comment in tests.items():
        if label not in listed:
            errors.append(f"매핑에 없는 테스트: {label}")
            continue
        feature_id, name, test_id = listed[label]
        written = ANY_ID.findall(comment)
        if (written or ids_required) and sorted(written) != sorted([feature_id, test_id]):
            errors.append(f"주석의 ID가 매핑과 다름: {label} — 주석 {written}, 매핑 {[feature_id, test_id]}")
        text = comment.split(" · F-")[0].removeprefix("기능:").strip()
        text = re.sub(r"\s*\([A-Z]+\d*\)$", "", text)
        if text != name:
            errors.append(f"주석의 기능 이름이 매핑과 다름: {label}")
    return errors
