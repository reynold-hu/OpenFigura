# OpenFigura 3D 完整验收状态

design-lock-01 为当前原画路线。未使用模板或手工补件，外观可复核，动作拒绝。
查看 .local/runs/design-lock-01/verdict.json 和 comparison.mp4。保留原资产。

最新手动实验 character-rebuild-01 见 docs/character-production-reset.md 和
PROGRESS。两条路线均未验收。旧肩部试验已撤回，新模板试验仅限本地对照。

2026-12-14 手动复测：自动闭环候选未替换旧资产。见 PROGRESS topology trial。
优先检查补面内部连线、UV 和关节变形，不能只用开放边计数做判断。

2026-12-13 手动验证：skin-repair 小满大动作候选 rejected，见 PROGRESS 与
.local/runs/2026-12-13-stress/stress-final.mp4。袖底补面和碰撞仍未通过。

日期：2026-10-09（Asia/Shanghai）。**进行中，未达最终验收**。
用户已关闭`openfigura-loop`自动化，工具确认PAUSED；不再因旧heartbeat自动
继续开发。本聊天按用户手动指令推进，关闭自动化不代表最终模型验收完成。
接手 main `f354678`；开发 checkout
`/Users/reynoldhu/.codex/worktrees/openfigura-3d-loop`，分支 `codex/3d-loop`。

## 用户目标

精细图生3D → 部件拆解 → 自动骨架/蒙皮 → 不碰撞动作 → Blender 真实播放，
以及固定版本 3DGenStudio 全功能独立复现。人审美术必须另行认可。

## 本轮事实

- 接手228 tests；首次新增全量270 passed，最新总数以 PROGRESS 为准。
- 修复NC字符串接受、annotation未声明/缓存无hash、外部预处理写原输入、
  后续gate失败残留交付物、transfer未赋权、OBJ/USD丢sidecars。
  增加组合缓存身份（生成器+gate，export+格式转换器），独立复审已进行。
- 新增CPU normal/AO/可选albedo高低模烘焙，CLI/MCP/execute镜像，真实
  球体与MCP/executor/OBJ/USD依赖证明在本地批次目录。scifi三贴图字节产出但仅
  首轮0.2867% AO/albedo alpha有效，实看黑底散点；UV岛39,501个，面积仅
  0.00574% atlas。已修auto保留有效继承UV；真实1024重烘焙alpha含margin
  约92.44%，前后真实帧恢复护甲/金线/肤色，美术接受仍pending。
- **纠正“本机没有Pixal运行时”**：已有Metal binary/GGUF，新增profile
  已发现并实跑新半写实小满生成。四视角、MIA CPU52关节结构/fit通过。
  旧版chibi未解决；新模型白眼／口袋几何和纹理不达精细目标。
- 新生成模型31帧重定向worker在600秒超时，未产出通过动画。
- scifi肩链替代搜索也未过闸，局部蒙皮权重和区域混入装甲/发/披风有问题；
  UniMate未保证能修正，CUDA路径仍待实际验证。已修preprocess失败继续运行、
  shell切换错误Python；真实smoke缺loguru/torch/defaultenv，未跑推理。
- 所有visual_approval pending。此前bunny真实播放证据保留，不冒充本轮新模型。
- Studio95工具矩阵仍有大量absent，烘焙/transfer/格式只是部分能力补齐。

完整审查、命令和验收入口：`docs/2026-10-09-handoff-review.md`。
产物根：`/Users/reynoldhu/Desktop/OpenFigura/.local/runs/openfigura-review-2026-10-09/`。
用户10月9日要求统一治理：桌面10个旧批次已迁入主仓库`.local/runs/`，
`.local/catalog.json`及manifests有旧→新映射/逐文件hash。历史证据不改写。
以后全部产物留主仓库`.local`（gitignore），worktree也复用此固定根。

## 夜间接续

已建立本线程30分钟heartbeat `openfigura-loop`，用户已授权持续开发。
先读STATE/TASKS/CONTRACT和Git状态；检查已有job JSON/进程，禁止重复重任务。
job入口：generation-job.json、generated-followup.json、generated-motion.json、scifi-bake-job.json。
生成pass／rigpass／motionfail；scifi第一轮烘焙是技术pass但视觉不可用。
scifi-uv-trial/bake-1024为有效继承UV的后续候选；旧first job勿误用。
`generated-low-motion.json`的唯一低模试验已结束：947,962→75,835面，1024三图
烘焙和MIA52关节通过，retarget被第4帧2mm间隙闸拒绝；原图/高模未改。
新增真实static render显示全身黑裂纹/斑点，root已看图确认劣化。分贴图消融已做，
新批次`.local/runs/2026-10-09-xiaoman-map-ablation/`：原高模H平滑，优化后A
未烘焙已裂，完全无贴图clay I仍裂。因此先审计optimize几何/custom normals/
shading，不把烘焙或UV当已证明根因。C/E等图证明Cycles原occlusion组不连Surface。
消融summary及geometry统计已完成：1e-6世界位置聚类后，边界边high0→optimized
84,873，baked相同；优化后重复面0，OPAQUE alpha1。明确几何缝/孔在optimize
出现，法线可能加重。连通性恢复/降面已用独立副本验证；原模型不焊接、不改写。
本轮已做exact weld诊断：裂纹明显消失，边界84,873→422；但Decimate引入
58重复面，仍2,502非流形边。安全optimize已接入默认精确合并、前后计数/存活面
UV签名核验、导入前有限数值检查和共享实例隔离。正式源小满被duplicate回归闸
拒绝，没有生产GLB；球体/开放平面等真实正例通过。见docs/mesh-optimization.md。
产物批次：2026-10-09-weld-optimize、optimize-tool-verify、optimize-review-verify。
不要重跑相同MIA或同动作参数，先查看failed contact诊断与region/skin定义。

本轮repair试验已结束，见docs/2026-10-09-repair-trials.md：Blender保守清理仍有
2493非流形边；MeshLab删面使边归0，却增加边界/碎片和UV冲突面删除。
内部索引编辑器已验证原属性字节保留，候选仅diagnostic；其后降面仍因22个
新重复面拒绝。不要重复这三条同族repair/Decimate试错。PyMeshLab独立ARM64
runtime可用，不代表正式人物repair后端可用。

属性约束gltfpack原配置与-sv各一次已验证，均增加非流形/重复面，未注册为
生产backend。不要重复这两配置或ratio网格搜索；详见docs/2026-10-09-gltfpack-plan.md。
独立Studio原点功能已完成：pivot CLI/MCP/execute统一，静态ground/center平移，
identity资产根+offset child保留原BIN/UV/法线/材质；真实三接口与Blender帧通过。
发布身份/hash与竞争失败隔离经复审，具体限制见docs/pivot.md。

接续可推进：原始高模的受控动作/分层动画能力（不用未通过低模；不改碰撞区域/
2mm阈值；任何受限动作必须如实描述）、原图细节恢复、或独立Studio资产库/批处理。
简化问题保留未完成，先做薄层/属性保真架构比较而非继续同输入删面/比例调参。

最新原始高模蒙皮诊断已完成，见docs/2026-10-09-high-skin-audit.md及
`.local/runs/2026-10-09-high-skin-audit/`：独立手腕30°探针使裤腿凸起，
Left/Right腿或髋主导顶点302/225个移动超过2mm。6例原预测top4权重追溯
吻合，指尖与腿混合已存在MIA预测；不是只凭关节数/未赋权0能判通过。
三帧实看，源hash未变，无动画交付。接续先研究手/裤腿区域约束与蒙皮质量
报告，不继续旧IK或把这两次诊断手腕旋转当成碰撞安全动作。

表面图试验也完成：2026-10-09-geodesic-skin-trial，确切原顶点顺序匹配，
手/腿高置信神经种子多源距离仅诊断，未修改权重。Left红标样本三视角局部
真实帧确认在裤面旁；部分点却更近手种子，直接geodesic分类不可靠。
不要同配置反复传播/删权重。下一步先可审查skin质量报告及原图/UV材质
辅助语义种子筛查；不能用主导组或神经置信度当真值。见geodesic-skin-trial文档。

UV颜色诊断和一次局部权重候选已完成，见docs/2026-10-09-uv-skin-trial.md。
原标签计数腿/髋>2mm形变302→38、225→30，但真实局部帧仍有裤面尖刺，
故候选不通过、未注册生产后端/未跑碰撞闸。选择1045实际改变1044，独立
验证geometry/UV/材质引用保持、无集合外变更、无未赋权；不等于全属性字节
证明。脚本性能中止和初验证no-op断言失败均留档。不要重跑同色阈值网格。
下一步优先实现可审查skin质量报告工具（数值/不相邻骨族混合/覆盖/固定
探针极值与真实近景），不是继续仅修计数。现原高模的可靠skin仍未通过。

只读skin_quality内核已实现，32独立测试/复审无blocker。实际rig原始导出
698962顶点报告LeftHand/LeftLeg671、RightHand/RightLeg527，suspicious，
源hash未变。只内核，不是CLI/MCP/execute或形变/碰撞完整工具；docs/skin-quality.md
列接续：通用受限GLB权重读取器→engine/三入口报告契约→固定形变近景。
不要再次跑旧腕部诊断或UV阈值网格来代替这些实现步骤。

skin-check工具已接入：受限GLB解析（多sets/normalized整数/正确skin映射）、
engine私有快照和原子报告、CLI/MCP/execute及缓存模块身份。独立规格/质量
审查无blocker，补glTF版本/整数枚举strictness。真实三入口报告suspicious、
698962顶点671/527同侧混合，原hash保持；初verifier tuple不符合JSON失败
保留，continuation读取旧CLI/MCP报告后execute通过。新批次skin-check-tool。
下一步固定关节形变和近景，仍不能接受现高模skin或声称碰撞安全。

skin-probe已接backend/engine/CLI/MCP/execute，固定轴探针、冻结原始正权重
并集（非主导mask）、真实full/closeup及孤立关键帧blend。高模2腕30°新工具
实跑13.82s，近景仍裤面撕裂；独立blend乱序播放resthash保持、样本误差
≤1.49e-8，非碰撞pass。初worker并发取景修复前证据保留，冻结新阶段已复验。
父目录symlink越界通过红测修复；最终validator/metadata新合成smoke通过，
旧高模report经最终validator核对有效，不重跑高模。docs/skin-quality.md记录
索引域/视角/统计范围和当前限制。下一步真正分界与蒙皮约束候选对照这些
固定证据，可靠skin仍未通过，别再只拿数字下降当修复。

三角形应变定位已完成：新批次skin-strain-audit，原真实诊断blend frames1/2/3
对比，左112/右83面有rest边>1e-6、伸长>10倍且增长>.002世界单位。4张
真实红色overlay rest/posed近景集中在裤面尖刺，原blend保持。仍不能证明
手裤几何粘连（骨标签非语义真值），未删面/切边/修权重。下一步核对这些
面及邻接patch的原UV/材质与语义，区分权重错标和真实几何连接后再修。
详见docs/2026-10-09-skin-strain-audit.md；截图要直接嵌入用户回复。

用户新增重点：脸部细节差，已官方调研，见docs/2026-10-09-face-reconstruction-
research.md。FLAME2023 Open单独开放/允许商用，旧模型/DECA/MICA/INFERNO
依然研究限制；FLAME_PyTorch根MIT与文件头声明冲突需澄清。优先CPU原图
脸ROI+landmark/visibility对齐投射和Open模板拟合验证；HRN/DetailGen为GPU
可选。已有photo-paint旧候选仍双嘴/侧缝，不重复原样参数。新增方案均未实跑。
头部改动后须重新验证颈接合/UV/蒙皮；当前裤面修复仍保留未完，不能替换目标。

用户新守则：先研究和迁入成熟上游，再删减，少重写算法。FaceVerseV4、3DDFA、
HRN、NextFace、FLAME_PyTorch已克隆到Local/Opensource，DetailGen原clone保留；
MediaPipe固定commit稀疏检出人脸Python/C++/graph源码，避免整套无关平台内容。
FaceVerseV4先完整28文件核hash迁入，再保留19、9文件归档移走；源码/三许可证/
Sim3DR保留，仅删eager network import以隔离可选依赖。上游几何CPUsmoke通过，
没有weights/照片到头部推理；规则见docs/engineering/upstream-reuse.md。

优先：工具适配及独立能力验证
→分区/蒙皮审核与动作闸→全链文件与Blender帧
→ Studio矩阵逐项独立开发。重定向失败不能靠重复同算法搜索或降低阈值掩盖。
低模和贴图必须联合保留细节，不能拿低分辨率截图证明精细。

CUDA访问仍缺，可继续Mac CPU/Metal；不降低碰撞阈值、不重标区域掩盖失败。
有限区域/整数帧检测不能声称全身连续不碰撞。无重写历史/强推；不覆盖用户
golden/参考图/权重，验收前不替换基线；硬件和许可受限项如实保留。

验收进展（10-09 深夜）：首批人工 visual_approval 已签发——Q版小满脸部精修
「看着不错」；silver-scarf/dark-knight 复杂角色「质量还可以」→贴图后「很好」，
范围限该三例，已知瑕疵（银巾睫毛区涂抹）仍挂账。

- weight-study-01 · 三角色蒙皮回迁对照已完成。见 .local/runs/weight-study-01/report.json 和 comparison.mp4。禁止据此替换原绑定，视觉待验收。

- layers-01 为衣物分层实验，三例重开验证均拒绝。下一步独立衣物边界与姿态约束拟合，勿用代理体替换原件。

- mac-parts-01 · P3-SAM CPU 与 HoloPart MPS 跑通 28 件。小满和科幻补全全部被拒，兔子仅保留 5 件。见 dense/filtered.mp4。

- mac-parts-02 外露面与权重补全实验已跑，抬臂拉丝改善，衣摆、裤脚与接触仍拒绝。见 fixed.mp4。

- mac-parts-03 局部补面保留材质和蒙皮，大量切边未闭合，科幻源网格拒绝。见 guard/comparison.mp4。

- cloth-01 小满 64 帧三路对照已跑。高模和碰撞代理仍相交，见 relative/comparison.mp4。

- cloth-02 五片低模代理与高模对照完成。裤腿有回摆，上身接触仍拒绝。见 detail.mp4。

- body-first-01 基础角色 53 骨，Blender 与 Godot 实际渲染 96 帧。外观和动作质量待改进。

- body-first-02 原画投影已在 Godot 播放，发饰、侧面和腕颈边缘仍需改进。

- body-first-03 比例测量、绑定适配和独立花饰。Godot 96 帧，跨骨架只验证机械执行。

- body-first-04 两例共用 MPFB A 生成路径，Godot 96 帧。黑骑士拒绝，发型和嘴线仍不符合原图。

- body-first-05 参数化身体、头部形变、发型二选一，Godot 双例 96 帧。见 auto/geometry.png。

- body-first-06 独立服装试穿已跑，静止已有交叉，深蹲拒绝。见 comparison.mp4。

- body-first-07 双例 96 帧 Godot 合并动画实测。银围巾深蹲膝部改善，双例全帧仍有相交，拒绝交付。见 .local/runs/body-first-07/comparison.mp4。

- body-first-08 新动作转身、鞠躬、单腿抬膝，两例 Godot 各 96 帧。大衣与裤腿、围巾末端相交计数归零。身体相交仍存在，拒绝交付。见 .local/runs/body-first-08/comparison.mp4。

- body-first-09 参考 Blender Skills 2.1.0 预模拟和软固定。小满上衣裤腿相交 932→0，静止残差 4.6023 mm，两例身体仍相交。拒绝交付。

- body-first-10 CLI 小满、MCP 银围巾，侧弯、双臂前伸、后屈腿。静止前五帧顶点位移均为 0，身体相交仍为 96/96 帧，拒绝交付。见 .local/runs/body-first-10/comparison.mp4。

- head-restore-01 回到早期 Pixal 完整网格，双例头颈预览 96 帧。侧脸缺陷仍在，不替换全身链。

- head-restore-02 侧脸异常暗色自动修正，双例各 96 帧同角度验证。耳下接缝仍在，未验收。

- head-restore-03 同灯光检查唇线、眼窝和下巴权重，见 head.mp4 与 clay.png，仍为实验。

- chibi-replay-01 原 Q 版正面重新推理与旧版几何贴图一致，7 骨上身问候，视觉待审，见 .local/runs/chibi-replay-01/delivery。

- fullbody-01 两个站姿高模经 CLI/MCP 跑通 19 骨、三段动作、11 组碰撞检查及 Godot 导入。两例均因拉伸拒绝，银围巾另有 62 帧相交。

## fullbody-02 · 手动验证

仓库 .local/runs/fullbody-02 的 selection.json 和 report.json 是本轮索引。
轻型机甲 scout9 待审。重型 titan5 已解除手与裙甲的错误绑定，头盔运动受高领
限制。检测 11 组相交为零，但深蹲拉伸拒收。小满 y5 肩袖拉伸减少，脚底仍连通。
银围巾 p4 切口有补面，首尾相交严重。两位人物均拒收。保留原模型与失败样本。
接续优先量化硬质板件形变、分离臀甲与大腿、拆分人形鞋底薄片，再做动态验证。
不重启自动循环。见 docs/fullbody-preview.md 和 docs/PROGRESS.md。

## agent-release-01 · 外部 Agent 工具发布

入口收敛为 CLI、stdio MCP 和仓库 Skill。已下线独立 Studio/HTTP 界面及旧控件。
任务目录保留，创建时拒绝重名。README、中文说明、接入示例与四例验证见 PROGRESS。
本机测试 750 项通过，Python 3.12 干净环境 749 项通过、可选 MediaPipe 一项跳过。
人物和机甲的美术与动作验收状态沿用 fullbody-02，不因发布工具而改变。

## face-material-01

银围巾下巴权重自动修正，深蹲对照见 face.png、squat.mp4。用旧区域复测仍有
14 帧相交，整模拒收。小满动画字节一致。材质探测已接 CLI、MCP 和 Skill。
DMS46 的二维标签仅供复核，机甲和头发误判明显。见 docs/material-probe.md。

## face-tone-01

银围巾正脸旧投影遮罩边缘导致额头和侧脸断色。局部校色已接入 CLI/MCP，
见 comparison.png、squat.mp4 和 report.json。旧模式可复现，动作和碰撞
报告未变。眼角黑边仍在，整模仍拒收。

## face-precision-01

银围巾原图高分辨率回投已在 CLI/MCP 复现。见同名批次 history.png、
squat.mp4、budget.png 和 report.json。眼部仍为贴图。全身动画的首尾交叉、
衣物拉伸尚未通过。15.4 万面版本拓扑退化被隔离。下一步先分离袖口与躯干
粘连，修复休止姿势，再做分区保护的减面及表情测试。保持原版分区和阈值。

## game-p0-01

以 .local/runs/game-p0-01/report.json、young-fixed.json、senior-fixed.json
为准。小满 review-fixed 和银围巾 review-senior 为最终版本。face.mp4 和
body.mp4 左旧右新。两种分区的身体检查及眼球眼睑逐帧检查均通过，仍待美术
认可。不要使用旧 review-young。下一步检查肩腋、袖内、眼窝、上下眼睑之间
及帧间接触，补服装独立运动、补面法线、四边面环线及游戏 LOD。

## eye-source-01

上一轮眼球使用固定色板和双高光，用户指出不像原图。已改为按任务原图取样。
对照图 source-before-after.png，动画 blink.mp4，最终模型 after/{young,senior}。
无可追溯来源则保留原眼，不生成眼球或眨眼，检测显示 null。双角色及无参考对照
见 report.json。眼尾、眼窝过渡、闭眼线和表情仍需美术复核。

## eye-source-02

手动验证批次 .local/runs/eye-source-02/。reference-first-current.png 从左到右为原图、
game-p0-01 固定眼球、本次自动结果。compare.mp4 左旧右新，先正常速度再半速。
after/{young,senior}/motion.blend 可播放。原图取样、眼尾随眼睑运动、眨眼、
双分区碰撞及 Godot 导入证据见 report.json，仍为 needs_review。小满闭眼眼窝
边界和发梢残点、银围巾下眼睑细纹仍需改善。自动循环保持关闭。

## eye-source-03

上一版推送至 90d5c2b。本地新候选的四份 CLI 报告、Blender 和 Godot 证据在
.local/runs/eye-source-03/report.json。blink.mp4 是小满、银围巾的前后对照。
generalization.mp4 是卷发女工、灰发男士的动画，左为旧版失败后留下的 base.glb，
右为新版。男士额外走了肖像投射，女工该步骤失败，保留原始 GLB 继续。四例
均 needs_review。闭眼上缘、太阳穴和深肤色眼睑色差仍明显。自动化保持关闭。

## eye-source-04

本轮只看 `.local/runs/eye-source-04/final/` 和批次根的 report.json。
批次根的 after/ 是发现眼尾闭合缺口的中间候选，保留作反例。比较基线是
239974e。四例复用已生成的不同角色，卷发人物额外重跑原图投射。
看 blink.mp4 和 transfer.mp4，左为基线、右为新候选。四例均 needs_review。
下一步优先解决卷发人物太阳穴的硬边和小满上眼窝的圆弧，不应继续简单加深
眼下细纹。需要独立闭眼参考和不同光照的盲测。自动化保持关闭。

## eye-source-05

对照基线 fa89f08。报告在 .local/runs/eye-source-05/report.json，
交付对照在 guarded/final/blink.mp4、light-23.png、light-72.png。
根目录 final 是第一轮偏转过大的反例。小满柔光上眼窝圆弧和卷发角色的
太阳穴色块减弱。硬侧光闭眼时局部梯度仍比基线高，面部接缝未消除。
窄眼两例 GLB 与基线逐字节一致。四例均 needs_review，自动化保持关闭。
下一步应测眼窝遮挡和光照对接缝的影响，保留灯光对照与原图约束。

## eye-source-06

GitHub main 已核对至 9b48963。本地续作见 .local/runs/eye-source-06/report.json
和 aperture/final/blink.mp4、light-23.png。根目录 final/ 遮住部分眼球，
morph/ 闭眼阴影变差，均为反例。保留的方案保护眼睛开口并限制深度形变。
两例大眼的正侧面投影测量保持了原有眼球可见面积。两例窄眼 GLB 与基线相同。
硬光下仍可见眼周接缝。下一步用独立角色、闭眼参考和逆向侧光检测遮挡，
勿把固定视角的像素计数当成拓扑或美术验收。自动化保持关闭。

## eye-source-07

已同步 07982b7。对照图在 .local/runs/eye-source-07/reverse-23.png 和
reverse-72.png。复用了两版角色场景，未改模型。反向侧光仍能看到闭眼
接缝，继续保留两向光照对照。开发循环暂停，单独的 main 同步任务已启用。

## eye-source-08

按用户要求，开发循环与定期同步均保持关闭。手动在 37acf5f 上继续。
证据在 .local/runs/eye-source-08/。先看 final/review.mp4（左旧右新），
再看 report.json。新飞行员与园艺师原版均无法出片，左栏沿用旧眼睑，
两栏共用修复后的定位。两例都参与了定位或材质调试，不能当独立盲测。
六例需要人工复核。飞行员侧面仍有凸起，小满硬光仍有眼窝圆边，
银围巾的眼角指标略差。下一步需验证睫毛与面部的几何连接，防止
补色掩盖形体错误。不要复用 tex3 或 wing6 的翻面网格。

## eye-source-09

上一轮 caa0ce0 已核对远端。新工具只在本地，见 docs/fullbody-preview.md。
证据 .local/runs/eye-source-09/review/review.mp4 及同级 pilot 和 senior
目录的 motion.blend、orbital-audit.json。外圈共享顶点，眼睑随主体形态键运动。
仍有周围扫描面相互接触、强光色差、虹膜比例和眼下细纹问题，视觉未验收。
原 GLB 未替换，游戏导出未验证，定时同步未开启。

## eye-source-10

前一版 fb9df3e 已推送。本轮本地复测见 .local/runs/eye-source-10/report.json
和 final/all.mp4。小满取 revised/young，其他五例取 final 下同名目录。
原眼球尺寸保留，六例局部逐帧检查通过。厨师的浓眉误检已按双眼投影高度复核。
强侧光色差、眼尾和细纹仍需优化。园丁旧试验有自交，不计入六例。视觉未验收。

## eye-surface-02

本地独立实验见 .local/runs/eye-surface-02/report.json、final/all.mp4
和 final/gray-23.png。四例在原始眼球尺寸下通过完整局部检查。小满上睑
竖褶减轻但闭眼过平，老奶奶眼袋和眉弓仍不平整。配准和 Rigify 是独立对照。
未替换模型，未开启定时同步，视觉验收待定。

## eye-surface-03

本地新增 --reference 可选实验，见 docs/fullbody-preview.md。四例复测和
双向光照对照在 .local/runs/eye-surface-03/verified，all.mp4 为四例，
sidelight.mp4 为小满和银围巾。眼球位置流未改，眼周内外层联动。小满
睫毛暗区与原图重叠有改善，其他三例未见一致收益。未设为默认，视觉未验收。

## open-eye-review-01

用户否决当前整体观感。停止把眼部暗区 IoU 当作美术改进依据，暂不采用
eye-surface-03。对照 .local/runs/open-eye-review-01/reference.png。早期
活动版仅作对照，未获验收。原图和生成几何、材质缓冲区一致，未回写模型。

## rest-lock-01

手动批次 .local/runs/rest-lock-01 已登记。小满原 Pixal 和银围巾旧精修 GLB
分别验证保留原脸的身体绑定。见 report.json、compare.mp4、elder.mp4 和
actions.png。小满薄底座切除、受限回投是独立可选项。四次技术复测均需
人工评审，无眨眼。小满眼睛偏暗、银围巾原始眼周纹理、裙摆及上臂仍有缺陷。
保留原资产与旧试验，未切换默认路线，定时任务继续关闭。

## rest-blink-01

手动批次 .local/runs/rest-blink-01。CLI 和 MCP 增加可选 surface_blink，
保留上批已绑定网格与原贴图，增加一条 Blink 形变。看 blink-6.mp4、
same-frame.png、actions.mp4 和 report.json。小满与银围巾两角度各三帧
睁眼回归与上批像素相同。四例 121 帧技术检查见 PROGRESS。飞行员和园丁
闭眼仍有明显残影与眉毛形变，不采纳为通用默认。银围巾裙腿连体，平滑和
保体积两组实验否决。无独立眼球控制，视觉未验收，自动化仍关闭。

## likeness-review-01

用户否决 rest-blink-01 整体效果。该批次仅作失败对照，不作为美术基线。
见 .local/runs/likeness-review-01/calibrated.png、surface.png、fill.png。
小满静态材质、眼形与原画已有差距，闭眼压缩另有缺陷。未替换资产或更改
默认路径。后续先看静态同机位和侧面，保留原画为目标。

## mazat-local-01

已本地跑通 Mazat 1.4.1 原生模板、三种参数变体、表情、裙装检查和 Blender
重载，见 .local/runs/mazat-local-01/report.json 与 comparison.mp4。
连衣裙深蹲 19/38 帧报警，短发开衫版与小满有明显造型差距。只保留研究
对照，未采用为默认，未替换原资产。用户视觉验收待定。

## avatar-audit-01

CLI/MCP 已增加局部眨眼位移检查和 Mazat 裙面检测。实验性 preview 可从
单裙装动作 GLB 烘焙独立的修正副本。小满动作重定向到棕发 Mazat 模板，
121 个采样点中 19 个警告降到 0。477 个独立压力姿态仍有 4 个拒收。
见 .local/runs/avatar-audit-01/report.json、result/review.mp4、
result/candidate.blend 和 stress-review/frames。旧小满单图集返回 incomplete。
没有恢复自动化、替换模型、启用默认修正或确认美术通过。
