# Context Handoff

一个用于长对话和长时间任务的 Codex skill。它把当前工作整理成一个短小、可验证、可继续使用的交接文件，让新的 agent 可以快速恢复任务状态。

A Codex skill for long conversations and long-running tasks. It turns the current work into a compact, validated handoff file so a new agent can resume with minimal context rereading.

## 项目介绍 | Overview

当编码、调研或多步骤任务持续进行时，原始对话会越来越长，重复读取历史上下文也会增加 token 消耗。Context Handoff 维护一个当前状态快照，记录目标、约束、决策、文件、测试结果和下一步行动。

During coding, research, or other multi-step work, the transcript can grow quickly and repeated context rereading increases token usage. Context Handoff maintains a current snapshot containing the goal, constraints, decisions, files, test results, and next action.

## 功能列表 | Features

- **上下文交接 | Context checkpointing** 生成 `.codex/context-handoff.md`，保存可继续工作的最小信息集。
- **增长趋势判断 | Growth detection** 根据 token 样本判断是否达到 checkpoint 条件。
- **状态记录 | Pressure tracking** 将最近的 token 样本保存到 `.codex/context-pressure.json`。
- **原子写入 | Atomic writes** 通过临时文件和替换操作更新交接文件，降低写入中断造成损坏的风险。
- **完整性检查 | Validation** 检查必要标题、下一步行动和文件长度。
- **隐式调用 | Implicit invocation** 安装后可由 Codex 根据任务上下文自动选择，也可以显式调用 `$context-handoff`。
- **无平台侵入 | Host-safe behavior** 不修改聊天记录，也不假设宿主提供不存在的压缩或新建会话接口。

## 项目结构 | Project structure

```text
context-handoff/
├── SKILL.md
├── README.md
├── agents/
│   └── openai.yaml
└── scripts/
    └── context_handoff.py
```

## 安装步骤 | Installation

### 方式一：从 GitHub 克隆 | Clone from GitHub

```bash
git clone https://github.com/<your-account>/context-handoff.git
```

将 skill 文件夹复制到 Codex skills 目录。默认目录是 `~/.codex/skills`，也可以使用 `CODEX_HOME` 指定根目录。

Copy the skill folder into the Codex skills directory. The default is `~/.codex/skills`. Set `CODEX_HOME` to use a custom root.

#### macOS / Linux

```bash
mkdir -p "${CODEX_HOME:-$HOME/.codex}/skills"
cp -R context-handoff "${CODEX_HOME:-$HOME/.codex}/skills/context-handoff"
```

#### Windows PowerShell

```powershell
$skillsRoot = if ($env:CODEX_HOME) { Join-Path $env:CODEX_HOME 'skills' } else { Join-Path $HOME '.codex\skills' }
New-Item -ItemType Directory -Force $skillsRoot | Out-Null
Copy-Item -Recurse -Force .\context-handoff (Join-Path $skillsRoot 'context-handoff')
```

安装后重新打开 Codex 会话，让 skill 被重新发现。

Restart or reopen the Codex session after installation so the skill can be discovered again.

### 方式二：直接复制到 skills 目录 | Copy directly

如果已经在本地拥有这个目录，可以直接复制到以下位置。

If the folder is already available locally, copy it directly to:

```text
<CODEX_HOME>/skills/context-handoff
```

当 `CODEX_HOME` 未设置时，使用：

When `CODEX_HOME` is not set, use:

```text
~/.codex/skills/context-handoff
```

## 使用说明 | Usage

### 在 Codex 中调用 | Invoke in Codex

可以显式调用：

Explicit invocation:

```text
Use $context-handoff to checkpoint this growing conversation.
```

也可以让 Codex 根据长任务和上下文压力自动选择。技能会优先读取已有的 `.codex/context-handoff.md`，然后再检查工作区状态。

The skill can also be selected implicitly for long-running tasks. It reads `.codex/context-handoff.md` first, then verifies the workspace state.

### 创建交接文件 | Write a handoff

```bash
python scripts/context_handoff.py write \
  --output .codex/context-handoff.md \
  --goal "Finish the authentication refactor" \
  --state "Core changes are implemented and unit tests pass" \
  --next-action "Run the integration test suite" \
  --acceptance "Existing login behavior remains compatible" \
  --decision "Keep the current session format" \
  --file-item "src/auth.py: updated token validation" \
  --open-item "Confirm the production configuration"
```

每个可重复参数都会追加一条列表项，例如 `--acceptance`、`--decision`、`--file-item` 和 `--open-item`。

Repeatable fields such as `--acceptance`, `--decision`, `--file-item`, and `--open-item` add list items to the handoff.

### 检查交接文件 | Validate a handoff

```bash
python scripts/context_handoff.py check .codex/context-handoff.md
```

### 判断 token 增长趋势 | Evaluate token growth

```bash
python scripts/context_handoff.py trend \
  --samples 1000,1700,3000 \
  --max-tokens 10000
```

默认情况下，最近两次增长都达到 `1.5x`，或者当前使用量达到上下文上限的 `75%` 时，结果中的 `checkpoint` 会为 `true`。

By default, `checkpoint` becomes `true` when the last two growth ratios reach `1.5x`, or when current usage reaches `75%` of the supplied context limit.

可以调整判断参数：

The thresholds can be adjusted:

```bash
python scripts/context_handoff.py trend \
  --samples 1000,1400,2200 \
  --growth-ratio 1.4 \
  --usage-threshold 0.8 \
  --max-tokens 10000
```

### 保存 token 样本 | Record token samples

```bash
python scripts/context_handoff.py record \
  --state .codex/context-pressure.json \
  --tokens 3000 \
  --max-tokens 10000
```

该命令会保留最近 12 个样本，并输出 checkpoint 判断结果。它需要外部系统提供 token 样本。

The command keeps the latest 12 samples and prints the checkpoint decision. It requires an external system to provide token samples.

## 交接文件格式 | Handoff format

交接文件使用固定结构，便于新的 agent 快速读取：

The handoff uses a stable structure for quick recovery:

```markdown
# Context Handoff

Updated: 2026-11-27T00:00:00+08:00

## Goal
...

## Acceptance criteria
- ...

## Current state
...

## Decisions and constraints
- ...

## Files and commands
- `path`: what changed or why it matters

## Open items
- ...

## Next action
...
```

内容应当记录事实、精确路径、错误信息和明确的下一步，避免复制完整聊天记录。

Record facts, exact paths, error messages, and a concrete next action. Avoid copying the full conversation transcript.

## 限制 | Limitations

- 当前 skill 接口无法读取宿主的精确 token 计数。The skill interface cannot read the host's exact live token count.
- 当前 skill 接口无法删除聊天历史。The skill interface cannot delete chat history.
- 趋势判断是辅助信号，不是平台级 token 计量。Trend detection is advisory rather than platform-level token accounting.
- 要真正减少历史上下文，需要使用宿主提供的新会话或上下文压缩功能。Actual history reduction requires a host-provided new-chat or compaction action.

## 安全建议 | Security

不要把 access token、密码、私钥或其他凭据写入交接文件。交接文件会被设计为可提交到版本库的工作快照。

Do not place access tokens, passwords, private keys, or other credentials in a handoff. Treat it as a work snapshot that may be committed to a repository.

## 开发与验证 | Development and validation

运行技能校验器：

Run the skill validator:

```bash
python <CODEX_HOME>/skills/.system/skill-creator/scripts/quick_validate.py <path-to-context-handoff>
```

验证脚本语法：

Check the helper script syntax:

```bash
python -m py_compile scripts/context_handoff.py
```

