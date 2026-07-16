AIMind — 给大模型用的"图书馆卡片目录"
=====================================

AIMind 的唯一职责:让大模型快速找到它需要的那条知识。工作方式就像图书馆:
你(或驱动它的大模型)给每份资源打标签、写一张索引卡片,之后按分类和关键词
快速查找。工具本身刻意做成"哑工具"——只负责存、查、机械校验;所有判断
(写概括、选标签/集合/关系)都由调用它的大模型完成。它不是训练模型,也不会
改写你的知识。不用 embedding、不用向量数据库——这是刻意的设计决定。

环境要求
--------
- Python 3.10+
- git(macOS 自带;Windows 需安装 "Git for Windows")
- uv(推荐)或 pip

安装
----
    uv sync                # 在仓库根目录执行;自动创建 .venv 并装好所有依赖
    uv run aimind --help   # 或直接用 .venv/bin/aimind(Windows: .venv\Scripts\aimind)

快速上手
--------
    # 1. 创建一个知识库(任意目录,和本代码仓库无关)
    aimind --kb ~/kb init

    # 2. 标签必须先声明再使用(标签是整个系统的"事实层")
    aimind --kb ~/kb tags declare android --desc "Android 平台"
    aimind --kb ~/kb tags declare memory

    # 3. 录入资源:把文件导入知识库 + 写好索引卡片
    aimind --kb ~/kb add notes/android-16k.md \
        --summary "Android 应用迁移到 16KB 内存页的操作步骤" \
        --keywords "16k,page_size,内存对齐" \
        --tags "android,memory" \
        --collection google/android_handbook

    # 4. 通过 check 关卡,这份资源才算"完成"
    aimind --kb ~/kb check android-16k

    # 5. 之后按三级漏斗查找(能在上层解决就不往下走)
    aimind --kb ~/kb recall --tag android            # 第一级:集合定位
    aimind --kb ~/kb recall --keyword 16k            # 第二级:卡片关键词
    aimind --kb ~/kb recall --keyword elf --scan     # 第三级:全文扫描兜底

    # 新知识落在旧资源上 = 补标签("光是电磁波"场景)
    aimind --kb ~/kb edit light --add-tag electromagnetic

设置环境变量 AIMIND_KB=<目录> 可以省去每次输 --kb。

大模型的标准录入流程(ingest loop)
----------------------------------
1. aimind tags --json          —— 先看已有哪些标签:能复用就复用,别重造
2. aimind collections --json   —— 再看已有集合和关系
3. 阅读资源本身 + 知识库里的 AIMIND.md 约定文件
4. aimind add ...(需要关系时再 aimind link A B --type ...)
5. aimind check <id> —— 不通过就用 aimind edit 修,再查,直到通过

所有检索/查看类命令都支持 --json,输出机器可解析。
退出码:0 = 成功,1 = check 未通过,2 = 用法/引擎错误。

命令一览
--------
    init          创建知识库(约定文件、目录结构、git 历史)
    add           录入资源(--summary --keywords --tags --collection)
    edit          修改卡片(--add-tag/--rm-tag/--summary/--keywords/...)
    recall        检索(--collection/--tag/--keyword/--scan/-k/--json)
    check [id]    校验关卡;不带 id = 全库体检(等价于 lint)
    tags          列出词表;tags declare <标签> 声明新标签
    collections   列出集合(由标签派生 + 显式路径)和关系
    link          建类型化关系:--type hierarchy|correspondence|derived-from|related

注意事项
--------
- 标签是事实,集合是标签的自动倒影。只改标签,归属自动跟随。唯一必须守住
  的纪律是标签词表的一致性——近似标签会被拦截(已有 has_wings 时再声明
  winged 会被拒绝,确有需要可加 --force)。
- 不要在知识库目录里自己跑 git。AIMind 每次成功变更都会自动提交,这份
  历史就是你的"后悔药"。想回滚一次糟糕的重组:先只读地看 git log,让
  大模型用 aimind 命令改回来;万不得已再 git revert。
- 不要手工编辑 cards/、resources/、catalog/ 下的文件——一律走命令,校验
  和历史才不会乱。唯一例外是 AIMIND.md:它就是给你改的约定文件。
- .aimind/state/(热度计数)是运行状态,已被 git 忽略。不要纳入版本管理;
  删掉它只会清零访问统计,不丢知识。
- 原始文件是"事实地基",核心功能永远不会硬删除它们。
- 图片/二进制文件无法被全文扫描,卡片(概括 + 关键词)是它们唯一的检索
  入口——这类资源的卡片要写得格外用心。
- 单用户、单会话。并发写入是明确的非目标。
- 跨平台:纯 Python、全程 UTF-8;指针统一存正斜杠,同一个知识库可以在
  macOS / Linux / Windows 之间用 git 同步。已在 macOS 实测;Windows 理论
  可用但尚未实际验证过。
- 尚未实现:promote、forget、stats、refine(详见 CLAUDE.md)。

开发
----
    uv run pytest                     # 端到端测试
    uv run ruff check aimind tests    # 静态检查
    uv run ruff format aimind tests   # 格式化

设计思路与架构说明见 CLAUDE.md;English documentation: readme.txt。
