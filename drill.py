"""Verify the files in a restored race archive before an engineering debrief."""
import argparse
from collections import defaultdict
import hashlib
import json
from pathlib import Path, PurePosixPath
import re
import sys


def load_json(path):
    def unique(pairs):
        result = {}
        for key, value in pairs:
            if key in result:
                raise ValueError(f"duplicate key: {key}")
            result[key] = value
        return result

    return json.loads(path.read_text(encoding="utf-8"), object_pairs_hook=unique)


def integer(value, label, minimum=0):
    if type(value) is not int or value < minimum:
        raise ValueError(f"{label} must be an integer >= {minimum}")
    return value


def manifest_entries(manifest):
    if manifest.get("version") != 1 or type(manifest.get("version")) is not int:
        raise ValueError("unsupported manifest version")
    files = manifest.get("files")
    if not isinstance(files, list) or not files:
        raise ValueError("manifest must list at least one file")
    seen = set()
    for entry in files:
        name = entry.get("path")
        if not isinstance(name, str) or not all(
            re.fullmatch(r"[A-Za-z0-9_-][A-Za-z0-9_.-]*", part) and not part.endswith(".")
            for part in name.split("/")
        ):
            raise ValueError(f"invalid portable relative path: {name!r}")
        if name.casefold() in seen:
            raise ValueError(f"duplicate path: {name}")
        seen.add(name.casefold())
        if not isinstance(entry.get("car"), str) or not re.fullmatch(r"[A-Za-z0-9_-]+", entry["car"]):
            raise ValueError(f"{name}: invalid car")
        integer(entry.get("lap"), "lap", 1)
        integer(entry.get("bytes"), "bytes")
        if not isinstance(entry.get("sha256"), str) or not re.fullmatch(r"[0-9a-f]{64}", entry["sha256"]):
            raise ValueError(f"{name}: invalid SHA-256 digest")
    return files


def verify_file(root, entry):
    path = root
    for component in PurePosixPath(entry["path"]).parts:
        path = path / component
        if path.is_symlink():
            return "symlink"
    try:
        if not path.exists():
            return "missing"
        if not path.is_file():
            return "not_regular"
        digest = hashlib.sha256()
        count = 0
        with path.open("rb") as stream:
            for chunk in iter(lambda: stream.read(65536), b""):
                digest.update(chunk)
                count += len(chunk)
                if count > entry["bytes"]:
                    return "wrong_size"
        if count != entry["bytes"]:
            return "wrong_size"
        return "verified" if digest.hexdigest() == entry["sha256"] else "wrong_digest"
    except OSError:
        return "unreadable"


def audit(manifest, root, elapsed_ms, deadline_ms):
    """Audit a stationary restore snapshot against a trusted external manifest."""
    integer(elapsed_ms, "elapsed_ms")
    integer(deadline_ms, "deadline_ms")
    if not root.is_dir():
        raise ValueError("restore root must be a directory")
    entries = manifest_entries(manifest)
    laps = defaultdict(list)
    for entry in entries:
        state = verify_file(root, entry)
        laps[entry["car"], entry["lap"]].append({"path": entry["path"], "status": state})

    def lap_result(car, lap, files):
        verified = sum(item["status"] == "verified" for item in files)
        status = "complete" if verified == len(files) else "incomplete"
        if all(item["status"] == "missing" for item in files):
            status = "missing"
        return {"car": car, "lap": lap, "status": status, "files": files}

    results = [lap_result(car, lap, sorted(files, key=lambda item: item["path"]))
               for (car, lap), files in sorted(laps.items())]
    complete = sum(lap["status"] == "complete" for lap in results)
    expected = len(results)
    return {
        "ready": complete == expected and elapsed_ms <= deadline_ms,
        "restore_ms": elapsed_ms,
        "deadline_ms": deadline_ms,
        "headroom_ms": deadline_ms - elapsed_ms,
        "complete_laps": complete,
        "expected_laps": expected,
        "laps": results,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("manifest", type=Path)
    parser.add_argument("restore_root", type=Path)
    parser.add_argument("--elapsed-ms", type=int, required=True)
    parser.add_argument("--deadline-ms", type=int, required=True)
    args = parser.parse_args()
    try:
        report = audit(load_json(args.manifest), args.restore_root, args.elapsed_ms, args.deadline_ms)
    except (OSError, ValueError, AttributeError) as error:
        print(f"Invalid drill input: {error}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2))
    return 0 if report["ready"] else 1


if __name__ == "__main__":
    raise SystemExit(main())
