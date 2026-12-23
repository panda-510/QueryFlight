"""Portable file gates, without contacting any service."""

import json
from pathlib import Path
from tempfile import NamedTemporaryFile

from app import regression as g


def register(sub):
    for command in ("baseline", "budget", "compare", "gate"):
        p = sub.add_parser(command)
        if command in ("baseline", "budget"):
            p.add_argument(
                "action", choices=["create", "validate"] if command == "baseline" else ["validate"]
            )
            p.add_argument("file", type=Path)
        else:
            for key in ("baseline", "current", "budget"):
                p.add_argument(key, type=Path)
            p.add_argument("--summary", type=Path)
        if command != "budget":
            for name in g.Context.model_fields:
                p.add_argument("--" + name)
            p.add_argument("--out", type=Path)
        if command == "baseline":
            p.add_argument("--replace", action="store_true")


def read(path):
    if not path.is_file():
        raise ValueError
    with path.open("rb") as f:
        return g.decode(f.read(g.MAX_FILE + 1))


def save(path, data, replace=False):
    if replace and path.exists():
        if path.is_symlink():
            raise ValueError
        g.Snapshot.model_validate(read(path))
        with NamedTemporaryFile("w", dir=path.parent, delete=False) as temp:
            temp.write(data)
        Path(temp.name).replace(path)
    else:
        with path.open("x") as f:
            f.write(data)


def run(a):
    if a.command == "budget":
        obj = g.Budget.model_validate(read(a.file))
    elif a.command == "baseline" and a.action == "validate":
        obj = g.Snapshot.model_validate(read(a.file))
    else:
        creating = a.command == "baseline"
        raw = read(a.file if creating else a.current)
        labels = {k: getattr(a, k) for k in g.Context.model_fields}
        if not creating and isinstance(raw, dict) and raw.get("version") == "qf-baseline-1":
            if any(v is not None for v in labels.values()):
                raise ValueError
            obj = g.Snapshot.model_validate(raw)
        else:
            obj = g.from_result(raw, g.Context(**labels))
        if creating:
            if not a.out:
                raise ValueError
            save(a.out, obj.model_dump_json(indent=2) + "\n", a.replace)
        else:
            result = g.evaluate(
                g.Snapshot.model_validate(read(a.baseline)),
                obj,
                g.Budget.model_validate(read(a.budget)),
            )
            data = json.dumps(result, indent=2, allow_nan=False)
            summary = g.markdown(result)
            if a.out:
                save(a.out, data + "\n")
            if a.summary:
                save(a.summary, summary)
            print(data if a.json else summary)
            return {"passed": 0, "failed": 5, "incompatible": 6, "inconclusive": 6}[result["state"]]
    print(obj.model_dump_json() if a.json else "Valid " + obj.version + " " + obj.id)
    return 0
