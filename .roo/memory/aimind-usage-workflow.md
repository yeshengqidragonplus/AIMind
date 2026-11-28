# AIMind 使用流程 (运行时)

AIMind 是"给 LLM 用的图书馆卡片目录":录入资源(打标签+写卡片),按分类+关键词检索。工具不做思考,摘要/标签/分类由调用方(LLM)决定。

## 运行前提
- **已全局安装**:`uv tool install e:\AIProject\AIMInd` 后,`aimind` 是全局命令(`C:\Users\zhe.huang\.local\bin\aimind.exe`,已在 PATH),**任何目录**可直接用,无需 `cd`、无需 `uv run`。
- 用法:`aimind --kb D:\Doc\KB <命令>`(旧方式 `cd /d e:\AIProject\AIMInd && uv run aimind --kb D:\Doc\KB <命令>` 已废弃,仅在全局安装失效时作回退)。
- 代码更新后重装:`uv tool install --reinstall e:\AIProject\AIMInd`。
- 知识库目录(由 `--kb` 指定)可与项目目录不同;也可设环境变量省 `--kb`:`set AIMIND_KB=D:\Doc\KB`。
- **用户当前知识库目录:`D:\Doc\KB`**(已录入 iOS 发布相关文档,标签含 ios/app_store_review/code_obfuscation/code_signing/jenkins 等)。
- 执行命令要套 PowerShell+UTF-8 前缀避免中文乱码(见 windows-cmd-encoding.md)。

## 核心工作流(录入一条资源,两步)
1. **先声明标签**(硬规则:未声明标签会被 `check` 拒绝):
   `aimind --kb D:\Doc\KB tags declare <标签> --desc "说明"`
   录入前先 `tags --json` 看已有标签,复用而非重造。
2. **录入**(add 自动导入文件副本进 `resources/<id>/`、写卡片、过 check、提交 git):
   `aimind --kb D:\Doc\KB add <文件路径> --summary "..." --keywords "词1,词2" --tags "标签1,标签2" --collection "域/子域" --json`
   - 返回 `{"pass":true,...}` 即成功;`pass:false` 看 `problems` 用 `edit` 修复后重 `check`。
   - `add` 第一个参数是原始文档完整路径,放哪都行,工具自动复制副本进 KB。

## 检索(三级漏斗)
- 第一级(标签/分类):`recall --tag <标签> --json`
- 第二级(关键词命中卡片):`recall --keyword <词> --json`
- 第三级(扫原文,词只在正文不在卡片时):`recall --keyword <词> --scan --json`
- 至少给一个 `--collection`/`--tag`/`--keyword`,否则退出码 2。
- 打分:关键词命中关键词 2.0、命中摘要 1.0、正文扫描 0.5;按 (分数,热度) 排序。

## 其他命令
- `edit <id> --add-tag/--rm-tag/--summary/--keywords/--add-collection/--rm-collection`
- `collections --json`(分类视图,derived 派生 / explicit 手工)
- `tags --json`(词表+使用计数)
- `check <id> --json`(校验单条,完成门禁);`check --json`(不带ID=全库lint)
- `link <a> <b> --type hierarchy|correspondence|derived-from|related`

## 关键规则
- 标签格式:小写 snake_case,`TAG_RE`/`COLLECTION_RE` 也接受中文(`一-鿿`)。
- **标签要覆盖"交叉查询维度"**(实测踩坑):`recall --tag A --tag B` 是**交集**过滤
  (`all(t in card.attributes)`)。录入逆向案例时若只打了细分标签(`hybridclr`/`yooasset`/`decryption`)
  而漏掉领域主标签(`reverse_engineering`),则"Unity 逆向"这类组合查询会召回不全。
  自检方法:录入后用 2~3 组**双标签交叉**查询验证目标卡片是否都在结果里
  (如 `--tag unity --tag reverse_engineering`),缺则 `edit <id> --add-tag <标签>` 补。
- **关键词匹配是双向子串**(`q in kw or kw in q`,见 `retrieval.py:70`):查 `Unity逆向` 能命中
  含 `Unity` 关键词的卡片。好处是容错,代价是宽泛查询会召回一堆弱相关卡片——
  要精确定位就用**多标签交叉**而非单个宽关键词。
- 退出码:`0` 成功 / `1` check 失败 / `2` 用法或引擎错误。
- `--keywords`/`--tags` 逗号分隔;`--collection`/`--tag` 可重复多次。
- 近重复标签(`il2cppdumper`含`il2cpp`等)需 `--force` 声明,但 `check` 仍报警告;解法是合并为同义词(见 windows-cmd-encoding.md)。
- `promote`/`forget`/`stats`/`refine`/`cache` 尚未实现,别调用。
- 集合成员关系是**派生**的(`Card.effective_collections()` = `set(属性) | set(集合)`),无成员表,加标签即入对应集合。

## KB 目录结构(init 生成)
```
<KB>/  AIMIND.md(规则) · cards/<id>.md(JSON front-matter+摘要) · resources/<id>/<文件>
       catalog/{vocabulary,relationships}.json · .aimind/state/(git忽略的热度) · .git/
```

## 多语言检索注意
检索是纯子串匹配 + 仅 `.lower()`,不跨语言。中文查"内存"查不到英文"memory"。
- 调用方 LLM 应在 `recall` 前自行把问题拆成中英双语关键词传入。
- 录入时关键词尽量补双语(如 `内存,memory`)。
- 详见 `D:\Doc\KB\多语言检索方案.md`。
