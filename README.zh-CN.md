# REALITY OS

[English](README.md) | 简体中文

**在现实世界中行得通的智能。**

面向现实问题的开源 [Agent Skills](https://agentskills.io)：诈骗、金钱、旅行、工作、研究等等。每个技能遵循同一套方法，并如实标注它真正知道什么。

> **状态：v0.1.1。** `inspect`（GitHub 链接和本地文件夹）、`export` 和 `install`（Claude Code）已可用。目前有一个试点技能，更多技能正在规划中。参见 [更新日志](CHANGELOG.md) 和 [路线图](ROADMAP.md)。
>
> **欢迎贡献者。** 请阅读 [CONTRIBUTING.md](CONTRIBUTING.md)，并关注带有 `good first issue` 标签的 issue。

## 安装技能之前，先检查它

在 GitHub 上发现了一个技能？把它交给你的 AI agent 之前，先看清它到底是什么：

```bash
python3 -m intel inspect https://github.com/anthropics/skills/tree/main/skills/pdf
```

**信任报告**会展示：

- 所有内容读取自的确切 commit，以及一个固定链接；
- 许可证；
- 每个文件及其哈希，以及任何无法扫描的文件；
- 这个技能能让 agent 做什么（脚本、加载时运行的命令、hooks、工具权限）；
- 安全发现和质量检查；
- 每个安装文件夹会被哪些 agent 读取；
- 一个结论：`NO_KNOWN_ISSUES`、`NEEDS_REVIEW` 或 `BLOCKED`。

它也可以**离线检查你电脑上的文件夹**。符号链接和特殊文件会被标记且绝不跟随，操作系统文件（`.DS_Store`、`._*`、`.git/`）会被列为排除项：

```bash
python3 -m intel inspect ~/.claude/skills/some-skill
```

加 `--json` 可获得机器可读输出。三种结论分别对应退出码 0、1、2（出错为 3），因此可以用于脚本和 CI。不会安装任何东西，也不会执行任何代码。

> **仅静态检查。这不等于安全证明。** 安装技能之前，请务必自己通读一遍。

### 导出到 Claude.ai 或 ChatGPT

```bash
python3 -m intel export https://github.com/anthropics/skills/tree/main/skills/pdf --out ~/Downloads
```

它会把经过检查的原始文件打包成 ZIP，连同信任报告一起，供你**手动上传**。被 `BLOCKED` 的技能，以及包含无法扫描文件的技能，绝不会被导出。参见 [docs/EXPORT.md](docs/EXPORT.md)。

### 安装到 Claude Code

```bash
python3 -m intel install https://github.com/anthropics/skills/tree/main/skills/pdf --scope user
```

- `--scope user` 安装到 `~/.claude/skills/<name>/`；`--scope project` 安装到 `<project>/.claude/skills/<name>/`。
- `--agent agents` 改为安装到共享的 `.agents/skills/` 文件夹（`~/.agents/skills/` 或 `<project>/.agents/skills/`），OpenAI Codex、Gemini CLI、GitHub Copilot CLI 等都会读取该文件夹。确认之前会先显示哪些 agent 会读取该文件夹。
- 写入任何内容之前，你会看到目标位置、哪些其他 agent 会读取该文件夹，以及这个技能能做什么。然后你需要**输入技能名称**来确认。
- 文件是**复制而非链接**，写入后还会校验。已存在的技能文件夹绝不会被覆盖，也不会通过符号链接文件夹安装任何东西。
- 技能申请的工具权限（`allowed-tools`）必须用 `--approve-tools` 逐条复述批准。
- 与 `export` 相同的规则：不接受 `BLOCKED` 技能，`NEEDS_REVIEW` 仅在有 `--accept-review` 时放行，不接受无法扫描的文件。

REALITY OS 不会执行任何东西。Claude Code（以及上面列出的其他 agent）可能用自己的权限运行技能里的脚本。

### 更新

```bash
python3 -m intel update pdf
```

- 从当初安装的位置（同一分支或本地文件夹）再次获取该技能，并固定在一个 commit 上。
- 写入之前先展示变化：新增、删除和修改的文件；新增或移除的脚本；加载时的 `!` 命令；hooks；工具权限；以及更新前后的结论。
- 与 `install` 相同的规则：不接受 `BLOCKED` 版本，`NEEDS_REVIEW` 仅在有 `--accept-review` 时放行，工具权限用 `--approve-tools` 批准，并且要输入技能名称确认。
- 如果你改动过已安装的文件，更新会被拒绝。当前版本会保留备份，因此 `rollback` 可以恢复。失败的更新不会破坏旧版本。
- 更新绝不会自行发生。用 `--ref BRANCH` 可以跟随其他分支，或跟随从固定 commit 安装的技能。

### 回滚或卸载

```bash
python3 -m intel rollback pdf     # 恢复上一个版本
python3 -m intel uninstall pdf    # 删除它
```

- 只针对 REALITY OS 自己安装的技能（记录在 `~/.reality-os/installs.json` 中）。其他技能文件夹绝不会被碰。
- 仅当文件夹自安装以来**未被改动**时执行。如果你编辑、添加或删除了文件，命令会列出这些变化并停止：你的修改绝不会被删除。
- `rollback` 回退一个版本。备份会按 `install` 的相同规则再次检查、暂存、校验，然后换入。
- 你需要输入技能名称确认。备份会保留，所以被移除的版本可以再次安装。
- 如果同一个名字安装在两处，用 `--path` 选择其一。

## 它有什么不同

大多数技能合集教 agent *该说什么*。REALITY OS 技能让 agent **证明自己说的话**：

| 每个技能必须…… | 由什么强制 |
|---|---|
| 遵循六个步骤：**理解 → 调查 → 推理 → 计划 → 执行 → 验证** | 必需章节（CI） |
| 把论断标注为 `VERIFIED`（含来源和日期）、`ASSUMPTION`、`ESTIMATE` 或 `UNKNOWN` | [协议](framework/reality-protocol.md)，随每个技能一起分发 |
| 绝不编造来源、价格、法律条文或已完成的操作 | 协议 + 评测用例 |
| 定义边界情况、失败处理和安全边界 | 必需章节（CI） |
| 附带测试用例，包括对抗性和安全性用例 | `evals/evals.json` 门禁（CI） |
| 不含秘密、隐藏字符、注入语句或不安全脚本 | 安全门禁（CI） |

## 技能

| 技能 | 领域 | 风险 | 状态 |
|---|---|---|---|
| [`scam-check`](skills/scam-check/SKILL.md) | 数字素养 | 高 | 试点：通过自动化门禁；行为评测尚未运行 |

14 个规划中的技能列在 [报告](docs/research/phase-1-2-report.md#5-proposed-initial-15-skills) 中。

## 立即试用（手动安装）

技能就是一个文件夹。把它复制到你的 agent 读取的文件夹即可：

```bash
cp -R skills/scam-check ~/.claude/skills/
```

下面的路径基于各厂商官方文档。Cursor、Copilot CLI 和 Gemini CLI 的条目已于 **2026-12-07** 对照官方文档核对。这只是文档核对，不是安装测试；第 7 阶段将对这些 agent 做实测。

| Agent | 项目文件夹 | 用户文件夹 | 来源 |
|---|---|---|---|
| Claude Code | `.claude/skills/` | `~/.claude/skills/` | Anthropic 文档 |
| OpenAI Codex | `.agents/skills/` | `~/.agents/skills/` | [Codex 文档](https://learn.chatgpt.com/docs/build-skills.md) |
| Cursor（Grok Build 桌面版） | `.cursor/skills/`、`.agents/skills/` | `~/.cursor/skills/`、`~/.agents/skills/` | [Grok Build 桌面版文档](https://docs.grok.com/build/agents-window/skills) |
| GitHub Copilot CLI | `.github/skills/`、`.claude/skills/`、`.agents/skills/` | `~/.copilot/skills/`、`~/.agents/skills/` | [GitHub Copilot CLI 文档](https://docs.github.com/en/copilot/how-tos/copilot-cli/customize-copilot/add-skills) |
| Gemini CLI | `.gemini/skills/`、`.agents/skills/` | `~/.gemini/skills/`、`~/.agents/skills/` | [Gemini CLI 文档](https://geminicli.com/docs/cli/skills/) |

注意：Gemini CLI 页面说明，自 2026-06-18 起，部分账号类型的 Gemini CLI 已被 Antigravity CLI 取代（核对日期 2026-12-08）。

## 技能情报网络（原型）

REALITY OS 还会发现 GitHub 上的第三方技能，**在不信任、不运行它们的前提下**进行分析，绘制它们之间的关系，并把它们组合成带版本的工作流。原始文件绝不会被复制；组合体只引用它们。参见 [架构](docs/intel/architecture.md)。

```bash
python3 -m intel run --query "topic:agent-skills" --max-repos 5
```

```bash
python3 -m intel compose "I want to start a small bakery business"
```

`run` 会写出 `index/skills.json`（元数据 + 分析）、`index/graph.json`（重复、互补、工作流、依赖和冲突边）以及 `site/directory.html`（一个可搜索的静态目录）。设置 `GITHUB_TOKEN` 可获得更高的速率限制（可选）。分类、质量评分和冲突判定都是**启发式**的，目录中也如实标注了这一点。

## 开发与校验

只需要 Python 3.10+，别无其他依赖。

```bash
python3 tools/sync_framework.py
```

```bash
python3 tools/validate.py
```

```bash
python3 -m unittest discover -s tests -v
```

校验器还会检查仓库的路由文件：`skills/` 之外的 `AGENTS.md` 和 `CONTEXT.md` 文件中，列在 `Inputs` 标题下的相对 Markdown 链接和反引号路径必须真实存在。`CLAUDE.md` 只能包含 `@AGENTS.md`，根目录的 `AGENTS.md` 限制为 60 行。发现的问题使用 `RT001`（链接失效）、`RT002`（输入缺失）、`RT003`（`CLAUDE.md` 无效）、`RT004`（`AGENTS.md` 超长）和 `RT005`（路由文件不可读）标记。

新建技能时，复制 [`templates/skill/`](templates/skill/SKILL.md) 并遵循文件顶部的注释。

## 文档

- [v0.1 设计：安装技能之前先检查它](docs/DESIGN-v0.1.md)
- [路线图](ROADMAP.md)
- [规划档案（背景资料，多为提案）](docs/architecture/README.md)
- [研究、竞品分析与架构](docs/research/phase-1-2-report.md)
- [架构决策](docs/adr/decisions.md)
- [现实验证协议](framework/reality-protocol.md)

## 参与贡献

欢迎在技能、安全规则、agent 支持、文档和 bug 修复方面提供帮助。

- 如何开始：[CONTRIBUTING.md](CONTRIBUTING.md)
- 下一步计划：[ROADMAP.md](ROADMAP.md)
- 报告漏洞：[SECURITY.md](SECURITY.md)（请勿使用公开 issue）
- 社区规则：[CODE_OF_CONDUCT.md](CODE_OF_CONDUCT.md)

## 许可证

[MIT](LICENSE)
