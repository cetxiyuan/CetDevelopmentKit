#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
doc_check.py —— CetDevelopmentKit 全量审核「机器护栏」（回归测试）

用途：把《CLAUDE.md · 全量审核协议》里**机器可查**的那部分固化下来，
      让"改完文档必跑、输出 ✅ 通过 才算收尾"成为可证事实。

事实来源（SSOT）永远是源码：
    CetDevelopmentKit/version.h
    CetDevelopmentKit-Setup/CetDevelopmentKit.iss
    CetToolDLLs/CetToolLibs/CetProductWizard/cettoolplugincontext.cpp
    CetToolDLLs/cettooldlls_hashes.h

覆盖检查：
    A 版本一致性    version.h 推导 → 比对 .iss / README / CLAUDE / docs / CHANGELOG
    B 旧值残留      旧 PRODUCT_NAME、STALE_TOKENS 里的旧版本号/旧 RELEASE_DATE
    C md↔html 配对  docs/*.md ↔ docs/html/*.html
    D 内链有效性    docs/*.md 中相对链接目标是否存在
    E 表格列数一致  markdown 表格各行/表头列数是否一致
    F 插件清单      源码加载的插件 DLL 名是否在文档中被提及

用法：
    python docs/doc_check.py            # 输出结论，退出码 0=通过 / 1=有问题
    python docs/doc_check.py --list     # 额外打印推导出的源码事实

维护约定：每发现一个"机器可查"的新问题 → 在这里补一条检查（铁律 3）。
"""

import sys
import io
import os
import re
import argparse
from pathlib import Path

# Windows 终端默认 GBK，强制 UTF-8 输出（见用户全局规范）
try:
    sys.stdout = io.TextIOWrapper(sys.stdout.buffer, encoding="utf-8")
    sys.stderr = io.TextIOWrapper(sys.stderr.buffer, encoding="utf-8")
except Exception:
    pass

# --------------------------------------------------------------------------- #
# 已知旧值黑名单（会随每次审核增长 —— 铁律 3：问题沉淀为回归测试）
# 只放"不该再作为当前版本出现"的令牌：旧产品名、旧 RELEASE_DATE 编码、旧补丁号
# 注意：CHANGELOG.md 属历史存档，B 检查不扫描它，避免误报。
# --------------------------------------------------------------------------- #
STALE_TOKENS = [
    "CetDevelopmentKit260",
    "CDPK260",
    "(CXYQK5152.CDPK260.G832)",
    "G832",
]
# 说明：不把补丁号（如 8281）列入旧值——它是源码里 PATCH_PACKET 的合法取值，
#       文档如实展示它不算残留。宏值是否漂移由下方「G 版本宏值一致」兜底。

# 扫描旧值的文件（不含 CHANGELOG.md）
def stale_scan_files(root: Path):
    files = [root / "README.md", root / "CLAUDE.md"]
    files += sorted((root / "docs").glob("*.md"))
    return [f for f in files if f.exists()]

# --------------------------------------------------------------------------- #
# 结果收集
# --------------------------------------------------------------------------- #
class Report:
    def __init__(self):
        self.errors = []   # (section, file, line, msg)
        self.warns = []
        self.notes = []

    def error(self, section, file, line, msg):
        self.errors.append((section, file, line, msg))

    def warn(self, section, file, line, msg):
        self.warns.append((section, file, line, msg))

    def note(self, msg):
        self.notes.append(msg)


def read_text(path: Path):
    try:
        return path.read_text(encoding="utf-8")
    except UnicodeDecodeError:
        return path.read_text(encoding="utf-8", errors="replace")


# --------------------------------------------------------------------------- #
# 源码事实推导
# --------------------------------------------------------------------------- #
def parse_version(root: Path, rep: Report):
    vh = root / "CetDevelopmentKit" / "version.h"
    if not vh.exists():
        rep.error("A", "CetDevelopmentKit/version.h", 0, "找不到 version.h，无法推导版本")
        return None
    txt = read_text(vh)

    def grab(pattern, default=None):
        m = re.search(pattern, txt)
        return m.group(1) if m else default

    ma = grab(r"#define\s+VER_MAJOR\s+(\d+)")
    mi = grab(r"#define\s+VER_MINOR\s+(\d+)")
    mc = grab(r"#define\s+VER_MICRO\s+(\d+)")
    is_release = grab(r"#define\s+IS_RELEASE_VERSION\s+\(\s*(\d+)\s*\)", "1")
    patch = grab(r'#define\s+PATCH_PACKET\s+"([^"]*)"', "")
    release_date = grab(r'#define\s+RELEASE_DATE\s+"([^"]*)"', "")
    if None in (ma, mi, mc):
        rep.error("A", "CetDevelopmentKit/version.h", 0, "无法完整解析 VER_MAJOR/MINOR/MICRO")
        return None

    is_release = int(is_release) > 0
    cur_plain = f"{ma}.{mi}.{mc}"
    cur_full = cur_plain if is_release else (cur_plain + ("." + patch if patch else ""))
    product_name = f"CetDevelopmentKit{ma}{mi}0"
    tip_version = release_date if is_release else (release_date + (" Patch-" + patch if patch else ""))
    return {
        "major": ma, "minor": mi, "micro": mc,
        "is_release": is_release, "patch": patch,
        "release_date": release_date,
        "cur_plain": cur_plain, "cur_full": cur_full,
        "product_name": product_name, "tip_version": tip_version,
        "allowed_cur": {cur_plain, cur_full},
    }


# --------------------------------------------------------------------------- #
# A. 版本一致性
# --------------------------------------------------------------------------- #
VER_TOKEN = re.compile(r"[Vv]?(\d+\.\d+\.\d+(?:\.\d+)?)")


def check_version(root: Path, v, rep: Report):
    allowed = v["allowed_cur"]

    # A1 .iss MyAppVersion
    iss = root / "CetDevelopmentKit-Setup" / "CetDevelopmentKit.iss"
    if iss.exists():
        txt = read_text(iss)
        m = re.search(r'#define\s+MyAppVersion\s+"([^"]*)"', txt)
        if not m:
            rep.error("A", rel(root, iss), 0, "未找到 MyAppVersion 定义")
        elif m.group(1) != v["cur_plain"]:
            rep.error("A", rel(root, iss), 0,
                      f'MyAppVersion = "{m.group(1)}"，应为 "{v["cur_plain"]}"')
    else:
        rep.warn("A", "CetDevelopmentKit-Setup/CetDevelopmentKit.iss", 0, "找不到 .iss 文件")

    allowed_str = "/".join(sorted(allowed))

    # A2 README 标题
    readme = root / "README.md"
    if readme.exists():
        first = read_text(readme).splitlines()[0] if read_text(readme) else ""
        toks = set(VER_TOKEN.findall(first))
        if toks and not (toks & allowed):
            rep.error("A", "README.md", 1,
                      f'标题版本 {" ".join(sorted(toks))}，应为 {allowed_str}')

    # A3/A4 "当前版本" 声明（CLAUDE.md + docs/*.md）
    # 注意：一行里可能同时有 Qt 版本号等无关令牌，只要含当前版本即通过
    targets = [root / "CLAUDE.md"] + sorted((root / "docs").glob("*.md"))
    for f in targets:
        if not f.exists():
            continue
        for i, line in enumerate(read_text(f).splitlines(), 1):
            if "当前版本" in line:
                toks = set(VER_TOKEN.findall(line))
                if toks and not (toks & allowed):
                    rep.error("A", rel(root, f), i,
                              f'当前版本 {" ".join(sorted(toks))}，应为 {allowed_str}')

    # A5 CHANGELOG 是否含当前版本条目
    chg = root / "CHANGELOG.md"
    if chg.exists():
        txt = read_text(chg)
        if not re.search(r"##\s*\[?v?" + re.escape(v["cur_plain"]), txt, re.IGNORECASE):
            rep.error("A", "CHANGELOG.md", 0,
                      f'缺少当前版本条目 [{v["cur_plain"]}]（CHANGELOG 需补一条）')


# --------------------------------------------------------------------------- #
# B. 旧值残留
# --------------------------------------------------------------------------- #
def check_stale(root: Path, v, rep: Report):
    expected_pn_3 = f"{v['major']}{v['minor']}0"
    for f in stale_scan_files(root):
        for i, line in enumerate(read_text(f).splitlines(), 1):
            toks = set()
            for m in re.finditer(r"CetDevelopmentKit(\d{3})", line):
                if m.group(1) != expected_pn_3:
                    toks.add(m.group(0))
            for tok in STALE_TOKENS:
                if tok in line:
                    toks.add(tok)
            # 去掉被更长令牌包含的短令牌（同处一次报最长那个即可）
            keep = sorted(t for t in toks if not any(t != u and t in u for u in toks))
            for t in keep:
                if t.startswith("CetDevelopmentKit") and t[17:].isdigit():
                    rep.error("B", rel(root, f), i,
                              f'旧产品名 "{t}"，应为 "{v["product_name"]}"')
                else:
                    rep.error("B", rel(root, f), i, f'残留旧令牌 "{t}"')


# --------------------------------------------------------------------------- #
# C. md↔html 配对
# --------------------------------------------------------------------------- #
def check_pairing(root: Path, rep: Report):
    docs = root / "docs"
    htmldir = docs / "html"
    md_files = {p.stem: p for p in docs.glob("*.md")}
    html_files = {p.stem: p for p in htmldir.glob("*.html")} if htmldir.exists() else {}

    for stem, p in md_files.items():
        if stem not in html_files:
            rep.error("C", rel(root, p), 0, f"缺少对应 html：docs/html/{stem}.html")
        else:
            if p.stat().st_mtime > html_files[stem].stat().st_mtime + 1:
                rep.warn("C", rel(root, p), 0,
                         f"md 比 html 新，需重跑 convert_to_html.py（html/{stem}.html 已过期）")

    for stem, p in html_files.items():
        if stem not in md_files:
            rep.warn("C", rel(root, p), 0, f"孤立 html，无对应 md：docs/{stem}.md")


# --------------------------------------------------------------------------- #
# D. 内链有效性
# --------------------------------------------------------------------------- #
FENCE_RE = re.compile(r"```.*?```", re.DOTALL)
LINK_RE = re.compile(r"\[[^\]]*\]\(([^)]+)\)")


def strip_fences(text: str) -> str:
    return FENCE_RE.sub("", text)


def check_links(root: Path, rep: Report):
    targets = [root / "README.md"] + sorted((root / "docs").glob("*.md"))
    for f in targets:
        if not f.exists():
            continue
        text = strip_fences(read_text(f))
        for i, line in enumerate(text.splitlines(), 1):
            for m in LINK_RE.finditer(line):
                link = m.group(1).strip()
                if not link or link.startswith(("http://", "https://", "mailto:", "#", "tel:")):
                    continue
                if link.startswith("<") and link.endswith(">"):
                    link = link[1:-1]
                link = link.split("#", 1)[0]          # 去掉锚点
                if not link or "<" in link:           # 跳过模板/占位
                    continue
                cand = (f.parent / link)
                if cand.exists():
                    continue
                if (root / link).exists():
                    continue
                rep.error("D", rel(root, f), i, f"内链目标不存在：{m.group(1)}")


# --------------------------------------------------------------------------- #
# E. 表格列数一致
# --------------------------------------------------------------------------- #
def is_table_row(line: str) -> bool:
    s = line.strip()
    return s.startswith("|") and s.count("|") >= 2


def table_cols(line: str) -> int:
    # 先剥掉行内代码（`` `...` ``），避免代码里的 "|" 被当成列分隔符
    s = re.sub(r"`[^`]*`", "", line).strip().strip("|")
    return len(s.split("|"))


def check_tables(root: Path, rep: Report):
    targets = sorted((root / "docs").glob("*.md"))
    for f in targets:
        lines = strip_fences(read_text(f)).splitlines()
        block = []
        start = 0
        for i, line in enumerate(lines, 1):
            if is_table_row(line):
                if not block:
                    start = i
                block.append((i, line))
            else:
                _flush_table(root, f, block, start, rep)
                block = []
        _flush_table(root, f, block, start, rep)


def check_fences(root: Path, rep: Report):
    """代码块 ``` 必须成对闭合（奇数即未闭合）。"""
    targets = sorted((root / "docs").glob("*.md"))
    for f in targets:
        n = len(re.findall(r"^\s*```", read_text(f), re.M))
        if n % 2 != 0:
            rep.error("E", rel(root, f), 0, f"代码块 ``` 未闭合（计数 {n} 为奇数）")


def _flush_table(root: Path, f: Path, block, start, rep: Report):
    if len(block) < 2:
        return
    counts = [(i, table_cols(line)) for i, line in block]
    # 以分隔行（---）为基准；没有分隔行则取最大值众数
    expected = None
    for i, line in block:
        if re.fullmatch(r"\|[\s:\-|]+\|", line.strip()):
            expected = table_cols(line)
            break
    if expected is None:
        expected = max(c for _, c in counts)
    for i, c in counts:
        if c != expected:
            rep.error("E", rel(root, f), i, f"表格列数 {c}，与基准 {expected} 不一致（表格断裂）")


# --------------------------------------------------------------------------- #
# F. 插件清单（源码 ↔ 文档）
# --------------------------------------------------------------------------- #
def check_plugins(root: Path, rep: Report):
    ctx = (root.parent / "CetToolDLLs" / "CetToolLibs" / "CetProductWizard"
           / "cettoolplugincontext.cpp")
    hashes = root.parent / "CetToolDLLs" / "cettooldlls_hashes.h"
    if not ctx.exists() and not hashes.exists():
        rep.note("F 跳过：未找到 CetToolDLLs（cettoolplugincontext.cpp / cettooldlls_hashes.h）")
        return

    names = set()
    if ctx.exists():
        names |= set(re.findall(r'"([A-Za-z0-9_]+\.dll)"', read_text(ctx)))
    if hashes.exists():
        names |= set(re.findall(r'HASH_([A-Za-z0-9_]+)_DLL', read_text(hashes)))
    # 归一化 hashes 里的名字（HASH_CetProgressPlugin_DLL → CetProgressPlugin.dll）
    norm = set()
    for n in names:
        n = n.strip()
        if n.endswith(".dll"):
            norm.add(n)
        else:
            norm.add(n + ".dll")

    docs_text = ""
    for f in [root / "README.md", root / "CLAUDE.md"] + sorted((root / "docs").glob("*.md")):
        if f.exists():
            docs_text += read_text(f)
    docs_lower = docs_text.lower()

    for n in sorted(norm):
        if n.lower() not in docs_lower:
            rep.warn("F", "docs/*.md", 0, f"源码加载的插件 {n} 未在文档中提及")


# --------------------------------------------------------------------------- #
# G. 版本宏值一致（宏表防漂移）
# --------------------------------------------------------------------------- #
def check_version_macros(root: Path, v, rep: Report):
    # 宏名 → (期望值, "该行确实带值"的判据正则)。判据正则只匹配"值"，不匹配路径/散文，
    # 避免把"提到 MyAppVersion 但不带值"的行误报。
    specs = {
        "APP_VERSION": (v["cur_full"], r"\d+\.\d+"),
        "TIP_VERSION": (v["release_date"], r"CXYQK\d+\.CDPK"),
        "PRODUCT_NAME": (v["product_name"], r"CetDevelopmentKit\d{3}"),
        "MyAppVersion": (v["cur_plain"], r"\d+\.\d+"),   # .iss
    }
    targets = [root / "README.md", root / "CLAUDE.md"] + sorted((root / "docs").glob("*.md"))
    for f in targets:
        if not f.exists():
            continue
        for i, line in enumerate(read_text(f).splitlines(), 1):
            for macro, (want, valpat) in specs.items():
                if macro not in line:
                    continue
                if not re.search(valpat, line):   # 该行没带值 → 跳过
                    continue
                if want not in line:
                    rep.error("G", rel(root, f), i,
                              f'{macro} 未含当前值 "{want}"（宏表可能已漂移）')


# --------------------------------------------------------------------------- #
# 工具
# --------------------------------------------------------------------------- #
def rel(root: Path, p: Path) -> str:
    try:
        return str(p.relative_to(root)).replace("\\", "/")
    except ValueError:
        return str(p)


# --------------------------------------------------------------------------- #
# 主流程
# --------------------------------------------------------------------------- #
def main():
    ap = argparse.ArgumentParser(description="CetDevelopmentKit 全量审核机器护栏")
    ap.add_argument("--list", action="store_true", help="打印推导出的源码事实")
    args = ap.parse_args()

    root = Path(__file__).resolve().parent.parent
    rep = Report()

    v = parse_version(root, rep)
    if v is None:
        emit(rep)
        return 1

    if args.list:
        print("=== 源码事实（推导）===")
        print(f"  version     : V{v['cur_plain']}" + ("" if v["is_release"] else f" (补丁 {v['patch']})"))
        print(f"  APP_VERSION : {v['cur_full']}")
        print(f"  PRODUCT_NAME: {v['product_name']}")
        print(f"  RELEASE_DATE: {v['release_date']}")
        print(f"  TIP_VERSION : {v['tip_version']}")
        print()

    check_version(root, v, rep)
    check_stale(root, v, rep)
    check_pairing(root, rep)
    check_links(root, rep)
    check_tables(root, rep)
    check_fences(root, rep)
    check_plugins(root, rep)
    check_version_macros(root, v, rep)

    emit(rep)
    return 1 if rep.errors else 0


def emit(rep: Report):
    print("docs/doc_check.py —— 全量审核回归护栏")
    print("=" * 60)
    if rep.notes:
        for n in rep.notes:
            print(f"  ℹ️  {n}")
    for section, file, line, msg in rep.errors:
        loc = f"{file}:{line}" if line else file
        print(f"  🔴 [{section}] {loc}  {msg}")
    for section, file, line, msg in rep.warns:
        loc = f"{file}:{line}" if line else file
        print(f"  🟡 [{section}] {loc}  {msg}")
    print("-" * 60)
    if rep.errors:
        print(f"❌ 未通过：{len(rep.errors)} 个错误，{len(rep.warns)} 个警告")
    else:
        print(f"✅ 通过（{len(rep.warns)} 个警告）")


if __name__ == "__main__":
    sys.exit(main())
