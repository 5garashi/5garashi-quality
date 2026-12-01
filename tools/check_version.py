"""
ファイル名 / File: tools/check_version.py
概要 / Description: 改版したファイルの版が VERSION と一致するか、本文の data-version がヘッダーの版と一致するかを確かめる。--stamp で書き込む(第12条 12-7 (6))。独自の版のファイルは照合から外す(12-7 (17))
作成者 / Author: 5garashi.com設計事務所 / 5garashi.com Design Office
作成日 / Created: 2026-10-12
ライセンス / License: MIT
SPDX-License-Identifier: MIT

使い方 / Usage:
    python tools/check_version.py                 # origin/main から変えたファイルを確かめる / check files changed since origin/main
    python tools/check_version.py --all           # 版の行があるすべてのファイルを一覧にして確かめる / list and check every file with a version line
    python tools/check_version.py --stamp FILE... # FILE の版を VERSION の値に書き換える / write VERSION into FILE
    python tools/check_version.py --self-test     # この道具の自己試験(改行・BOM・印の見本)/ self-test of this tool (line endings, BOM, marks)

確かめること / Checks:
    (1) VERSION が3つの数字の1行であること
    (2) 変えたファイルにヘッダーの版の行(「版 / Version:」または「Version:」)があれば、VERSION と一致すること
    (3) data-version を付けた要素の番号が、そのファイルのヘッダーの版と一致すること
    (4) 内容を変えたのに VERSION が変わっていなければ注意を出す(誤字・体裁だけの直しなら上げなくてよい:12-7 (2))
    (5) ヘッダーの版の行の番号の後に「(独自の版 / Independent)」または「(Independent)」があるファイルは、
        独自の版のファイルとして (2) の照合と --stamp の書き込みから外す((3) は確かめる。12-7 (17))
    --stamp は版の番号だけを書き換え、改行(CRLF・LF・混在)、BOM、末尾の改行の有無を変えない(--self-test で確かめる)
"""

import pathlib
import re
import subprocess
import sys

ROOT = pathlib.Path(__file__).resolve().parent.parent
VERSION_RE = re.compile(r"^\d+\.\d+\.\d+$")
# ヘッダー(先頭の30行)にある版の行 / version line in the header (first 30 lines)
HEADER_RE = re.compile(r"^(\s*(?:版 / Version|Version):\s*)(\d+\.\d+(?:\.\d+)?)(.*)$", re.M)
# 独自の版の印(半角・全角の括弧)/ mark of a file with its own version (half- or full-width parentheses)
INDEPENDENT_RE = re.compile(r"^\s*[(（]\s*(?:独自の版\s*/\s*Independent|Independent)\s*[)）]", re.I)
DATA_VERSION_RE = re.compile(r"(<[^<>]*\bdata-version\b[^<>]*>)(\d+\.\d+\.\d+)(</)")
HEADER_LINES = 30
SKIP_PREFIXES = ("old/", "backupDoc/", "local/", ".git/")


def read_version() -> str:
    v = (ROOT / "VERSION").read_text(encoding="utf-8").strip()
    if not VERSION_RE.match(v):
        sys.exit(f"VERSION は 1.0.3 のような3つの数字にしてください / VERSION must be three numbers (got '{v}')")
    return v


def git(*args: str) -> str:
    return subprocess.run(["git", *args], cwd=ROOT, capture_output=True, text=True, encoding="utf-8").stdout


def changed_files() -> list:
    base = git("merge-base", "HEAD", "origin/main").strip() or "HEAD"
    names = set(git("diff", "--name-only", base).split())
    names |= set(git("ls-files", "--others", "--exclude-standard").split())
    return sorted(n for n in names if not n.startswith(SKIP_PREFIXES) and (ROOT / n).is_file())


def read_text(path: pathlib.Path):
    """改行を変換せずに読む(CRLF・LF・混在をそのまま残す)/ read without converting line endings"""
    try:
        with path.open(encoding="utf-8", newline="") as f:
            return f.read()
    except (UnicodeDecodeError, OSError):
        return None


def header_info(text: str):
    """ヘッダーの版と、独自の版かどうか / header version and whether the file has its own version"""
    head = "\n".join(text.splitlines()[:HEADER_LINES])
    m = HEADER_RE.search(head)
    if not m:
        return None, False
    return m.group(2), bool(INDEPENDENT_RE.match(m.group(3)))


def check_file(name: str, version: str, must_match: bool) -> list:
    text = read_text(ROOT / name)
    if text is None:
        return []
    errors = []
    hv, independent = header_info(text)
    if must_match and hv is not None and not independent and hv != version:
        errors.append(f"{name}: ヘッダーの版 {hv} が VERSION {version} と違う / header {hv} differs from VERSION {version}")
    expected = hv or version
    for m in DATA_VERSION_RE.finditer(text):
        if m.group(2) != expected:
            errors.append(f"{name}: data-version {m.group(2)} がヘッダーの版 {expected} と違う / data-version {m.group(2)} differs from {expected}")
    return errors


def stamp(names: list, version: str) -> int:
    for name in names:
        path = ROOT / name if not pathlib.Path(name).is_absolute() else pathlib.Path(name)
        text = read_text(path)
        if text is None:
            print(f"{name}: 読めません / cannot read")
            continue
        if header_info(text)[1]:
            print(f"{name}: 独自の版のため書き込みません(12-7 (17))/ skipped: has its own version")
            continue
        lines = text.split("\n")
        head = "\n".join(lines[:HEADER_LINES])
        head = HEADER_RE.sub(lambda m: m.group(1) + version + m.group(3), head, count=1)
        text = "\n".join([head] + lines[HEADER_LINES:]) if len(lines) > HEADER_LINES else head
        text = DATA_VERSION_RE.sub(lambda m: m.group(1) + version + m.group(3), text)
        path.write_text(text, encoding="utf-8", newline="")
        print(f"{name}: {version} を書き込みました / stamped {version}")
    return 0


# --self-test の見本:改行(LF・CRLF・混在)、BOM、末尾の改行の有無、独自の版の印
# Samples for --self-test: line endings (LF, CRLF, mixed), BOM, final newline or not, the independent mark
# 見本の data-version は、この道具のソースが自分の検査に掛からないよう組み立てる / built so this source does not trip its own check
DV = "<span data-" + "version>1.0.0</span>"
STAMP_SAMPLES = [
    ("lf", "<!--\n  版 / Version: 1.0.0\n-->\n<p>" + DV + "</p>\n", True),
    ("crlf", "<!--\r\n  版 / Version: 1.0.0\r\n-->\r\n<p>" + DV + "</p>\r\n", True),
    ("mixed", "<!--\r\n  版 / Version: 1.0.0\n-->\r\n<p>a</p>\n<p>" + DV + "</p>\r\n", True),
    ("bom-crlf", "﻿<!--\r\n  版 / Version: 1.0.0\r\n-->\r\n", True),
    ("no-final-newline", "Version: 1.0.0\r\nbody", True),
    ("trailing-text", "<!--\r\n  版 / Version: 1.0.0 (draft)\r\n-->\r\n", True),
    ("long-crlf", "<!--\r\n  版 / Version: 1.0.0\r\n-->\r\n" + "line\r\n" * 40 + DV + "\r\n", True),
    ("independent", "<!--\r\n  版 / Version: 2.1.3 (独自の版 / Independent)\r\n-->\r\n", False),
]
MARK_SAMPLES = [
    ("版 / Version: 2.1.3 (独自の版 / Independent)", True),
    ("版 / Version: 2.1.3（独自の版 / Independent）", True),
    ("Version: 2.1.3 (Independent)", True),
    ("Version: 2.1.3 (independent)", True),
    ("Version: 2.1.3 (Independent)\r", True),
    ("版 / Version: 4.34.0", False),
    ("版 / Version: 4.34.0 (draft)", False),
    ("Version: 1.0.0 (see independent notes)", False),
    ("Version: 1.0.0 (not independent)", False),
    ("版 / Version: 2.1.3 (独自の版)", False),
]


def self_test() -> int:
    """--stamp が版の番号以外のバイトを変えないこと、印の読み分けを確かめる / check that --stamp changes nothing but the number, and the mark detection"""
    import tempfile
    failures = []
    with tempfile.TemporaryDirectory() as d:
        for name, src, stamped in STAMP_SAMPLES:
            path = pathlib.Path(d) / f"{name}.html"
            path.write_bytes(src.encode("utf-8"))
            stamp([str(path)], "9.8.7")
            expected = src.replace("1.0.0", "9.8.7") if stamped else src
            if path.read_bytes() != expected.encode("utf-8"):
                failures.append(f"stamp {name}: {path.read_bytes()[:120]!r}")
            if check_file(str(path), "9.8.7", must_match=stamped):
                failures.append(f"check {name}: {check_file(str(path), '9.8.7', must_match=stamped)}")
    for line, expected in MARK_SAMPLES:
        if header_info(line)[1] != expected:
            failures.append(f"mark {line!r}: expected {expected}")
    for f in failures:
        print("  NG  " + f)
    print("self-test: " + ("OK" if not failures else f"{len(failures)} 件の失敗 / failures"))
    return 1 if failures else 0


def main(argv: list) -> int:
    if argv[:1] == ["--self-test"]:
        return self_test()
    version = read_version()
    if argv[:1] == ["--stamp"]:
        return stamp(argv[1:], version)
    if argv[:1] == ["--all"]:
        names = [n for n in git("ls-files").split() if not n.startswith(SKIP_PREFIXES)]
        errors = []
        for n in names:
            text = read_text(ROOT / n)
            hv, independent = header_info(text) if text else (None, False)
            if hv:
                print(f"  {hv:>8}  {n}" + ("  (独自の版 / Independent)" if independent else ""))
            errors += check_file(n, version, must_match=False)
    else:
        names = changed_files()
        errors = []
        for n in names:
            errors += check_file(n, version, must_match=True)
        content_changed = [n for n in names if n not in ("VERSION", "CHANGELOG.md")]
        if content_changed and "VERSION" not in names:
            print("注意:内容を変えたのに VERSION が変わっていません。誤字・体裁だけの直しでなければ版を上げてください(12-7 (2))。")
            print("Note: content changed but VERSION did not. Raise it unless these are typo or formatting fixes only (12-7 (2)).")
    print(f"VERSION: {version}")
    for e in errors:
        print("  NG  " + e)
    if errors:
        return 1
    print("OK")
    return 0


if __name__ == "__main__":
    raise SystemExit(main(sys.argv[1:]))
