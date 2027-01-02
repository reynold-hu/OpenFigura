# OpenFigura · 给现有 Agent 使用的本地 3D 工具

[English](../README.md) · [接入示例](agent-integration.md) · [Skill](../skills/openfigura/SKILL.md) · [操作手册](usage.md)

你在自己的 Agent 里说清需求，OpenFigura 在本机调用生成后端和 Blender，返回模型、渲染图、检查结果和任务记录。项目提供 46 个 MCP 工具和对应的 CLI 命令。无需安装独立 IDE，也无需绑定特定大模型。

## 先看一次真实的修复

![左侧原始绑定，右侧按网格连通性分离并调整动作](../assets/motion/armor.gif)

左边抬手时，手指把裙甲一起拉走。右边的工具沿网格从肘部追踪手掌，再根据裙甲宽度给摆臂留出空间。[第 102 帧](../assets/motion/hand-clearance.png)里，两边都没有检测到相交，但左边有 21,802 条边被拉长到两倍以上。修复后这一帧降为零。整段动作仍因深蹲时裙甲变形被拒收。

## 不用显卡，先试一次

```sh
git clone https://github.com/reynold-hu/OpenFigura.git
cd OpenFigura
python3 -m venv .venv
source .venv/bin/activate
python -m pip install -e ".[mcp,fullbody]"
python examples/agent_preview.py golden/cases/xiaoman-front/input.png
```

Windows PowerShell 下，创建和激活环境分别用 `py -3.12 -m venv .venv` 和 `.\.venv\Scripts\Activate.ps1`。

示例会通过 MCP 预检小满原图、创建独立任务、复制原图并预演生成。看到 `executed: false` 表示尚未推理。若没有安装生成器，查看 `blockers` 和[后端配置](usage.md#2-register-backends-environment-not-code)。实际生成要另外安装运行时和权重，动作检查需要 Blender 在 PATH 中。

## 接入自己的 Agent

- Codex、Claude Code、OpenCode 和其他 MCP 客户端都可以按[配置示例](agent-integration.md#client-examples)启动本地 `openfigura-mcp`。
- 只支持命令行的 Agent 可以直接调用 `openfigura` 并读取 JSON。
- 将 [OpenFigura Skill](../skills/openfigura/SKILL.md) 交给宿主，告诉它如何规划工作、检查失败和交接任务。宿主决定哪些工具结果会发给模型服务商。
- 旧工作台已下线。已有任务直接用 `openfigura inspect 任务目录` 打开，不用重新生成。

可以把下面这句话发给 Agent。

> 用 OpenFigura 检查这张角色图和本地后端。新建任务，用种子 42 预演 Pixal3D，告诉我任务路径和阻塞原因。先不启动推理，不要替我做美术验收。

## 从设计图到动画

![轻型和重型机甲从原图到走路、深蹲、抬手](../assets/motion/armor.png)

两张原创设计图用 ImageGen 生成，实际高模由本地 Pixal3D 生成。两例都使用 1024 分辨率、2048 贴图和种子 42。面罩发光与金属磨损细节仍有损失。

![小满和银围巾的原始高模、绑定与动作](../assets/motion/characters.png)

| 案例 | 120 帧中检测到相交的帧数 | 单帧边长超过原长两倍的数量峰值 | 结论 |
|---|---:|---:|---|
| 小满 | 0 | 3,441 | 拒收，袖口拉伸、脚底相连 |
| 银围巾 | 15 | 3,664 | 拒收，大衣补面仍相交 |
| 轻型机甲 | 0 | 0 | 待人工复核 |
| 重型机甲 | 0 | 3,469 | 拒收，深蹲时护甲变形 |

四个模型均通过 Godot 复导入，19 根骨骼、5 秒动画。检测仅覆盖 11 组区域，无法证明所有部位或帧间都安全。更多见[测试范围](fullbody-preview.md)和[验证记录](PROGRESS.md)。

核心代码采用 [AGPL-3.0-only](../LICENSE)。外部算法、权重与资产另有[许可条件](../LICENSES.md)。

[角色检查](avatar-audit.md) 可按材质测量闭眼位移，检查 Mazat 裙装翻面与穿插，并单独导出实验性动作修正副本。

[材质检查](material-probe.md) 可以读取 GLB 材质参数，选装 DMS46 后能比较正侧视图的材质预测。工具不会依据像素分类自动修改蒙皮或物理属性。
