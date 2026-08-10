#!/usr/bin/env python3
r"""AIMind 知识库跨机同步工具（git bundle 离线方案）。

用法:
    # 电脑A：导出 bundle（生成一个 .bundle 文件，U盘/网盘拷到电脑B）
    aimind-sync export --kb D:\Doc\KB -o E:\kb-sync.bundle

    # 电脑B：从 bundle 导入同步（合并两边各自的变更）
    aimind-sync import --kb D:\Doc\KB -i E:\kb-sync.bundle

    # 电脑B：同步完后，再导出反向 bundle 给电脑A
    aimind-sync export --kb D:\Doc\KB -o E:\kb-sync-back.bundle

原理:
    知识库本身是 git 仓库，每次 add/edit/declare 都是一个 commit。
    - export: git bundle create → 把本机全部 commit 打包成一个文件。
    - import: git fetch bundle → 合并；对 catalog 下的 vocabulary.json /
      relationships.json 做 union 合并（取两边并集），避免手动解冲突。
    - cards/ 和 resources/ 是按 id 命名的独立文件，git merge 自动合并，
      同一 id 被两边各自编辑时才需人工裁决。

前置条件:
    - 两台机器都装了 git（aimind 依赖它，一定有）。
    - 两台机器的知识库源于同一份初始 clone（有共同祖先 commit）。
      如果是完全独立 init 的库，import 会提示无共同祖先，需用 --allow-unrelated。
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
import tempfile
from pathlib import Path


# ── git helper ──────────────────────────────────────────────────────────────

def _git(kb: Path, *args: str, check: bool = True, capture: bool = True) -> subprocess.CompletedProcess:
    return subprocess.run(
        ["git", "-C", str(kb), *args],
        capture_output=capture,
        text=True,
        encoding="utf-8",
        errors="replace",
        check=check,
    )


def _git_out(kb: Path, *args: str) -> str:
    return _git(kb, *args).stdout.strip()


# ── export ─────────────────────────────────────────────────────────────────

def cmd_export(kb: Path, output: Path) -> None:
    """导出：把当前知识库全部历史打成 bundle 文件。"""
    # 确保工作区干净（有未提交改动时先提交，或警告）
    status = _git_out(kb, "status", "--porcelain")
    if status:
        print("⚠ 工作区有未提交的改动，先提交再导出：", file=sys.stderr)
        print(status, file=sys.stderr)
        print("\n请在知识库目录运行 aimind 命令触发提交，或手动 git add+commit。", file=sys.stderr)
        sys.exit(1)

    branch = _git_out(kb, "branch", "--show-current") or "master"
    bundle_path = output.resolve()

    # git bundle create <file> <branch>
    r = _git(kb, "bundle", "create", str(bundle_path), branch, check=False)
    if r.returncode != 0:
        print(f"✗ git bundle create 失败:\n{r.stderr}", file=sys.stderr)
        sys.exit(2)

    size_mb = bundle_path.stat().st_size / (1024 * 1024)
    print(f"✓ 导出成功: {bundle_path}  ({size_mb:.2f} MB)")
    print(f"  分支: {branch}")
    print(f"  拷贝此文件到另一台电脑，然后运行:")
    print(f"  aimind-sync import --kb <目标KB> -i \"{bundle_path}\"")


# ── import ──────────────────────────────────────────────────────────────────

def _git_show_json(kb: Path, ref: str, path: str) -> list:
    """从指定 git ref 读取 JSON 文件，返回 list（不存在返回空 list）。"""
    r = _git(kb, "show", f"{ref}:{path}", check=False, capture=True)
    if r.returncode != 0:
        return []
    text = r.stdout.strip()
    if not text:
        return []
    return json.loads(text)


def _merge_vocab(kb: Path) -> bool:
    """合并 vocabulary.json：取 HEAD（本地）和 MERGE_HEAD（远端）两边并集。

    冲突时工作区的文件含有 <<<<<<< 标记，不能直接读。
    用 git show HEAD: / git show MERGE_HEAD: 读干净版本。
    """
    vocab_path = kb / "catalog" / "vocabulary.json"
    if not vocab_path.is_file():
        return False

    ours = _git_show_json(kb, "HEAD", "catalog/vocabulary.json")
    theirs = _git_show_json(kb, "MERGE_HEAD", "catalog/vocabulary.json")

    # union by name
    merged: dict[str, dict] = {}
    for entry in ours + theirs:
        name = entry["name"]
        if name not in merged:
            merged[name] = dict(entry)  # 浅拷贝，避免修改原始
        else:
            existing = merged[name]
            # description 取非空者
            if not existing.get("description") and entry.get("description"):
                existing["description"] = entry["description"]
            # synonyms 取并集
            syns = set(existing.get("synonyms", [])) | set(entry.get("synonyms", []))
            existing["synonyms"] = sorted(syns)

    result = sorted(merged.values(), key=lambda e: e["name"])

    # 检查是否有变化（跟本地 HEAD 版本比较）
    old_sorted = sorted(ours, key=lambda e: e["name"])
    if json.dumps(old_sorted, ensure_ascii=False, indent=2) == json.dumps(result, ensure_ascii=False, indent=2):
        return False

    vocab_path.write_text(
        json.dumps(result, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return True


def _merge_rels(kb: Path) -> bool:
    """合并 relationships.json：取 HEAD 和 MERGE_HEAD 两边并集，去重。"""
    rels_path = kb / "catalog" / "relationships.json"
    if not rels_path.is_file():
        return False

    ours = _git_show_json(kb, "HEAD", "catalog/relationships.json")
    theirs = _git_show_json(kb, "MERGE_HEAD", "catalog/relationships.json")

    seen = set()
    merged = []
    for rel in ours + theirs:
        key = (rel["src"], rel["dst"], rel["type"])
        if key not in seen:
            seen.add(key)
            merged.append(rel)

    if len(merged) == len(ours):
        return False

    rels_path.write_text(
        json.dumps(merged, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )
    return True


def cmd_import(kb: Path, bundle: Path, allow_unrelated: bool = False) -> None:
    """导入：从 bundle 拉取并合并另一台机器的变更。"""
    bundle_path = bundle.resolve()
    if not bundle_path.is_file():
        print(f"✗ bundle 文件不存在: {bundle_path}", file=sys.stderr)
        sys.exit(2)

    # 检查工作区
    status = _git_out(kb, "status", "--porcelain")
    if status:
        print("⚠ 工作区有未提交的改动，先提交再导入。", file=sys.stderr)
        print(status, file=sys.stderr)
        sys.exit(1)

    branch = _git_out(kb, "branch", "--show-current") or "master"

    # 1. fetch bundle 到 FETCH_HEAD
    print(f"⬇ 从 bundle 拉取...")
    r = _git(kb, "fetch", str(bundle_path), f"{branch}:bundle-incoming",
             check=False)
    if r.returncode != 0:
        stderr = r.stderr
        if "refusing to merge unrelated histories" in stderr or "no common" in stderr.lower():
            if allow_unrelated:
                pass  # 下面 merge 时加 --allow-unrelated-histories
            else:
                print("✗ 两边知识库无共同祖先（可能是独立 init 的）。", file=sys.stderr)
                print("  加 --allow-unrelated 参数重试。", file=sys.stderr)
                sys.exit(2)
        else:
            print(f"✗ git fetch 失败:\n{stderr}", file=sys.stderr)
            sys.exit(2)

    # 2. merge（保留 union 合并的 catalog 文件）
    print("🔀 合并...")
    merge_args = ["merge", "bundle-incoming", "--no-edit"]
    if allow_unrelated:
        merge_args.append("--allow-unrelated-histories")
    r = _git(kb, *merge_args, check=False)

    if r.returncode != 0:
        # 合并冲突 — 对 catalog JSON 自动 union 合并，其余提示人工
        print("⚠ 自动合并遇到冲突，尝试智能合并 catalog 文件...", file=sys.stderr)

        vocab_changed = _merge_vocab(kb)
        rels_changed = _merge_rels(kb)

        if vocab_changed:
            _git(kb, "add", "catalog/vocabulary.json")
            print("  ✓ vocabulary.json 已合并（取并集）")
        if rels_changed:
            _git(kb, "add", "catalog/relationships.json")
            print("  ✓ relationships.json 已合并（取并集）")

        # 检查还有没有其他冲突
        remaining = _git_out(kb, "diff", "--name-only", "--diff-filter=U")
        if remaining:
            _git(kb, "commit", "--no-edit", check=False)
            print(f"\n⚠ 以下文件仍有冲突需手动裁决:\n{remaining}", file=sys.stderr)
            print("  解决后运行: git add <文件> && git commit", file=sys.stderr)
        else:
            _git(kb, "commit", "--no-edit")
            print("✓ 合并完成")
    else:
        # merge 成功（fast-forward 或自动合并无冲突）
        # git 已正确合并所有文件，无需额外处理
        print("✓ 合并完成（无冲突）")

    # 清理临时分支
    _git(kb, "branch", "-D", "bundle-incoming", check=False)

    print(f"\n✓ 同步完成! 当前知识库: {kb}")
    print(f"  最后提交: {_git_out(kb, 'log', '--oneline', '-1')}")

    # 运行 check 验证
    print("\n🔍 运行 check 验证知识库完整性...")
    r = subprocess.run(
        ["aimind", "--kb", str(kb), "check", "--json"],
        capture_output=True, text=True, encoding="utf-8", errors="replace",
    )
    try:
        result = json.loads(r.stdout)
        if result.get("pass"):
            print("  ✓ check 通过，知识库完整")
        else:
            problems = result.get("problems", [])
            print(f"  ⚠ check 发现 {len(problems)} 个问题:")
            for p in problems[:5]:
                print(f"    - {p}")
            if len(problems) > 5:
                print(f"    ...还有 {len(problems)-5} 个")
    except json.JSONDecodeError:
        print("  (check 输出无法解析，请手动运行 aimind check 确认)")


# ── main ────────────────────────────────────────────────────────────────────

def main() -> None:
    parser = argparse.ArgumentParser(
        description="AIMind 知识库跨机同步（git bundle 离线方案）",
        formatter_class=argparse.RawDescriptionHelpFormatter,
        epilog="""
示例:
  # 电脑A导出
  aimind-sync export --kb D:\\Doc\\KB -o E:\\kb.bundle

  # 电脑B导入
  aimind-sync import --kb D:\\Doc\\KB -i E:\\kb.bundle

  # 两边独立 init 过（无共同祖先）
  aimind-sync import --kb D:\\Doc\\KB -i E:\\kb.bundle --allow-unrelated
""",
    )
    sub = parser.add_subparsers(dest="cmd", required=True)

    p_export = sub.add_parser("export", help="导出知识库为 bundle 文件")
    p_export.add_argument("--kb", required=True, help="知识库目录")
    p_export.add_argument("-o", "--output", required=True, help="输出 bundle 文件路径")

    p_import = sub.add_parser("import", help="从 bundle 导入并合并")
    p_import.add_argument("--kb", required=True, help="知识库目录")
    p_import.add_argument("-i", "--input", required=True, help="输入 bundle 文件路径")
    p_import.add_argument("--allow-unrelated", action="store_true",
                          help="允许合并不相关的历史（独立 init 的库）")

    args = parser.parse_args()
    kb = Path(args.kb).resolve()

    if not (kb / ".git").is_dir():
        print(f"✗ {kb} 不是 git 仓库（非 AIMind 知识库目录？）", file=sys.stderr)
        sys.exit(2)

    if args.cmd == "export":
        cmd_export(kb, Path(args.output))
    elif args.cmd == "import":
        cmd_import(kb, Path(args.input), args.allow_unrelated)


if __name__ == "__main__":
    main()
