"""Check the files a recipient actually downloads from a Python release."""
from __future__ import annotations

import argparse
import tarfile
import zipfile
from fnmatch import fnmatchcase
from pathlib import Path, PurePosixPath

VERIFIER = "nexusrecon/assets/nexusrecon-verify.py"


PRIVATE_DIRS = {".git", ".claude", ".codex", ".grok", "campaigns", "artifacts"}
PRIVATE_FILES = (
    ".env", ".env.*", "*.env.op", "*.audit.jsonl", "private.pem",
    "nexusrecon.db", "nexusrecon.db-*", "file::memory:*cache=shared",
    "my_*.yaml", "test_scope.yaml", "local_*.yaml", "*_engagement.yaml",
    "nexusrecon-bug-report*.tgz", "*-bug-report*.zip",
)


def check_members(members: list[str], *, sdist: bool = False) -> None:
    for name in members:
        parts = PurePosixPath(name).parts
        if sdist:
            parts = parts[1:]  # setuptools puts the project under name-version/.
        if not parts:
            continue
        filename = parts[-1]
        private_file = filename != ".env.example" and any(
            fnmatchcase(filename, pattern) for pattern in PRIVATE_FILES
        )
        if PRIVATE_DIRS.intersection(parts) or parts[0] == "reports" or private_file:
            raise ValueError(f"private runtime file in release archive: {name}")


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("sdist", type=Path)
    parser.add_argument("wheel", type=Path)
    args = parser.parse_args()
    expected = (Path(__file__).resolve().parents[1] / "scripts/nexusrecon-verify.py").read_bytes()
    with tarfile.open(args.sdist) as archive:
        names = archive.getnames()
        check_members(names, sdist=True)
        matches = [name for name in names if PurePosixPath(name).parts[1:] == PurePosixPath(VERIFIER).parts]
        if len(matches) != 1:
            raise ValueError("expected exactly one packaged verifier in sdist")
        member = archive.getmember(matches[0])
        if not member.isfile():
            raise ValueError("expected a regular verifier file in sdist")
        with archive.extractfile(member) as source:
            if source.read() != expected:
                raise ValueError("sdist verifier differs from the reviewed standalone script")
    with zipfile.ZipFile(args.wheel) as archive:
        check_members(archive.namelist())
        if archive.namelist().count(VERIFIER) != 1 or archive.read(VERIFIER) != expected:
            raise ValueError("wheel verifier missing, duplicated or different from standalone")


if __name__ == "__main__":
    main()
