# 图片编辑的替代调用入口核查

日期：2026-11-30。本次只读取公开页面、官方 SDK 和当前账号模型目录，并提交空请求校验路由；未提交新图片生成任务。

## 结论

当前 `/images/edits` 的失败不能推出平台没有任何图片编辑能力。发现了另一条需要实测的 `/responses` 路由，但尚未确认它能执行 `image_generation` 工具。

| 入口或资料 | 观察 | 能说明什么 |
|---|---|---|
| 当前平台 POST `/inference/v1/images/edits` | 旧编辑请求 HTTP 404 | 原编辑调用路径未成功 |
| 当前平台 POST `/inference/v1/responses`，JSON 空对象 | HTTP 400，`model must be a nonempty string` | 该路由有参数校验处理；不能据此确认图片编辑功能 |
| 当前平台 GET `/inference/v1/models` | HTTP 200；名称含 image 的条目为 `agy-cli/gemini-3.1-flash-image` | 模型目录存在图像相关条目；目录列出不等于可用、不等于支持输入图编辑 |
| 平台公开入口、脚本及常见文档路径 | 未找到公开图片编辑调用说明；`/models/` 网页需要登录 | 不能用未验证的兼容接口假设代替平台文档 |
| OpenAI 官方 Python SDK，`resources/images.py` | `images.edit` 使用 `/images/edits` | 官方图片编辑接口路径 |
| OpenAI 官方 Python SDK，`resources/responses/responses.py` 和 `types/responses/tool_param.py` | `/responses`；`image_generation` 工具含 `action` 的 `generate/edit/auto` 选项及图像模型选择字段 | 官方还支持 Responses 工具调用形式；中转平台需另外实现兼容 |

## 官方来源

- https://raw.githubusercontent.com/openai/openai-python/main/src/openai/resources/images.py
- https://raw.githubusercontent.com/openai/openai-python/main/src/openai/resources/responses/responses.py
- https://raw.githubusercontent.com/openai/openai-python/main/src/openai/types/responses/tool_param.py

网页检索未提供可用结果，OpenAI 文档页面直读返回403，因此本次用成功获取的官方 SDK 源码核对调用方式；没有把打不开的文档当作已验证内容。

## 职责分工

本地服务器上的脚本读取原图及数据，通过 API 把原图和修改要求发送给中转服务；中转服务负责鉴权及路由，远端图像模型负责编辑并返回图像。本地 Linux 用户权限、平台 API 权限及远端模型能力是不同层面的条件。

B 组要求远端图像模型根据原图直接编辑；C 组使用本地代码做分割、比例调整与合成。若 B 改由远端代码工具画图，就改变了原来的对照定义。

## 后续验证的边界

优先验证原定图像模型能否通过 Responses 的图片工具编辑同一原图。仅返回文字、仅接受图片理解、工具字段被忽略，均不算成功。若只能改用 Gemini，应独立记录模型变更，不能悄悄替换原先冻结的 B 组模型。

原始路由检查：`interface-investigation-20261130.json`。B 组继续保持未完成状态，不能因发现候选入口而记作已恢复。
