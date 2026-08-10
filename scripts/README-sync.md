# 知识库跨机同步指南

两台电脑各自录入知识，时间久了内容会不一致。AIMind 知识库本身是 git 仓库，
本指南用 **git bundle**（离线打包文件）+ U盘/网盘传输，无需联网即可同步。

## 前置条件

- 两台电脑都装了 git（aimind 依赖它，一定有）。
- 两台电脑都装了 Python 3.10+（aimind 依赖它）。
- 同步脚本在：`e:\AIProject\AIMInd\scripts\aimind-sync.py`（两台电脑都需要有）。
- **两台电脑的知识库必须源于同一份初始拷贝**（有共同 git 祖先）。
  如果是各自独立 `aimind init` 的，导入时加 `--allow-unrelated` 参数。

## 核心命令（只需记两个）

### 1. 导出（在"有新内容要分享"的电脑上）

```powershell
python e:\AIProject\AIMInd\scripts\aimind-sync.py export --kb D:\Doc\KB -o E:\kb-sync.bundle
```

- 生成一个 `.bundle` 文件（约 2MB），里面包含完整的知识库历史。
- 把这个文件用 U盘/网盘 拷到另一台电脑。

### 2. 导入（在"要接收新内容"的电脑上）

```powershell
python e:\AIProject\AIMInd\scripts\aimind-sync.py import --kb D:\Doc\KB -i E:\kb-sync.bundle
```

- 自动合并两边的变更：新增的卡片/资源/标签都会保留。
- 对 `catalog/vocabulary.json` 和 `catalog/relationships.json` 做并集合并，
  两边各自声明的标签都会保留，不丢数据。
- 合并后自动运行 `aimind check` 验证完整性。

## 完整的来回同步流程

```
  电脑A (有新知识)              电脑B (也要这些知识)
  ┌──────────────┐             ┌──────────────┐
  │ 1. export     │             │              │
  │   → kb.bundle │ ──U盘──→   │ 2. import    │
  │               │             │   ← kb.bundle│
  │               │             │   (合并完成) │
  │               │             │              │
  │               │  ←──U盘──   │ 3. export    │
  │ 4. import     │             │   → kb-back  │
  │   ← kb-back   │             │     .bundle  │
  │   (合并完成)  │             │              │
  └──────────────┘             └──────────────┘

  现在两边内容完全一致了！
```

**步骤详解：**

1. **电脑A导出**：运行 export，生成 `kb-sync.bundle`，用U盘拷到电脑B。
2. **电脑B导入**：运行 import，电脑B获得电脑A的全部新内容。
3. **电脑B导出**：运行 export（电脑B现在有两边内容），生成 `kb-sync-back.bundle`，拷回电脑A。
4. **电脑A导入**：运行 import，电脑A获得电脑B之前的新内容。
5. 完成！两边完全同步一致。

> 以后每次有新内容要同步，重复步骤 1-4 即可。

## 命令参数说明

```
aimind-sync export --kb <知识库目录> -o <输出bundle路径>

aimind-sync import --kb <知识库目录> -i <输入bundle路径> [--allow-unrelated]
```

| 参数 | 说明 |
|------|------|
| `--kb` | 知识库目录（如 `D:\Doc\KB`） |
| `-o / --output` | 导出时输出 bundle 文件路径 |
| `-i / --input` | 导入时输入 bundle 文件路径 |
| `--allow-unrelated` | 两边知识库是各自独立 init 的（无共同 git 祖先）时使用 |

## 注意事项

### 不会同步的内容
- `.aimind/state/` 下的热度计数（`access_count`）—— 这是 git 忽略的本地使用数据，
  按设计不同步。这是合理的：每台电脑的"常用程度"不同。

### 合并冲突处理
- **标签表 (`vocabulary.json`)** 和 **关系表 (`relationships.json`)**：
  脚本自动做并集合并，不丢数据，无需人工干预。
- **卡片 (`cards/<id>.md`)** 和 **资源文件 (`resources/<id>/`)**：
  按 id 命名的独立文件，git 自动合并。
  如果两边编辑了**同一张卡片**（同一 id），git 会报冲突，需要人工裁决：
  ```powershell
  cd D:\Doc\KB
  # 查看冲突文件
  git diff --name-only --diff-filter=U
  # 编辑冲突文件，删除 <<<<<<< / ======= / >>>>>>> 标记，保留想要的内容
  # 解决后提交
  git add <冲突文件>
  git commit
  ```

### 导入前确保工作区干净
- 脚本会检查 git 工作区状态，有未提交改动时会拒绝导入。
- 先在知识库目录运行 aimind 命令（会自动提交），或手动 `git add -A && git commit`。

### 两边各自 init 的知识库
- 如果两台电脑是各自运行 `aimind init` 创建的（不是互相拷贝的），
  导入时需加 `--allow-unrelated`：
  ```powershell
  python aimind-sync.py import --kb D:\Doc\KB -i E:\kb-sync.bundle --allow-unrelated
  ```

## 快速参考（可粘贴）

```powershell
# 电脑A：导出（PowerShell + UTF-8 前缀防中文乱码）
powershell -NoProfile -Command "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; $env:PYTHONUTF8='1'; python e:\AIProject\AIMInd\scripts\aimind-sync.py export --kb D:\Doc\KB -o E:\kb-sync.bundle"

# 电脑B：导入
powershell -NoProfile -Command "[Console]::OutputEncoding=[System.Text.Encoding]::UTF8; $env:PYTHONUTF8='1'; python e:\AIProject\AIMInd\scripts\aimind-sync.py import --kb D:\Doc\KB -i E:\kb-sync.bundle"
```
