# Skills · 辅助开发用

存放给 **IDE 里的 AI 编程助手**（Copilot / Claude Code 等）按需加载的「开发技能」。
这些文件只在写代码时被读取，**不参与应用运行时**，也不会被 `ToolNode` 执行。

> 运行时的 function calling 技能在 `src/shopmind/skills/`。
> 判断标准：会影响线上行为吗？会 → 放进包里；只是教助手怎么做事 → 放这里。

## 约定

- 一个能力一个目录：`.github/skills/<skill-name>/`
- 每个目录必须包含 `SKILL.md`，开头用 frontmatter 声明 `name` 与 `description`：

  ```markdown
  ---
  name: my-skill
  description: 什么时候该用这个技能（写清楚触发条件，助手靠它决定是否加载）。
  ---

  # 技能标题

  具体步骤、脚本用法、检查清单……
  ```

- 脚本、模板、参考资料放在技能目录内部，用相对路径引用，保证技能可整体复制。
- `description` 决定触发准确率：写「做什么 + 什么时候用」，不要只写「一个很棒的技能」。
- 技能里不要写密钥；不要假设某个特定 IDE，除非该技能只服务那一个工具。

## 现有技能

| 目录 | 用途 |
|---|---|
| `skill-creator/` | 创建、修改、评测和优化 Skill；含 `scripts/`、`references/`、`eval-viewer/` |

## 新增技能

1. 复制 `skill-creator/` 的目录结构作为参考。
2. 先写测试提示词（什么请求应该触发它），再写 `SKILL.md`。
3. 用真实任务验证触发与执行效果，再提交。
4. 如果这个技能其实要改线上行为，请改 `src/shopmind/skills/` 并登记到 `ALL_SKILLS`，
   而不是放这里。
