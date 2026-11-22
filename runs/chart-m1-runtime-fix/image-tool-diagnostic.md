# VS Code 内置生图入口诊断

日期：2026-11-19（Asia/Shanghai）。用户确认此前在同一个 VS Code Codex 窗口成功使用过生图。

## 已核实

- 当前助手会话的实际工具定义没有 `image_gen` 或其他图像生成工具；`view_image` 只能查看图像。
- 本机扩展为 `openai.chatgpt`，版本 `26.1111.21308`；随扩展安装的 CLI 为 `0.169.0-alpha.11.1`。
- `codex features list` 显示 `image_generation stable true`。因此不能把问题简单解释为本机客户端没有生图功能或开关未开启。
- 本地默认配置选择自定义提供方 `lab`，`wire_api=responses`，`requires_openai_auth=false`；默认模型名称为 `agy-cli/gemini-4-hydrogen`。默认配置不是当前 VS Code 对话实际模型/提供方的直接证明。
- 本地模型目录含 `codex/gpt-6.1-sol` 等模型；目录中 `experimental_supported_tools` 为空。这个字段本身不足以证明是它禁用了生图。
- `codex doctor --summary --no-color --ascii` 检查安装、配置和服务 HTTP 可达均正常。该命令检查的是 CLI 默认配置，不是当前 VS Code 对话的完整运行时。
- `imagegen/SKILL.md` 文件存在，但说明文件存在不代表实际图像工具已经被下发。

## 尚未确定

- 历史成功调用生图时的实际提供方、模型和工具清单。
- 当前 VS Code 对话是否覆盖了本地默认配置。
- 工具缺失由提供方能力声明、客户端/服务端路由、会话初始化还是其他运行时配置引起。
- 官方说明检索未能确定这个具体会话的故障原因。

## 建议的区分检查

在同一扩展中新建对话，先检查实际工具清单，不先改模型或提供方。如果新对话有 `image_gen`，可将本目录作为接续入口，继续 `image-jobs/*.json` 中12个任务；如果新对话也没有，则继续检查客户端实际选中的提供方与工具能力。重新载入 VS Code 窗口可用于排查工具初始化状态，但没有证据保证它一定修复。

本轮没有修改账号、登录状态、提供方配置、工具开关或实验结果；也没有生成真实图像。诊断不证明用户账号失去生图能力，不要求先改用 API。
