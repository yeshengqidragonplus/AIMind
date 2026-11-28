# vocabulary.json BOM 崩溃已修复（2026-11-10）

## 现象
`D:\Doc\KB\catalog\vocabulary.json` 曾被 PowerShell（`ConvertTo-Json` 风格缩进）重写，带上 UTF-8 BOM。
`FsStore.read_json` 用 `encoding="utf-8"` 读取 → `json.loads` 抛
`JSONDecodeError: Unexpected UTF-8 BOM`，导致 **所有 aimind 命令**（tags/collections/add/check/recall）全部崩溃。

## 修复
`aimind/store/fs_store.py` 的 `read_json` 改为 `encoding="utf-8-sig"`（有无 BOM 都正确），
并 `uv tool install --reinstall e:\AIProject\AIMInd` 重装全局命令生效。

## 预防
- 不要用 PowerShell `ConvertTo-Json`/`Out-File` 手工改写 KB 的 catalog JSON（会引入 BOM）；
  一律走 aimind 命令（README 也明确禁止手工编辑 catalog/）。
- 若未来再遇 `Unexpected UTF-8 BOM`，先确认全局安装是否为修复后的版本
  （`uv tool install --reinstall`），再检查 KB JSON 文件头三字节是否 `EF BB BF`。

## 附：中文文件名录入坑
`slugify()` 会剔除非 ASCII 字符，中文文件名（如 `逆向经验总结.html`）的卡片 id 会退化成
`resource`/`resource-N`（KB 里已有的两张 `resource` 卡即由此产生）。
录入中文命名文档时，先复制一份英文 kebab-case 命名的副本再 `add`，id 才有语义。
