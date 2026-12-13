"""Offline pattern scan. Only print paths, variable names and risk categories."""
from pathlib import Path
import re
import subprocess

TOKEN = re.compile(rb"(?:sk-[\w-]{20,}|AIza[\w-]{30,}|gh[pousr]_\w{25,}|github_pat_\w{30,}|AKIA[A-Z0-9]{16}|-----BEGIN (?:RSA |EC )?PRIVATE KEY-----)")
FIELD = re.compile(rb'''(?i)\b([\w]{0,64}(?:api_key|password|secret|access_token))["']?[ \t]*[:=][ \t]*["']?([a-z0-9_.+/-]{12,})''')


def risks(data):
    if TOKEN.search(data):
        yield "token-pattern"
    if not any(word in data.lower() for word in (b"api_key", b"password", b"secret", b"access_token")):
        return
    for key, value in FIELD.findall(data):
        if value.lower() not in {b"your_api_key", b"your_api_key_here", b"secret-value"}:
            yield key.decode("ascii")


def git(*args):
    return subprocess.check_output(["git", *args])


def main():
    tracked = set(git("ls-files", "-z").decode().split("\0"))
    found = set()
    import os
    def sources():
        for root, dirs, names in os.walk("."):
            dirs[:] = [d for d in dirs if d not in {".git", ".venv-stage05", ".venv", ".cache", "__pycache__"}]
            for name in names:
                yield Path(root) / name

    for path in sources():
        if not path.is_file():
            continue
        kind = "tracked" if path.as_posix() in tracked else "local"
        with path.open("rb") as stream:
            tail = b""
            while block := stream.read(1024 * 1024):
                data = tail + block
                found.update((kind, path.as_posix(), key) for key in risks(data))
                tail = data[-512:]
    for row in sorted(found):
        print(*row)
    seen = set()
    batch = subprocess.Popen(["git","cat-file","--batch"], stdin=subprocess.PIPE, stdout=subprocess.PIPE)
    for commit in git("rev-list", "--all").splitlines():
        for entry in git("ls-tree", "-r", commit).splitlines():
            meta, path = entry.split(b"\t", 1)
            blob = meta.split()[-1]
            if (blob, path) in seen:
                continue
            seen.add((blob, path))
            batch.stdin.write(blob + b"\n")
            batch.stdin.flush()
            size = int(batch.stdout.readline().split()[-1])
            data = batch.stdout.read(size + 1)
            for key in set(risks(data)):
                print("history", path.decode(), key)
    batch.stdin.close()
    batch.wait()
    return int(bool(found))


if __name__ == "__main__":
    raise SystemExit(main())
