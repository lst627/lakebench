import argparse
import gzip
import hashlib
import io
import json
from pathlib import Path
import re
import shlex
import tarfile


ROOT_FILES = {"README.md", "BROWSER_GAMES.md", "VALIDATION.md", "METRICS.md", "CLUSTER.md",
              "PUBLISHING.md", "PROTOCOL_V2.md", "PROTOCOL_V3.md", "requirements.txt", "rubric.example.json", ".gitignore",
              "RESULTS.md", "LICENSE"}
SOURCE_DIRS = ("lakebench", "tests", "scripts", "rubrics", "experiments", "reports")
EXTENSIONS = {".py", ".sh", ".json", ".md", ".txt", ".html", ".toml", ".csv"}
EXCLUDED = {"__pycache__", ".git", ".secrets", ".runtime", ".venv", ".browsers", "runs", "node_modules", "development-audit"}
SECRET_PATTERNS = [re.compile(r"\bsk-(?:or-v1-)?[A-Za-z0-9_-]{24,}\b"),
                   re.compile(r"\bAKIA[A-Z0-9]{16}\b"),
                   re.compile(r"-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----")]


def audit_source(root):
    root = Path(root).resolve()
    secrets = []
    for env_file in root.glob(".env*"):
        if not env_file.is_file():
            continue
        for line in env_file.read_text().splitlines():
            name, separator, value = line.strip().removeprefix("export ").partition("=")
            if separator and name and not name.startswith("#"):
                try:
                    parts = shlex.split(value, comments=True, posix=True)
                except ValueError:
                    raise ValueError("A local env value could not be parsed for the publication audit") from None
                if len(parts) == 1 and len(parts[0]) >= 8:
                    secrets.append(parts[0])
    candidates = [root / name for name in ROOT_FILES if (root / name).exists()]
    for name in SOURCE_DIRS:
        candidates.extend(path for path in (root / name).rglob("*") if path.is_file() or path.is_symlink())
    selected = []
    for path in sorted(set(candidates)):
        relative = path.relative_to(root)
        if any(part in EXCLUDED or part.startswith(".env") for part in relative.parts):
            continue
        if path.is_symlink() or not path.resolve().is_relative_to(root):
            raise ValueError(f"Refusing a source symlink: {relative}")
        if path.name not in ROOT_FILES and path.suffix not in EXTENSIONS:
            continue
        contents = path.read_bytes()
        try:
            text = contents.decode("utf-8")
        except UnicodeDecodeError:
            raise ValueError(f"Refusing non-text source file: {relative}") from None
        if any(secret in text for secret in secrets) or any(pattern.search(text) for pattern in SECRET_PATTERNS):
            raise ValueError(f"Potential credential in source file: {relative}")
        selected.append({"path": relative.as_posix(), "size": len(contents),
                         "sha256": hashlib.sha256(contents).hexdigest()})
    if not selected:
        raise ValueError("No source files selected")
    return selected


def package_source(root, destination):
    root, destination = Path(root).resolve(), Path(destination)
    files = audit_source(root)
    if destination.exists() or destination.with_suffix(destination.suffix + ".audit.json").exists():
        raise ValueError("Package/audit already exists; choose a new output path")
    destination.parent.mkdir(parents=True, exist_ok=True)
    with destination.open("xb") as output:
        with gzip.GzipFile(filename="", mode="wb", fileobj=output, mtime=0) as compressed:
            with tarfile.open(fileobj=compressed, mode="w") as archive:
                for record in files:
                    contents = (root / record["path"]).read_bytes()
                    if hashlib.sha256(contents).hexdigest() != record["sha256"]:
                        raise ValueError("Source changed during packaging; do not publish this incomplete archive")
                    info = tarfile.TarInfo("lakebench/" + record["path"])
                    info.size, info.mode, info.mtime = len(contents), 0o644, 0
                    archive.addfile(info, io.BytesIO(contents))
    report = {"source_only": True, "files": files,
              "archive_sha256": hashlib.sha256(destination.read_bytes()).hexdigest(),
              "source_license_present": (root / "LICENSE").is_file(),
              "publication_authorized": False,
              "limitations": ["Automated scans are not a substitute for owner review.",
                              "Raw runs, media, browser state, game binaries, credentials, and private runtime files are excluded.",
                              "Repository, visibility, license, and publication require owner decisions."]}
    destination.with_suffix(destination.suffix + ".audit.json").write_text(json.dumps(report, indent=2) + "\n")
    return report


def main():
    parser = argparse.ArgumentParser(description="Build a deterministic, allowlisted source-only review archive; never publish it")
    parser.add_argument("--root", type=Path, default=Path(__file__).resolve().parents[1])
    parser.add_argument("--output", type=Path, required=True)
    args = parser.parse_args()
    report = package_source(args.root, args.output)
    print(f"Source files: {len(report['files'])}; SHA-256: {report['archive_sha256']}")
    print(args.output.resolve())


if __name__ == "__main__":
    main()
