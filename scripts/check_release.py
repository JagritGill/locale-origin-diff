"""Check the deliberately small public tree and known disclosure markers."""

from pathlib import Path
import re
import stat
import sys
from urllib.parse import unquote, urlsplit

EXPECTED = frozenset({
    ".gitignore", ".github/workflows/verify.yml", "README.md", "AGENTS.md", "LICENSE", "NOTICE.md",
    "docs/architecture.md", "docs/related-work.md", "examples/changed.json", "examples/unchanged.json",
    "locale_origin_diff/__init__.py", "locale_origin_diff/__main__.py", "locale_origin_diff/model.py",
    "scripts/check_release.py", "tests/test_model.py", "tests/test_cli.py", "tests/test_release.py",
})
GUARDS = tuple(map(re.compile, (
    r"-----BEGIN [A-Z ]+" + "PRIVATE KEY-----",
    r"\bgh" + r"[pousr]_[A-Za-z0-9]{30,}",
    r"\bgithub" + r"_pat_[A-Za-z0-9_]{35,}",
    r"\b(?:AK" + r"IA|AS" + r"IA)[A-Z0-9]{16}\b",
    r"https?://[^\s/@]+:[^\s/@]+@",
    r"(?:/" + r"Users/|/" + r"home/)[A-Za-z0-9_.-]+/",
)))
LINK = re.compile(r"\[[^\]\n]+\]\(([^)\s]+)\)")


def verify(root: Path) -> tuple[int, int, int]:
    root = root.resolve()
    paths = set()
    links = compiled = 0
    for path in sorted(root.rglob("*")):
        rel = path.relative_to(root)
        if rel.parts[0] == ".git":
            continue
        mode = path.lstat().st_mode
        if stat.S_ISDIR(mode):
            continue
        name = rel.as_posix()
        if not stat.S_ISREG(mode) or mode & 0o111:
            raise ValueError(f"unexpected file type or mode: {name}")
        if name not in EXPECTED:
            raise ValueError(f"unexpected public path: {name}")
        paths.add(name)
        with path.open("rb") as f:
            contents = f.read(65_537)
        if len(contents) > 65_536 or any(n not in (9, 10) and (n < 32 or n == 127) for n in contents):
            raise ValueError(f"non-text or oversized file: {name}")
        text = contents.decode("utf-8")
        if not text.endswith("\n") or any(x.endswith((" ", "\t")) for x in text.split("\n")):
            raise ValueError(f"whitespace error: {name}")
        if any(regex.search(text) for regex in GUARDS):
            raise ValueError(f"possible secret or local path: {name}")
        if rel.suffix == ".py":
            compile(text, name, "exec")
            compiled += 1
        if rel.suffix == ".md":
            for href in LINK.findall(text):
                dest = urlsplit(href)
                if dest.scheme or dest.netloc or not dest.path:
                    continue
                target = (path.parent / unquote(dest.path)).resolve()
                if not target.is_relative_to(root) or not target.is_file():
                    raise ValueError(f"broken local link: {name} -> {href}")
                links += 1
    if paths != EXPECTED:
        raise ValueError(f"missing public paths: {sorted(EXPECTED - paths)}")
    return len(paths), links, compiled


if __name__ == "__main__":
    try:
        n, links, py = verify(Path(__file__).resolve().parents[1])
    except (OSError, ValueError, SyntaxError) as error:
        print(f"Release check failed: {error}", file=sys.stderr)
        raise SystemExit(1) from None
    print(f"Release check passed: {n} files, {links} local doc links, {py} Python syntax checks.")
