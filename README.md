# agent-skills-toolkit

> 一组拿来即用的 [Agent Skills](https://agentskills.io) 工具包：让 AI Agent 会写发布日志、会做 CSV 数据画像、会从样例生成 JSON Schema。

[![CI](https://github.com/bluehy135/agent-skills-toolkit/actions/workflows/ci.yml/badge.svg)](https://github.com/bluehy135/agent-skills-toolkit/actions/workflows/ci.yml)
[![License](https://img.shields.io/badge/license-MIT-green.svg)](LICENSE)
[![Dependencies](https://img.shields.io/badge/dependencies-0-brightgreen.svg)](#)
[![Agent Skills](https://img.shields.io/badge/Agent%20Skills-compatible-blueviolet.svg)](#)

**English**: A small collection of practical Agent Skills (SKILL.md + zero-dependency Python scripts) for coding agents: git changelog generation, CSV data profiling and JSON Schema inference.

## 包含的 Skills

| Skill | 解决什么问题 | 脚本 | 依赖 |
| --- | --- | --- | --- |
| [git-changelog](skills/git-changelog/SKILL.md) | 按 Conventional Commits 从 git 历史生成分组发布日志 / Release Notes | `scripts/changelog.py` | Python 3.9+，git |
| [csv-profile](skills/csv-profile/SKILL.md) | 一行命令生成 CSV 数据质量报告：类型、空值率、唯一值、极值、均值、Top 值、重复行 | `scripts/profile_csv.py` | Python 3.9+ |
| [json-schema-gen](skills/json-schema-gen/SKILL.md) | 从样例 JSON 推断标准 JSON Schema（draft 2020-12 / draft-07） | `scripts/jsonschema_gen.py` | Python 3.9+ |

每个 Skill 都遵循 Agent Skills 规范：一个 `SKILL.md`（YAML frontmatter 包含 `name` 与 `description`，正文说明何时使用、如何调用、注意事项）+ `scripts/` 下可直接运行的脚本。

## 安装 / 使用

### 方式一：作为 Skill 安装到你的 Agent

把某个 skill 目录复制到 Agent 的 skills 目录即可（以 Qoder / Claude Code 为例）：

```bash
# Qoder
mkdir -p ~/.qoder/skills
cp -r skills/git-changelog ~/.qoder/skills/

# Claude Code（项目级）
mkdir -p .claude/skills
cp -r skills/csv-profile .claude/skills/
```

之后直接对 Agent 说：

- “根据 git 历史生成 v1.2.0 的发布日志”
- “帮我检查一下这个 CSV 的数据质量”
- “根据这个 JSON 样例生成 JSON Schema”

### 方式二：直接当命令行脚本用

无需安装任何第三方包：

```bash
# 1) 生成发布日志
python skills/git-changelog/scripts/changelog.py --repo . --version v1.2.0

# 2) CSV 数据画像
python skills/csv-profile/scripts/profile_csv.py data.csv --top 10

# 3) 从样例生成 JSON Schema
python skills/json-schema-gen/scripts/jsonschema_gen.py sample.json -o schema.json --title "User"
```

## 示例输出

### git-changelog

```markdown
## v1.2.0 (2026-12-17)

_Range: `v1.1.0..HEAD` · 4 commit(s)_

### Breaking Changes

- **api**: drop legacy endpoint (`a1b2c3d`) — Alice

### Features

- **ui**: add login button (`e4f5a6b`) — Bob
- **api**: drop legacy endpoint (`a1b2c3d`) — Alice

### Bug Fixes

- correct typo in docs (`9c8d7e6`) — Bob
```

### csv-profile

```markdown
# CSV Profile: people.csv

- Rows: 4
- Columns: 5
- Duplicate rows: 1

| # | Column | Type | Non-null | Null % | Unique | Min | Max | Mean |
|---|--------|------|----------|--------|--------|-----|-----|------|
| 1 | id | integer | 4 | 0.0% | 3 | 1 | 3 | 2.25 |
| 2 | score | number | 3 | 25.0% | 2 | 75 | 90.5 | 80.1667 |
| 3 | city | string | 4 | 0.0% | 2 |  |  |  |
| 4 | joined | date | 4 | 0.0% | 3 | 2026-01-01 00:00:00 | 2026-01-03 00:00:00 |  |
```

### json-schema-gen

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "user schema",
  "type": "object",
  "properties": {
    "id": { "type": "integer" },
    "email": { "type": "string", "format": "email" },
    "active": { "type": "boolean" },
    "created_at": { "type": "string", "format": "date-time" }
  },
  "required": ["id", "email", "active", "created_at"]
}
```

## 设计原则

- **零第三方依赖**：只用 Python 标准库，企业内网 / 离线环境也能跑
- **Agent 友好**：`SKILL.md` 写清触发场景、参数表、输出结构与工作流提示
- **只读安全**：脚本不修改输入文件，不访问网络
- **可测试**：所有脚本都有端到端单元测试

## 目录结构

```text
skills/
  git-changelog/
    SKILL.md
    scripts/changelog.py
  csv-profile/
    SKILL.md
    scripts/profile_csv.py
  json-schema-gen/
    SKILL.md
    scripts/jsonschema_gen.py
tests/
  test_skills.py
```

## 开发与测试

```bash
python -m unittest discover -s tests -v
```

## 贡献

欢迎提交新的 Skill 或改进现有脚本：保持零依赖、补充 `SKILL.md`、为脚本添加测试即可。

## License

[MIT](LICENSE)
