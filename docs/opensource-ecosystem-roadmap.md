# Open-Source Ecosystem Expansion Roadmap

OpenFigura's engineering policy (**Reuse before new algorithms**, see
`docs/engineering/upstream-reuse.md` and Law #5 **License honesty**) is to
integrate proven open-source projects behind stable, env-discovered backends
rather than reimplementing geometry, neural generation, or rigging from scratch.

No weight, binary, or non-permissive code is ever bundled into the core Python
package. External tools run in isolated subprocesses or user-configured Python
environments, report `unavailable` honestly when absent, and keep their own
licenses recorded verbatim in the ledger.

---

## 1. Image-to-3D Generation (Geometry & Texture)

| Project | Capability | License (verify upstream) | Hardware | Integration Priority & Role |
|---|---|---|---|---|
| **pixal3d.cpp / TRELLIS-family** | Single-view image → textured GLB + BiRefNet cutout | Upstream model/runtime licenses | Metal / CUDA | **Integrated (`pixal3d`)** — current baseline |
| **TripoSG** | High-detail single-view SDF/mesh geometry | MIT (verify weights) | CUDA 8–16 GB | **P1** — geometry A/B on faces & hands (Windows RTX trial) |
| **Hi3DGen** | Normal-bridging image → high-detail geometry | MIT (ICCV 2025) | CUDA | **P1** — sharp relief / face & cloth detail comparison |
| **Hunyuan3D-2 / 2.1** | Shape + PBR texture generation (Delight + Multi-view paint) | Tencent Hunyuan3D Community License (check commercial caps!) | CUDA 12–24 GB | **P1 (license-gated)** — strong geometry + PBR texture baseline |
| **Step1X-3D** | Geometry + textured 3D asset generation | Apache-2.0 (verify weights) | CUDA | **P2** — permissive-license multi-backend alternative |
| **TripoSF** | SparseFlex arbitrary-topology / watertight mesh reconstruction | MIT | CUDA | **P2** — high-resolution watertight reconstruction for 3D printing |

---

## 2. Game-Ready Retopology, UV, Collision & Mesh Repair

| Project | Capability | License | Hardware | Integration Priority & Role |
|---|---|---|---|---|
| **Blender Headless** | Decimate, QuadriFlow, Smart UV, Cycles bake, FBX/OBJ/STL/USD | GPL-3.0 (external CLI) | CPU | **Integrated** — core CPU-first mesh/bake/render engine |
| **Instant Meshes** | Fast field-aligned quad-dominant retopology | BSD-3-Clause | CPU | **P1** — solves QuadriFlow cancellations on raw generated meshes |
| **QuadWild / QuadriFlow** | Feature-preserving quad remeshing | GPL-3.0 / BSD (external CLI) | CPU | **P2** — editable quad topology for character/hero assets |
| **xatlas** | Fast, clean UV chart packing & unwrapping | MIT | CPU | **P1** — faster, higher-packing-efficiency UV alternative to Blender Smart Project |
| **CoACD** | Approximate convex decomposition for game physics colliders | MIT | CPU | **P1** — upgrades `mesh collision` from coarse hulls to accurate game colliders |
| **gltfpack (meshoptimizer)** | Quantization, meshopt/Draco compression, draw-call optimization | MIT | CPU | **P1** — game/WebGL runtime delivery optimization (plan in `docs/2026-10-09-gltfpack-plan.md`) |

---

## 3. 3D Printing: Watertight Repair, Slicing QA & Part Splitting

| Project | Capability | License | Hardware | Integration Priority & Role |
|---|---|---|---|---|
| **OpenFigura `print-check`** | Welded-topology open/non-manifold edges, shells, overhang, bed contact, unit scale, build-volume fit | AGPL-3.0 (built-in stdlib) | CPU | **Integrated** — zero-dep local pre-print gate |
| **PyMeshLab** | Shape-diameter wall-thickness proxy, hole filling, self-intersection detection | GPL-3.0 (external Python) | CPU | **Integrated (wall proxy)** — P1 to add opt-in self-intersection check |
| **Manifold (`elalish/manifold`)** | Guaranteed watertight boolean ops, plane cuts, and solid repair | Apache-2.0 | CPU | **P1** — foundation for watertight repair + printable part splitting & keyed connectors |
| **PartField / SAMPart3D** | Neural 3D semantic part segmentation | Verify upstream (MIT/Apache vs NC) | CUDA | **P2** — replaces topology-only `mesh segment` for multi-color & split-to-print workflows |
| **lib3mf / trimesh** | Native `.3mf` export (multi-color / print metadata) & manifold checks | BSD-2 / MIT (external Python) | CPU | **Integrated (`trimesh` in `evaluate`)** — P2 for `.3mf` multi-part export |

---

## 4. Matting, Texture Refinement & PBR Delighting

| Project | Capability | License | Hardware | Integration Priority & Role |
|---|---|---|---|---|
| **BiRefNet** | High-accuracy foreground alpha matte (hair/ears/thin props) | MIT | CPU / CUDA / Metal | **Integrated via pixal3d** — P2 as standalone preflight/matte backend |
| **photo-paint (image-to-3dlab)** | Reference pixel projection onto BaseColor atlas with trust mask | Apache-2.0 | CPU | **Integrated (`refine-texture`)** — face/head ROI sharpening |
| **IntrinsicAnything / Delighting** | Albedo / shading separation (remove baked shadows from generated textures) | Verify upstream | CUDA | **P2** — true relightable PBR albedo for Unreal/Unity/Godot |
| **MV-Adapter** | Multi-view consistent texture synthesis / re-texturing | Apache-2.0 | CUDA | **P2** — re-texturing existing untextured or retopologized meshes |

---

## 5. Rigging, Skinning, Facial Expressions & Animation

| Project | Capability | License | Hardware | Integration Priority & Role |
|---|---|---|---|---|
| **Make-It-Animatable (MIA)** | Neural 52-joint Mixamo skeleton + skin weight prediction | MIT | CPU / CUDA | **Integrated (`autorig`)** — verified on full-body characters |
| **UniRig** | Unified autoregressive skeleton + skinning for humanoids, quadrupeds, and props | MIT (verify weights) | CUDA | **P1** — expands autorig beyond Mixamo humanoids (animals, creatures, props) |
| **MakeHuman CC0 Face Units** | ARKit-compatible facial blendshape morph targets | CC0 | CPU | **Integrated (`expression-align`, `expressions`)** |
| **FaceVerse v4 (vendored source)** | Parametric 3D face geometry basis (source audited in `third_party/faceverse-v4/`) | MIT (weights separate) | CPU / CUDA | **Audited / Dormant** — weights authorization must be verified before enabling |
| **UniMate** | Text-to-motion for arbitrary skeletons | MIT code / **CC BY-NC 4.0 weights** | CUDA | **Integrated (NC-gated `animate`)** — requires explicit per-call `accept_nc_license=True` |
| **CMU Mocap / LAFAN1** | Open motion-capture clip library for commercial-safe retargeting | Open research / Ubisoft LAFAN1 (verify terms) | CPU | **P1** — commercial-safe alternative to NC-gated motion generation via `retarget` |

---

## 6. Backend Conformance Checklist (for every new integration)

Every external open-source project added to OpenFigura must satisfy:

1. **Env-var discovery, never hardcoded personal paths**: missing runtime reports `Capabilities(available=False, reason=...)`.
2. **Declared conventions in `capabilities().notes`**: coordinate up-axis, front facing (`+Y` vs `-Z`), unit scale, and upstream license.
3. **Isolated subprocess / read-only input snapshots**: never mutate source artifacts; emit machine-readable JSON reports and SHA-256 hashes.
4. **License gates**: non-commercial (`CC BY-NC`, `PolyForm NC`) weights must require an explicit per-call opt-in recorded in `provenance.json`, or be rejected outright if incompatible.
5. **Thin integration glue**: add the verb/adapter in `core/ops/` and `backends/` first; CLI, MCP, and Local Web Studio automatically mirror the exact same engine contract.
