# 如何让其他 AI 使用 AIMind

AIMind 的设计定位:CLI-only 的"哑工具",外部 LLM 通过 **shelling out**(执行命令)使用。无 MCP server、无 embedding、无向量库。所有判断(摘要/标签/关键词/集合)由外部 LLM 完成,工具只负责存、查、机械校验。

## 核心原理(CLAUDE.md 锁定)
- **接口**:CLI + `--json` 输出 + 退出码(0 成功 / 1 check 失败 / 2 用法错误)。
- 外部 LLM 的工作:读资源 -> 写摘要/选标签/选集合 -> 调 `add`/`check` 录入;或调 `recall` 检索。
- `--json` 让输出机器可解析,适合任何能执行 shell 命令的 AI。

## 全局安装(解决"必须 cd 到项目目录"问题)
默认 `uv run aimind` 必须在项目目录 `e:\AIProject\AIMInd`(有 pyproject.toml)下执行,离开就报 `Failed to spawn`。用 `uv tool install` 安装成全局命令后,**任何目录**都能直接用 `aimind`,无需 `cd`、无需 `uv run`:

```
uv tool install e:\AIProject\AIMInd
```

- 安装后可执行文件在 `C:\Users\zhe.huang\.local\bin\aimind.exe`(已在 PATH)。
- 验证:`where aimind` 有结果;在 C 盘根目录执行 `aimind --kb D:\Doc\KB recall --tag ios --json` 成功。
- 用法变为:`aimind --kb D:\Doc\KB <命令>`(去掉 `uv run` 和 `cd`)。
- 代码更新后重装:`uv tool install --reinstall e:\AIProject\AIMInd`。
- 注意:全局安装后仍可能被纯 cmd.exe 的 GBK 编码影响中文显示,执行命令仍建议套 PowerShell+UTF-8 前缀(见下文命令前缀)。

## 三种集成路径

### 路径A:能执行命令的 AI(Roo/Cline/Claude Code 等)
直接给 AI 一份"使用说明"(如 kb-ingest skill 或 AGENTS.md),让它执行 `uv run aimind --kb D:\Doc\KB <命令>`。本仓库的 `.roo/memory/aimind-usage-workflow.md` 就是现成的操作手册,`kb-ingest` skill 是完整的录入流程范例。
- 关键:执行命令要套 PowerShell+UTF-8 前缀(见 windows-cmd-encoding.md),否则中文乱码。

### 路径B:不支持执行命令的 AI(ChatGPT 网页版/豆包等纯对话 AI)
这类 AI 无法直接调命令,但可以:
1. 你把 `recall --json` 的输出粘给它,让它基于知识库内容回答;
2. 或让它生成"录入指令"(summary/keywords/tags),你复制到终端执行。
本质:AI 当大脑,人当手脚。

### 路径C:通过 MCP 桥接(进阶,需开发)
AIMind 当前**无 MCP server**(搜 mcp/MCP/server/stdio 零结果)。若要让支持 MCP 的 AI(如 Claude Desktop)直接调用,需自己写一个 MCP server 把 aimind 命令封装成 MCP tool。可参考 create-mcp-server skill。当前未实现。

## 给 AI 的最小使用说明(可直接粘贴)
```
AIMind 是知识库工具,在 e:\AIProject\AIMInd 用 uv run 执行,知识库在 D:\Doc\KB。
录入:先 tags declare 声明标签 -> add 文件(--summary/--keywords/--tags/--collection) -> check。
检索:recall --tag/--keyword/--collection(--scan 扫全文),至少给一个过滤条件,否则退出码2。
退出码:0 成功 / 1 check失败 / 2 用法错误。
所有命令套 PowerShell+UTF-8 前缀避免中文乱码。
```
