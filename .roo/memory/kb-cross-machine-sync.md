# KB 跨机同步方案 (git bundle 离线)

用户在两台电脑使用同一个 KB (D:\Doc\KB)，需要离线同步。KB 本身是 git 仓库（每次 add/edit/declare 自动 commit），无远程仓库。

## 方案
- 脚本 `scripts/aimind-sync.py`：export 导出 git bundle 文件 / import 导入并合并。
- 说明文档 `scripts/README-sync.md`。
- 用户选择不依赖网络（git bundle + U盘/网盘拷贝）。

## 关键实现
- export：`git bundle create <file> <branch>`，生成约 2MB 的单文件。
- import：`git fetch bundle -> merge`，对 `catalog/vocabulary.json` 和 `catalog/relationships.json` 做并集合并（用 `git show HEAD:` / `git show MERGE_HEAD:` 读干净版本，不读冲突标记文件）。
- 合并后自动跑 `aimind check --json` 验证。
- `.aimind/state/`（热度）是 git 忽略的，不同步（按设计如此）。

## 坑
- git merge 冲突时工作区的 JSON 文件含 `<<<<<<< HEAD` 标记，`json.loads` 直接读会崩。解法：用 `git show <ref>:<path>` 读 ref 的干净版本。
- merge 成功（无冲突）时没有 MERGE_HEAD，不需要再 union 合并，git 已正确处理。
- 两边各自独立 init 的 KB 无共同祖先，import 需加 `--allow-unrelated`。

## 测试
已用 KB 副本 (D:\Doc\KB-TestSync) 验证：两边各 declare 不同标签 -> export/import -> 合并后两边标签都在（26个，原24+各自1）。
