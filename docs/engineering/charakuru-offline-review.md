# Charakuru 与离线角色制作评估

2027-01-02，OpenFigura。目标是禁用付费服务、云端额度和外部上传。研究结论不代表美术通过，也不授权发布任何角色或权重。

## 接入决定

[Charakuru 中文说明](https://github.com/nanocle/Charakuru/blob/main/README.zh-CN.md)描述了分开准备头、身各四个方向的参考、分开验收网格、再做装配的流程。单图推断的背面仍是推断。其[表情说明](https://github.com/nanocle/Charakuru/blob/main/docs/expression-authoring.ja.md)分别处理皮肤、睫毛、眉和口缘。可采用分阶段验收的通用做法，独立制定我们的数据结构和测试。仅阅读了公开文档。

- [许可 2.0，§§2–7](https://github.com/nanocle/Charakuru/blob/main/LICENSE)允许符合条件的内部使用。营收或累计融资任一达到一亿日元，业务使用前须另签书面协议。无论规模，禁止集成或再分发套件及其部分，包括修改版代码、Skills 和随附资产。不要把其蒙皮供体、表情遮罩或姿态数据移入 OpenFigura。输出权利与套件权利独立，外部服务和输入另核。第三方依赖应从[各自上游](https://github.com/nanocle/Charakuru/blob/main/THIRD_PARTY_NOTICES.md)获取。
- [官方配置说明](https://github.com/nanocle/Charakuru/blob/main/docs/setup-codex.md)要求 Tripo Studio MCP，涉及建模、分件、贴图和绑定，独立于 OpenAPI 密钥。[Studio 定价与权利](https://www.tripo3d.ai/product-doc/studio/getting-started/pricing-credits)在本次查看时列免费档每月 200 积分，公开且非商用，Pro 每月 3000 积分。未核实固定每角色成本。不接入该服务。

## 已查源码与边界

源码在 Desktop/Local/Opensource 下独立稀疏签出，仅供评估。以下三个仓库根许可证为 MIT。如后续复制代码，保留完整版权与许可，执行 upstream-reuse.md 的清单流程。外部素材、样例、商标及模型权重分别审查。未下载完整资源库，未安装第三方插件或执行上游安装脚本。

| 候选与固定版本 | 可验证用途 | 限制 |
| --- | --- | --- |
| [Mazat](https://github.com/maravillalabs/mazat/tree/9b1d42a93d1ac96f98878bb40704cdbf3b2e0862) | src/integration/vrm/expressions.mjs 可以在本地控制形变权重与覆盖关系。src/detailed/face/index.js 分开管理虹膜、高光、眼白、眼线、眉等。src/chibi.js 同时变换表情终点。 | 精细脸需要专有布局和共享顶点流，lashes.js 还假定固定 UV。不能靠改名适配合并的 Pixal 网格。项目允许创建的角色用于商业游戏，导入资产另核。 |
| [Mazat 裙装检查](https://github.com/maravillalabs/mazat/blob/9b1d42a93d1ac96f98878bb40704cdbf3b2e0862/docs/skirt-qa.md) | 检查裙片翻面、压缩及与身体相交，适合独立裙装的回归测试。 | 需要衣片与身体可分辨，不能自动拆解已有连体裙，也不提供布料动力学。保留 OpenFigura 深蹲测试与现有阈值。 |
| [lochara](https://github.com/ANonABento/lochara/tree/80d4d218cf6b03b61d47243dd0170c755b422f16) | src/lochara/glb.py 可以离线检查模型结构。Blender 脚本包含绑定底模、材质和刚性部件处理。 | 依赖既有绑定模型，图生部件工具、权重和底模另核。名称匹配无法证明眨眼质量。 |
| [AniForge](https://github.com/beijixingdeyan/AniForge/tree/54b9567ebd703dd4061919ca09693d08a383abd5) | gen/toon.py 和 head.py 可做风格化眼睛和头发着色对照。 | 外部底模的 basemesh.py 用局部区域位移做眨眼，和已失败的路线相近，不优先移植。 |

可选独立工具包括 [MPFB2](https://github.com/makehumancommunity/mpfb2/blob/master/LICENSE.md) 的随附 CC0 人体资产，插件代码另为 GPLv3+，适合人体绑定对照。现有 VRM 文件可用 [VRM Add-on for Blender](https://github.com/saturday06/VRM-Addon-for-Blender) 做导入导出试验。这两项未实测。

## 最小验证

证据在 .local/runs/charakuru-review-01。对 rest-blink-01 四个原始 GLB 只读。lochara 模块读取模型结构。Mazat 模块用实际 GLB 的形变索引和模拟运行时节点、手工定义的测试映射检查开合、覆盖和复位。四例均为一个网格、一个材质、19 根关节和一个 Blink，未带 VRM 扩展。只验证了参数响应，未生成或渲染新角色。

先做独立眼部件资产和单独衣片的离线对照。已有模型缺少独立控制时，报告缺失，不把修改现有 Blink 的权重当作重建。静态先按正面、斜面、灰模和基础色对原图验收。使用自有造型，避免从底模推定角色身份。等待用户认可再推广。

## Mazat 1.4.1 原生角色实测

本地批次 `.local/runs/mazat-local-01`，复现与证据见 PROGRESS。使用仓库固定版本 9b1d42a93d1ac96f98878bb40704cdbf3b2e0862。没有使用 Charakuru、Tripo、远程推理或手改网格。保留了上游 MIT 许可。原生 Momo 是测试模板，另外三份自定义参数只用于对照。四份输出使用相同底模，不算四种独立人物的泛化验证。

| 资产 | 内容 | 复核入口 |
| --- | --- | --- |
| momo | 原生粉发连衣裙 | momo.vrm、momo.avatar.json、momo-qa.json |
| brown | 去面部星星，棕发棕眼，保留裙子 | brown.vrm、brown.mp4、review/chestnut.blend |
| bob | 分缝短发、衬衣、长裤 | bob.vrm、bob/front.png |
| wave | 卷短发、浅色开衫、长裤 | wave.vrm、wave.avatar.json、cardigan/wave.blend |

**迁移判断**

1. 适合优先复用表情绑定与部位检查。Momo 一个 Face 网格包含七个材质分区。检查真实 Blink 的稀疏 POSITION 数据，眼线最大位移 45.292 毫米，虹膜 0.143 毫米，眉 0.468 毫米，口部为零。数值来自模型空间，仅用于理解相对运动。不能把该角色的固定顶点编号和 UV 直接用于 Pixal。后续检查应报告虹膜形状、眉部串动、眼线遮挡与中间强度视图，不能只看形变键名称。
2. 适合复用独立衣片的应力检查。Mazat 的裙面检测需要其材质元数据、蒙皮与可见性条件。以小满原有动作重定向后，裙装深蹲 38 帧中 19 帧报警，受测区域最大翻面面积占比 20.5%。其接触统计仍为零，画面可见裙摆上翻。需要同时验证朝向、压缩、相交和实际渲染。长裤未做裙面检测。
3. 暂不采用整套模板替换原画建模。与原始小满同身高对照，换发型、调色和换装后仍然存在头身比、眼形、脸型、材质和饰品差异。模板需要人选参数，未做从图像自动拟合。动画使用同一段动作时序，按腿长调整根位移，补偿上臂初始角度，保留不同角色自身的绑定。浏览器使用 Mazat 的着色器，Blender 使用通用 glTF 无光照材质和单面可见性处理。未验证游戏引擎或跨平台交付。
