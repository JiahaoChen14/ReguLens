"""Validate local Markdown destinations against a Git-distributable checkout."""
from pathlib import Path
import re
import subprocess
from urllib.parse import unquote, urlsplit

ROOT = Path(__file__).resolve().parents[1]
LINK = re.compile(r"\]\(\s*<?([^)\s>]+)>?(?:\s+\"[^\"]*\")?\s*\)|^\s*\[[^\]]+\]:\s+(\S+)", re.M)


def public_files():
    raw = subprocess.check_output(["git", "ls-files", "-z", "--cached", "--others", "--exclude-standard"], cwd=ROOT)
    return {s for s in raw.decode().split("\0") if s and (ROOT / s).is_file()}


def valid_fragment(path, fragment):
    if not fragment or path.is_dir():
        return True
    text = path.read_text(encoding="utf-8")
    if lines := re.fullmatch(r"L(\d+)(?:-L(\d+))?", fragment):
        return 1 <= int(lines[1]) <= int(lines[2] or lines[1]) <= len(text.splitlines())
    anchors = re.findall(r'''(?:id|name)=["']([^"']+)''', text)
    for title in re.findall(r"^#+\s+(.+)$", text, re.M):
        anchors.append(re.sub(r"[^\w -]", "", title.lower()).replace(" ", "-"))
    return fragment in anchors


def broken():
    files = public_files()
    dirs = {p.as_posix() for name in files for p in Path(name).parents}
    for name in sorted(files):
        if not name.lower().endswith(".md"):
            continue
        page = ROOT / name
        body = re.sub(r"^" + chr(96) * 3 + r".*?^" + chr(96) * 3, "", page.read_text(encoding="utf8"), flags=re.S | re.M)
        for match in LINK.finditer(body):
            url = urlsplit(match[1] or match[2])
            if url.scheme in {"http", "https", "mailto"}:
                continue
            dest = (page.parent / unquote(url.path)).resolve() if url.path else page
            if not dest.is_relative_to(ROOT) or (dest.relative_to(ROOT).as_posix() not in files | dirs
                                                 or not valid_fragment(dest, unquote(url.fragment))):
                yield name, url.geturl()


if __name__ == "__main__":
    errors = list(broken())
    for error in errors:
        print(*error)
    print(len(errors), "broken Markdown links")
    raise SystemExit(bool(errors))
