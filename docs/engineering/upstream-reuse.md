# 上游代码复用与减法守则

用户2026-10-09明确要求：优先拉取成熟源码，迁入后删减，不重新起草已有算法。
这条约定适用于之后的建模、脸部、蒙皮、渲染和动作工作。

1. 新算法前先查`Local/Opensource`和对应官方源码，给出可复用模块。已有合适
   实现时默认迁入；自行实现须先记录具体许可、依赖、质量或接口阻碍，不凭偏好。
2. 先克隆固定commit，研究输入/输出、数值单位、资源加载、设备选择和调用链。
   不把README演示、代码存在或CPU renderer当成端到端推理已通过。
3. 代码、weights、数据、第三方子模块分别核许可。保留LICENSE/NOTICE/署名；
   不把第三方代码改标AGPL，不以开源徽标推断所有资产可商用。
4. 合适源码先完整复制到仓库工作副本，排除.git等管理信息；逐文件hash确认，
   再做减法。例图、摄像头/网页演示、训练入口、平台binary等按需要移走。
   删除文件留主仓库`.local/runs/<batch>/removed/`，原clone保留；可按原相对路径恢复。
5. 优先不改算法。允许薄adapter处理OpenFigura契约、私有输入、hash、失败报告、
   CPU/GPU选择与包路径；源修改逐条列patch理由和前后hash，区分算法/接线变化。
6. 可选重依赖隔离，不能让基础CLI/MCP导入就加载torch/weights；不要为一个
   算法直接套整个上游UI、环境或下载脚本。审查后只安装实际需要的依赖。
7. 保留上游已有测试与结果格式；增加输入、单位、坏值、真实程序与打包检查。
   没有weights只测了几何函数，应直说；正式adapter未接好不能标已集成推理。
8. 每批记录仓库URL、commit、许可证、保留/移走/修改文件、恢复路径、依赖及
   实际验证。发布包也带源记录和许可；模型改进必须附真实同条件前后图。
9. 原资产/golden不覆盖，阈值不放宽，失败不得包装成成功；版本冻结后再运行
   重实验，避免编辑worker与正在执行的worker重叠。

## 首批执行

FaceVerse V4固定`19c67cc4d7234b1ea7d55a185a2cb55fd49bb877`，28文件先
完整迁入并核hash，再保留19上游文件、移走9文件到本地archive。
保留FaceVerse参数/眼嘴/投影/法线/光照解码、network源码、Sim3DR CPU源码
和三份MIT许可。只在`faceversev4/__init__.py`删除网络eager import，让单独
几何解码不要求OpenCV/torchvision；未重写算法。

代码迁入不代表脸已修好。weights未打包，CPU只实际调用了无weights的上游
旋转/眼旋转/投影/法线函数；未验证照片→FaceVerse参数→完整头部生成。
Sim3DR保留源码，尚未编译。详见`third_party/faceverse-v4/SOURCE.json`。

## eye-source-05 眼周接缝

本次按提交固定三个只读研究快照。桌面 Local/Opensource 下为稀疏检出。
运行时继续使用项目已有的 SciPy 和 photo_paint，不引入新依赖或第三方资产。

| 快照 | 阅读范围与许可 | 使用边界 |
| --- | --- | --- |
| [SciPy](https://github.com/scipy/scipy/blob/62773c8eba83d49ca2a287adb25130bde2a16430/scipy/interpolate/_rbfinterp.py) | 插值源码，BSD-3-Clause | 直接调用环境中 SciPy 1.18.1 的 RBFInterpolator。以眼睛半宽为单位，用有平滑项的薄板样条拟合可见皮肤样本。快照只作源码参考。 |
| [libigl](https://github.com/libigl/libigl/blob/6ef11ac680bb75910698443206ef8de21899f03d/tutorial/501_HarmonicParam/main.cpp) | 角度加权法线、边界与调和参数化。核心相关头文件标注 MPL-2.0 | 这些函数需要几何对应关系。当前眼睑和脸部独立且存在多层遮挡，投到同一平面不保证一一对应。未编译、复制或引入其 C++ 模块。 |
| [ICT-FaceKit](https://github.com/USC-ICT/ICT-FaceKit/blob/da5f95a607f5e6b37755b38d3385d7f2853732e5/README.md) | MIT，固定拓扑及眼窝、眼球、过渡区分工 | 借鉴分区。静态索引无法直接套用任意 Pixal 三角网格。没有引入模型或权重。 |

OpenFigura 负责筛选有效样本、转换坐标和限制作用区域。复用现有
`photo_paint.rasterize` 与 `sample_rgb` 读取可见面和 UV 颜色。
没有新增源码搬运、删减、二进制分发或运行上游安装脚本。

## eye-source-06 眼周深度

延用上一批的本地 SciPy 检出和现有 photo_paint 光栅化实现。运行时用
SciPy 的 gaussian_filter 平滑有效深度，用 OpenCV remap 采样。原有
skin_limits 投影器的变量是骨骼权重，无法限制闭眼形变目标的三角面方向。
新代码沿用逐约束投影的做法，将变量限制在深度轴，利用三角面叉积对这
一轴位移的线性关系，限制有向面积与边长变化。libigl 的边界参数化需要
明确的对应环，当前扫描网格没有这种对应关系。本批未迁入新第三方源码、
模型或权重。没有将两层表面标记为焊接完成。

## eye-surface-02

- [Robust Laplacians](https://github.com/nmwsharp/robust-laplacians-py/tree/668a4ff0174682c7c2c3be957c45e2fdb0e68589)
  (MIT, Nicholas Sharp). The optional offline tool calls the 1.1.0 wheel's
  mesh_laplacian directly. SciPy handles the sparse solve and interpolation.
- [MeshMonk](https://github.com/jsnyde0/meshmonk/tree/0dca056f76cdc022a78932e430b2239cb15c55a4)
  (Apache-2.0, keep LICENSE and NOTICE), wheel 0.3.0. Local nonrigid fit
  study only. ICT-FaceKit at the revision above supplied three MIT OBJ
  files via git show from FaceXModel (generic_neutral_mesh, eyeBlink_L
  and eyeBlink_R). libigl 2.6.3 Python wheels read the triangles and
  boundary loops and provided the comparison cotangent operators.
  Unconstrained registration changed aperture proportions. The resulting
  vertices and expression deltas are excluded from the preview.
- Blender 5.2.2 bundled Rigify face.skin_eye, GPL-2.0-or-later.
  Tested the generated control constraints in separate Blender processes.
  Per-control radii did not guarantee matching upper/lower contact points.
  The shipping preview uses the original shape keys and common closure.
  No third-party source, assets, environment or weights were copied to git.
  Recover the two new upstream checkouts under Desktop/Local/Opensource
  at the linked revisions. See PROGRESS for the local comparison batch.

## rest-blink-01

The ICT / MeshMonk trial above changed the open aperture, and the Rigify
trial expects separate lid margins. Neither provides compatible point IDs
for the painted, single-surface Pixal mesh. For a reversible control, reuse
character_eyes.locate (including the vendored photo_paint rasterizer),
character_finish.streams and existing GLB packing and Blender checks.
Limit the new experiment to mapping these measurements to a local morph
on the same mesh. This tests a painted blink, not globe motion. No new
third-party assets or license changes.

## avatar-audit-01

Mazat 1.4.1 at 9b1d42a93d1ac96f98878bb40704cdbf3b2e0862
([source](https://github.com/maravillalabs/mazat/tree/9b1d42a93d1ac96f98878bb40704cdbf3b2e0862),
MIT). The existing shirt-model import opens the author's local library on
module load. The upstream skirt runner loads saved motion samples and needs
VRMC_vrm, which the baked GLB does not retain. Extract the scorer, primitive
readers, skinning and visible intersection utilities and supply task motion
or evaluated joint matrices. Preserve upstream thresholds and the original
author notice. The project GLB readers reject sparse deltas while the real
Blink accessor is sparse. Extend the prior local measurement trial for
those streams and material-specific reporting. Do not ship characters,
artwork, weights, motion libraries or an editor.

Mazat src/skirt-fit.js applies static weights. The local static trial introduced
four new running intersections. Keep sharing, writeWeights and warp.js smooth
from the pinned sources. Limit the added experiment to weighting the front
by concurrent hip flexion and expressing its displacement as linear blend
shape keys. Run the same scorer before and after serialization. Reject any
per-key regression. No persistent weight changes.
