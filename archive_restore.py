"""Verify that an offline race archive restored every permitted file unchanged."""
from __future__ import annotations
import argparse, hashlib, json, os
from pathlib import Path
import tempfile
VERSION = 1
CHUNK = 1024 * 1024

def _relative(path: Path, root: Path) -> str:
    try: relative = path.relative_to(root)
    except ValueError as exc: raise ValueError("archive paths must stay below the archive root") from exc
    if relative == Path(".") or any(part in {"", ".", ".."} for part in relative.parts):
        raise ValueError(f"unsafe archive path: {relative}")
    return relative.as_posix()

def _digest(path: Path) -> tuple[str, int]:
    digest, size = hashlib.sha256(), 0
    with path.open("rb") as handle:
        while chunk := handle.read(CHUNK):
            digest.update(chunk); size += len(chunk)
    return digest.hexdigest(), size

def build_manifest(root: str | Path, exclude: str | Path | None = None) -> dict:
    root = Path(root).resolve()
    if not root.is_dir(): raise ValueError("archive root must be an existing directory")
    excluded = Path(exclude).resolve() if exclude else None
    files = []
    for path in sorted(root.rglob("*")):
        if not path.is_file():
            if path.is_symlink(): raise ValueError(f"symlinks are not permitted: {_relative(path, root)}")
            continue
        if excluded and path == excluded: continue
        digest, size = _digest(path)
        files.append({"path": _relative(path, root), "sha256": digest, "bytes": size})
    return {"version": VERSION, "files": files}

def validate_manifest(manifest: object) -> list[str]:
    if not isinstance(manifest, dict) or manifest.get("version") != VERSION: return ["unsupported manifest version"]
    files = manifest.get("files")
    if not isinstance(files, list): return ["files must be a list"]
    errors, seen = [], set()
    for index, item in enumerate(files):
        if not isinstance(item, dict):
            errors.append(f"files[{index}] is not an object"); continue
        path = item.get("path")
        if not isinstance(path, str) or not path or Path(path).is_absolute() or ".." in Path(path).parts:
            errors.append(f"files[{index}] has an unsafe path")
        elif path in seen: errors.append(f"duplicate path: {path}")
        else: seen.add(path)
        if not isinstance(item.get("sha256"), str) or len(item["sha256"]) != 64:
            errors.append(f"files[{index}] has an invalid sha256")
        if type(item.get("bytes")) is not int or item["bytes"] < 0:
            errors.append(f"files[{index}] has an invalid byte count")
    return errors

def verify_manifest(root: str | Path, manifest: dict) -> dict:
    errors = validate_manifest(manifest)
    if errors: return {"valid": False, "errors": errors, "missing": [], "changed": [], "unexpected": []}
    root = Path(root).resolve()
    expected = {item["path"]: item for item in manifest["files"]}
    actual = {_relative(path, root): path for path in root.rglob("*") if path.is_file()}
    missing = sorted(set(expected) - set(actual)); unexpected = sorted(set(actual) - set(expected)); changed = []
    for relative in sorted(set(expected) & set(actual)):
        digest, size = _digest(actual[relative]); item = expected[relative]
        if digest != item["sha256"] or size != item["bytes"]: changed.append(relative)
    return {"valid": not (missing or changed or unexpected), "errors": [], "missing": missing, "changed": changed, "unexpected": unexpected}

def write_manifest(manifest: dict, output: str | Path) -> None:
    output = Path(output); output.parent.mkdir(parents=True, exist_ok=True)
    with tempfile.NamedTemporaryFile("w", encoding="utf-8", dir=output.parent, delete=False) as handle:
        json.dump(manifest, handle, indent=2, sort_keys=True); handle.write("\n"); temporary = Path(handle.name)
    os.replace(temporary, output)

def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__); parser.add_argument("mode", choices=("create", "verify")); parser.add_argument("root", type=Path); parser.add_argument("manifest", type=Path); args = parser.parse_args()
    try:
        if args.mode == "create":
            manifest = build_manifest(args.root, args.manifest); write_manifest(manifest, args.manifest); print(f"manifested {len(manifest['files'])} files"); return 0
        report = verify_manifest(args.root, json.loads(args.manifest.read_text(encoding="utf-8")))
    except (OSError, ValueError, json.JSONDecodeError) as error: parser.error(str(error))
    print(json.dumps(report, indent=2)); return 0 if report["valid"] else 2

if __name__ == "__main__": raise SystemExit(main())
