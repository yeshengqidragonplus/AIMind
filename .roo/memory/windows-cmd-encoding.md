# Windows cmd 编码坑 (KB 运行时)

在 Windows cmd.exe 下运行 `uv run aimind` 时,git 子进程输出会被 `gbk` codec 解码,中文 commit message / 文件名会触发 `UnicodeDecodeError: 'gbk' codec can't decode byte ...`。

## 影响范围
- `add` / `edit` / `link` / `declare_tag` 等会触发 `FsStore.commit()` 的命令都会出现该异常堆栈。
- **该异常不阻断写入**:卡片、资源、词汇表、relationships 都正确落盘,`{"pass":true}` 正常返回,git 提交也成功。
- `--json` 输出里的中文在终端显示为乱码,但**文件本身存的是 `ensure_ascii=False` 的正确 UTF-8**(见 `write_json` / `Card.to_markdown`)。

## 规避(已验证可用)

### 方案A:PowerShell + UTF-8 前缀(推荐,执行命令时用)
直接在 cmd.exe 里调用 PowerShell 并强制 UTF-8,前缀固定这样写:
```powershell
powershell -NoProfile -Command "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; $env:PYTHONUTF8='1'; cd e:\AIProject\AIMInd; uv run aimind --kb D:\Doc\KB <命令>"
```
- `[Console]::OutputEncoding=...UTF8` 让 PowerShell 把子进程字节流按 UTF-8 解码再输出。
- `$env:PYTHONUTF8='1'` 让 Python 自身用 UTF-8 模式(stdout/stderr/文件默认编码)。
- 两者配合后,`--json` 中文、git commit message、文件名全部正常显示。
- 实测:`tags declare` / `add` / `recall` / `check` / `collections` 的中文输出全部干净。

### 方案B:只读类命令直接读文件
`tags --json` / `collections --json` 的结果与 `catalog/vocabulary.json`、`catalog/relationships.json` 内容一致,直接用 `read_file` 读 JSON 文件即可,完全绕开终端编码。

### 通用原则
- 读取结果以读文件为准,不要信纯 cmd.exe 回显的乱码。
- 纯 cmd.exe(无前缀)下中文必乱;以上 PowerShell 前缀是确定性解法。
- 文件本身存的永远是 `ensure_ascii=False` 的正确 UTF-8(见 `write_json` / `Card.to_markdown`),乱码只是终端显示问题,不影响落盘。

# 近重复标签命名坑

`near_duplicate()` 会去掉下划线后做子串匹配,导致以下组合被判定近重复(需 `--force` 声明):
- `il2cppdumper` 包含 `il2cpp`
- `frida_hook` 包含 `frida`
- `batch_decompilation` 包含 `decompilation`

`--force` 能声明,但 `check`(全库 lint)仍会报 `vocab-near-duplicate` 警告(exit 1)。
解法:把子概念标签作为主标签的 **synonym** 合并进 `vocabulary.json`,然后用 `edit --rm-tag <子标签>` 从卡片移除。合并后同义词仍在 `vocab_names()` 中,既满足 `check`,又不丢检索语义(同义词也参与匹配)。
