<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/zh-CN/demo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/zh-CN/demo-light.svg">
  <img alt="Loop Sentry 概览" src="docs/zh-CN/demo-light.svg">
</picture>

# Loop Sentry

写入请求超时后，服务端可能已经完成操作。Loop Sentry 是一个便携的 Agent Skill，可离线审查你提供的脱敏记录。即使写入只发生了一次，它也会标出需要核实的行，并检查后续只读轮询是否超限。它不会执行记录中的操作。

## 何时使用 Loop Sentry

[Microsoft Agent Framework 问题 9204](https://github.com/microsoft/agent-framework/issues/9204) 描述了响应丢失后重试非幂等 MCP 工具可能造成的重复操作。在决定是否重试之前，可以用 Loop Sentry 找出需要核实的写入，查看每个只读调用是否已超过轮询上限。只需提供稳定的代号，默认报告和 JSON 报告都不会显示这些代号。

[loopstop](https://github.com/Ayubjon/loopstop) 支持离线分析调用轨迹和运行时循环检测。[agentloop](https://github.com/thisbejim/agentloop) 在 CI 中离线检查已记录的轨迹，也提到了合理的轮询和重试。[agent-crash-test](https://github.com/pavloparaschakis/agent-crash-test) 通过故障注入和契约测试检测重复副作用。Loop Sentry 侧重于审查一次具体事件，帮助操作员在再次写入前核实结果，并判断何时停止等待。以上比较仅依据公开简介和 README，功能可能有重叠。

[agent-failure-loop-breaker](https://github.com/g-shevchenko/agent-failure-loop-breaker) 侧重于反复失败的代码修复和先复现再验证；Loop Sentry 审查脱敏工具调用记录，在再次写入前标记结果不确定的事件。此比较根据公开简介，不代表功能完全独有。

## 安装与调用

Skill 位于 `skills/loop-sentry`，元数据和工作流程在 `skills/loop-sentry/SKILL.md`。CLI 接受 UTF-8 JSONL 记录，并且不会自行发现日志、运行记录的命令，也不会索取原始参数、凭据或输出。

在仓库根目录查看已提供的示例：

```sh
python3 skills/loop-sentry/scripts/sentry.py --trace skills/loop-sentry/examples/review.jsonl
```

也可以进入 Skill 目录，从标准输入传入调用方明确选择的记录：

```sh
cd skills/loop-sentry
python3 scripts/sentry.py --json - < examples/review.jsonl
```

选择 `--trace` 时默认输出紧凑表格，并始终输出发现的行范围和建议。`--json` 输出机器可读报告且不包含事件标签。退出状态 `0` 表示没有发现，`1` 表示发现了问题，`2` 表示输入无法读取或未通过校验。

每行 JSONL 都需要 `call`、`kind`、`status` 和 `result`。`call` 与 `result` 是稳定且不透明的标签。`kind` 为 `read` 或 `write`。读取的状态只能是 `ok` 或 `error`，写入在结果不确定时还可以使用 `unknown`。只有在确实取得进展时才添加 `progress: true`。读取可以带有 1 到 1000 之间的 `poll_limit`，同一调用的每次出现都必须使用相同上限。即使多个调用交错出现，轮询也按调用分别计数。

## 定位停滞的调用

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/zh-CN/features/patterns/demo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/zh-CN/features/patterns/demo-light.svg">
  <img alt="定位停滞的调用" src="docs/zh-CN/features/patterns/demo-light.svg">
</picture>

连续三次完全相同的错误会产生 `identical-failure`。连续三次完全相同且成功的读取会产生 `unchanged-read`。由不同调用组成的重复 A/B 序列会产生 `alternating`。报告使用从 1 开始的输入行号范围，并在模式持续时合并范围。进度标记或结果变化会分隔模式运行。

运行完整的模式示例：

```sh
cd skills/loop-sentry
python3 scripts/sentry.py --trace examples/patterns.jsonl
```

## 判断何时停止

<picture>
  <source media="(prefers-color-scheme: dark)" srcset="docs/zh-CN/features/retry/demo-dark.svg">
  <source media="(prefers-color-scheme: light)" srcset="docs/zh-CN/features/retry/demo-light.svg">
  <img alt="判断何时停止" src="docs/zh-CN/features/retry/demo-light.svg">
</picture>

优先处理每一条 `verify-write`。状态为 `error` 或 `unknown` 的写入都会触发提示。在 `write.jsonl` 中，第 1 行保存草稿超时，第 2 行查询草稿失败。查询失败无法证明草稿未保存。先暂停写入，通过获准的只读查询核实权威记录。

- 已生效时，记录结果，跳过重试。
- 仍无法确定时，保持暂停并交由操作员处理。
- 确认未生效后，先排除故障原因并确认已获授权，再考虑重试。

轮询按每个 `call` 在整个任务中的出现次数计数。其他调用穿插其中、结果变化或标记了进展，都不会重置计数。上限为 3 时，`wait.jsonl` 中的三次查询均在预算内，`over.jsonl` 中的第 4 行首次触发 `poll-limit`。用完预算就应停止等待并报告最后一次观察结果。工具只能指出记录中已经发生的超限，无法阻止下一次调用。

已提供的示例覆盖达到上限的轮询、超过上限的轮询和结果不确定的写入：

```sh
cd skills/loop-sentry
python3 scripts/sentry.py --json examples/wait.jsonl
python3 scripts/sentry.py --json examples/over.jsonl
python3 scripts/sentry.py --json examples/write.jsonl
```

## 输入安全与限制

记录应在审查前完成清理。标签被限制为短的 ASCII 标记。解析器会拒绝重复字段或未知字段、无效状态、不一致的轮询上限、空输入、超过 4096 字节的行，以及超过 10000 个事件的记录。`--trace` 会显示调用方提供的标签，因此只有在标签适合展示时才使用它。

Loop Sentry 是有边界的启发式工具。它只匹配精确的标签和顺序，无法理解意图、推断缺失的前提、测量实际时间期限，或判断写入是否真正生效。它不会访问服务、网络、文件系统日志、凭据，也不会读取所提供记录以外的工具输出。发现结果是操作员下一步判断的证据，绝不是重试许可。

## 背景与参考

重复调用却没有进展的例子见 [OpenCode 问题 56825](https://github.com/anomalyco/opencode/issues/56825)。另见 [IronClaw 问题 2240](https://github.com/nearai/ironclaw/issues/2240)。包布局和元数据遵循 [Agent Skills 规范](https://agentskills.io/specification)。

## 开发

运行测试：

```sh
python3 -B -m unittest discover -s tests -v
```

仓库中的测试使用合成记录，不会连接外部服务。
