// Offline bridge between OpenFigura task files and the pinned Mazat scorer.
import { readFileSync } from "node:fs";
import { pathToFileURL } from "node:url";
import { join } from "node:path";
import { corrective } from "./avatar_corrective.mjs";
import { createScorer } from "../_vendor/mazat/scorer.mjs";

const [deps, path, motion, piece] = process.argv.slice(2);
const dependency = (file) => import(pathToFileURL(join(deps, file)).href);
const three = await dependency("three/build/three.module.js");
const png = await dependency("fast-png/lib/index.js");
const { Matrix4, Vector3, Quaternion } = three;
const { scoreSkirt, needsReview, limits, stream, bindMatrices } = createScorer(
  three,
  png,
  validatePart,
);

function check(test, message) {
  if (!test) throw Error(message);
}
function validatePart({ pos, tri, uv, indices, weights }, joints) {
  const count = pos.length / 3;
  check(
    tri.length &&
      tri.length % 3 === 0 &&
      uv.length === count * 2 &&
      indices.length === count * 4 &&
      weights.length === indices.length,
    "Invalid skirt streams",
  );
  check(
    pos.every((x) => Number.isFinite(x) && Math.abs(x) < 100) && uv.every(Number.isFinite),
    "Invalid model space or UV",
  );
  for (const i of new Set(tri)) {
    check(Number.isInteger(i) && i >= 0 && i < count, "Invalid vertex index");
    let sum = 0;
    for (let j = i * 4; j < i * 4 + 4; j++) {
      check(
        Number.isInteger(indices[j]) &&
          indices[j] >= 0 &&
          indices[j] < joints &&
          weights[j] >= 0 &&
          weights[j] <= 1,
        "Bad skin influence",
      );
      sum += weights[j];
    }
    check(Math.abs(sum - 1) <= 1e-4, "Non-unit weights");
  }
}
const bytes = readFileSync(path),
  end = 20 + bytes.readUInt32LE(12);
const doc = JSON.parse(bytes.toString("utf8", 20, end));
const model = { doc, binary: bytes.subarray(end + 8, end + 8 + doc.buffers[0].byteLength) };
const body = doc.nodes.find((n) => n.name === "Body" && n.mesh != null);
check(
  body && doc.nodes.filter((n) => n.name === "Body" && n.mesh != null).length === 1,
  "Expected one Body",
);
const skin = doc.skins[body.skin];
check(
  skin.joints.length === new Set(skin.joints).size &&
    skin.joints.every((i) => Number.isInteger(i) && doc.nodes[i]),
  "Invalid skin joints",
);
const mesh = doc.meshes[body.mesh],
  count = mesh.primitives[0].targets?.length ?? 0;
check(
  count <= 128 && mesh.primitives.every((p) => (p.targets?.length ?? 0) === count),
  "Invalid Body morph count",
);
const defaults = body.weights ?? mesh.weights ?? Array(count).fill(0);
check(
  defaults.length === count && defaults.every((v) => v === 0),
  "Unsupported nonzero default Body weights",
);
function targetsFor(p, length) {
  return p.targets?.map((target) => {
    if (target.POSITION == null) return null;
    const a = doc.accessors[target.POSITION];
    check(
      a.type === "VEC3" && a.componentType === 5126 && a.count * 3 === length,
      "Invalid Body morph dimensions",
    );
    const values = stream(model, target.POSITION);
    check(
      values.every((v) => Number.isFinite(v) && Math.abs(v) < 10),
      "Invalid Body displacement",
    );
    return values;
  });
}
const inverse = doc.accessors[skin.inverseBindMatrices];
const view = doc.bufferViews[inverse.bufferView];
check(
  inverse.count === skin.joints.length &&
    inverse.type === "MAT4" &&
    inverse.componentType === 5126 &&
    Number.isSafeInteger(inverse.byteOffset ?? 0) &&
    (inverse.byteOffset ?? 0) >= 0 &&
    !inverse.sparse &&
    !view.byteStride &&
    (inverse.byteOffset ?? 0) + 64 * inverse.count <= view.byteLength,
  "Expected dense inverse bind matrices",
);
const binds = bindMatrices(model, skin);
check(binds.every(Number.isFinite), "Invalid inverse binds");
for (let i = 0; i < skin.joints.length; i++) {
  const bind = new Matrix4().fromArray(binds, 16 * i);
  check(Math.abs(bind.determinant()) > 1e-10, "Singular inverse bind");
}
const legs = {
  leftUpperLeg: "J_Bip_L_UpperLeg",
  leftLowerLeg: "J_Bip_L_LowerLeg",
  rightUpperLeg: "J_Bip_R_UpperLeg",
  rightLowerLeg: "J_Bip_R_LowerLeg",
};
const human = doc.extensions?.VRMC_vrm?.humanoid;
if (!human) {
  // OpenFigura playback GLB copies retain Mazat joint names but omit the VRM extension.
  const humanBones = {};
  for (const [key, name] of Object.entries(legs)) {
    const found = skin.joints.filter((i) => doc.nodes[i].name === name);
    check(found.length === 1, "Missing unique leg joint");
    humanBones[key] = { node: found[0] };
  }
  doc.extensions ??= {};
  doc.extensions.VRMC_vrm = { humanoid: { humanBones } };
}
for (const key of Object.keys(legs))
  check(
    skin.joints.includes(doc.extensions.VRMC_vrm.humanoid.humanBones[key]?.node),
    "Missing skinned leg joint",
  );

function normalizedFrames() {
  check(human && !count, "Normalized pose input needs a VRM humanoid without Body morphs");
  const { frames } = JSON.parse(readFileSync(motion, "utf8"));
  check(Array.isArray(frames) && frames.length && frames.length <= 1200, "Expected 1–1200 frames");
  return frames.map(({ pose }) => {
    const rotations = {};
    for (const key of Object.keys(legs)) {
      const q = pose[key]?.rotation;
      check(
        Array.isArray(q) &&
          q.length === 4 &&
          q.every(Number.isFinite) &&
          Math.abs(Math.hypot(...q) - 1) < 1e-4,
        "Expected normalized leg quaternions",
      );
      rotations[key] = new Quaternion(...q);
    }
    for (const key of [
      "spine",
      "chest",
      "upperChest",
      "neck",
      "head",
      "leftShoulder",
      "rightShoulder",
      "leftUpperArm",
      "rightUpperArm",
      "leftLowerArm",
      "rightLowerArm",
      "leftHand",
      "rightHand",
    ]) {
      if (!pose[key]) continue;
      const q = pose[key].rotation;
      check(
        Array.isArray(q) &&
          q.length === 4 &&
          q.every(Number.isFinite) &&
          Math.abs(Math.hypot(...q) - 1) < 1e-4,
        "Invalid pose rotation",
      );
      rotations[key] = new Quaternion(...q);
    }
    return { rotations };
  });
}

function bakedFrames() {
  check(doc.animations?.length === 1, "Expected one baked animation");
  const clip = doc.animations[0],
    tracks = new Map(),
    nodes = doc.nodes;
  const parents = new Map();
  nodes.forEach((node, i) => {
    for (const child of node.children ?? []) {
      check(!parents.has(child) && nodes[child], "Expected a tree");
      parents.set(child, i);
    }
  });
  const order = [];
  const visit = (i, depth = 0) => {
    check(depth < 256, "Invalid node hierarchy");
    if (order.includes(i)) return;
    if (parents.has(i)) visit(parents.get(i), depth + 1);
    order.push(i);
  };
  skin.joints.forEach((i) => visit(i));
  let times;
  for (const { target, sampler } of clip.channels) {
    const { node, path } = target;
    if (path === "weights" && nodes[node] !== body) continue;
    check(
      nodes[node] && (["translation", "rotation"].includes(path) || (path === "weights" && count)),
      "Unsupported animated channel",
    );
    const ch = clip.samplers[sampler],
      key = node + ":" + path;
    check(
      !tracks.has(key) && ["LINEAR", "STEP"].includes(ch.interpolation ?? "LINEAR"),
      "Expected baked tracks",
    );
    const input = stream(model, ch.input),
      data = stream(model, ch.output);
    times ??= input;
    const width = path === "weights" ? count : path === "rotation" ? 4 : 3;
    const attr = doc.accessors[ch.output];
    check(
      doc.accessors[ch.input].type === "SCALAR" &&
        doc.accessors[ch.input].componentType === 5126 &&
        attr.componentType === 5126 &&
        attr.type === (path === "weights" ? "SCALAR" : "VEC" + width),
      "Invalid track format",
    );
    check(
      input.length === times.length &&
        input.length > 1 &&
        input.length <= 1200 &&
        input.every(
          (t, i) => Number.isFinite(t) && t === times[i] && (i === 0 || t > input[i - 1]),
        ) &&
        data.length === width * times.length &&
        data.every(Number.isFinite),
      "Expected common finite keyframe times",
    );
    tracks.set(key, data);
  }
  check(
    times &&
      Object.keys(legs).every((key) =>
        tracks.has(doc.extensions.VRMC_vrm.humanoid.humanBones[key].node + ":rotation"),
      ),
    "Incomplete baked leg rotations",
  );
  return Array.from(times, (seconds, f) => {
    const world = [];
    for (const i of order) {
      const n = nodes[i],
        t = tracks.get(i + ":translation"),
        r = tracks.get(i + ":rotation");
      check(
        !n.matrix &&
          (!n.scale || (n.scale.length === 3 && n.scale.every((x) => Number.isFinite(x) && x > 0))),
        "Expected TRS nodes",
      );
      const pos = new Vector3().fromArray(t ?? n.translation ?? [0, 0, 0], t ? 3 * f : 0);
      const rotation = new Quaternion().fromArray(r ?? n.rotation ?? [0, 0, 0, 1], r ? 4 * f : 0);
      check(Math.abs(rotation.length() - 1) < 1e-4, "Invalid bone rotation");
      const local = new Matrix4().compose(pos, rotation, new Vector3(...(n.scale ?? [1, 1, 1])));
      if (parents.has(i)) local.premultiply(world[parents.get(i)]);
      check(
        local.elements.every((v) => Number.isFinite(v) && Math.abs(v) < 100),
        "Invalid transform",
      );
      world[i] = local;
    }
    const transforms = skin.joints.map((id, j) => {
      const v = world[id].clone().multiply(new Matrix4().fromArray(binds, 16 * j)).elements;
      check(
        v.every((x) => Number.isFinite(x) && Math.abs(x) < 100),
        "Invalid skin matrix",
      );
      return v;
    });
    const weights = tracks.get(doc.nodes.indexOf(body) + ":weights");
    const morph = [];
    if (weights)
      for (let i = 0; i < count; i++) {
        const value = weights[count * f + i];
        check(value >= 0 && value <= 1, "Expected normalized Body morph weight");
        if (value) morph.push([i, value]);
      }
    return { seconds, transforms, morph };
  });
}
const frames = motion === "-" ? bakedFrames() : normalizedFrames();
const rows = scoreSkirt(model, frames, piece || null, targetsFor).map((r, frame) => {
  check(
    Object.values(r).every((x) => Number.isFinite(x) && x >= 0),
    "Invalid surface result",
  );
  return { frame, seconds: frames[frame].seconds, ...r, warning: needsReview(r) };
});
const result = { limits, rows };
if (process.argv[6] === "preview" && rows.some((r) => r.warning)) {
  try {
    result.delta = corrective(model, piece, frames, body, stream, binds, three);
  } catch (error) {
    result.previewError = error.message;
  }
}
console.log(JSON.stringify(result));
