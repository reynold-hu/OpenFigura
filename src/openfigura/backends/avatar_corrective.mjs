// Pose-space experiment. Only exported positions change, at sampled keys.
import { sharing, smooth, writeWeights } from "../_vendor/mazat/weights.mjs";

export function corrective(model, piece, frames, body, stream, binds, three) {
  const { Matrix4, Vector3, Quaternion } = three;
  const { doc } = model;
  const skin = doc.skins[body.skin];
  const mesh = doc.meshes[body.mesh];
  const bones = doc.extensions.VRMC_vrm.humanoid.humanBones;
  const names = ["hips", "leftUpperLeg", "rightUpperLeg", "leftLowerLeg", "rightLowerLeg"];
  const ids = names.map((name) => skin.joints.indexOf(bones[name]?.node));
  if (ids[0] < 0) ids[0] = skin.joints.findIndex((i) => doc.nodes[i].name === "J_Bip_C_Hips");
  if (
    ids.includes(-1) ||
    new Set(ids).size !== 5 ||
    mesh.primitives.some((p) => p.targets?.length) ||
    doc.nodes.filter((n) => n.mesh === body.mesh).length !== 1
  )
    throw Error("Expected one unmodified Mazat Body and five distinct leg/hip joints");
  const bind = (j) => new Matrix4().fromArray(binds, 16 * j).invert();
  const hip = new Vector3().setFromMatrixPosition(bind(ids[1]));
  const length = hip.y - new Vector3().setFromMatrixPosition(bind(ids[3])).y;
  if (!(hip.x > 0 && length > 0)) throw Error("Unsupported rest pose");
  const parts = [];
  for (const [pi, p] of mesh.primitives.entries()) {
    const f = doc.materials[p.material].extras?.mazatFabric;
    if (!f?.key?.startsWith(piece + ".")) continue;
    const a = p.attributes;
    const pos = stream(model, a.POSITION),
      w = stream(model, a.WEIGHTS_0),
      j = stream(model, a.JOINTS_0);
    if (!f.skirt && pos.length === 5035 * 3) continue;
    if (!(w instanceof Float32Array) || a.WEIGHTS_1 != null)
      throw Error("Expected four float influences");
    const vertices = [];
    for (const i of new Set(stream(model, p.indices))) {
      const point = new Vector3().fromArray(pos, 3 * i);
      const d = (hip.y - point.y) / length;
      const fade = smooth(-0.04, 0.21, d) * smooth(-0.65, 1.3, (point.z - hip.z) / hip.x);
      if (!fade) continue;
      const left = sharing(point.x / hip.x, 4.9, 0.2);
      const shin = 0.12 * smooth(0.15, 0.75, d);
      const leg = 0.26;
      const target = [
        1 - leg,
        leg * (1 - shin) * left,
        leg * (1 - shin) * (1 - left),
        leg * shin * left,
        leg * shin * (1 - left),
      ];
      const index = j.slice(4 * i, 4 * i + 4),
        weight = w.slice(4 * i, 4 * i + 4);
      const alt = index.slice(),
        desired = weight.slice();
      writeWeights(new Map(), ids, target, fade, alt, desired, 0);
      vertices.push({ i, point, index, weight, alt, desired });
    }
    if (vertices.length) parts.push({ pi, vertices });
  }
  const delta = [];
  const angle = (v) => (Math.atan2(v.z, -v.y) * 180) / Math.PI;
  for (const [frame, { transforms }] of frames.entries()) {
    // Remove common pelvis rotation before measuring thigh swing.
    const inverse = new Quaternion()
      .setFromRotationMatrix(new Matrix4().fromArray(transforms[ids[0]]))
      .invert();
    const thighs = [ids[1], ids[2]].map((j) =>
      new Quaternion()
        .setFromRotationMatrix(new Matrix4().fromArray(transforms[j]))
        .premultiply(inverse)
        .normalize(),
    );
    const flex = thighs.map((q) => angle(new Vector3(0, -1, 0).applyQuaternion(q)));
    const split = (thighs[0].angleTo(thighs[1]) * 180) / Math.PI;
    const mix =
      smooth(15, 45, Math.min(...flex)) *
      (1 - smooth(10, 50, split)) *
      (1 - smooth(70, 100, Math.max(...flex)));
    if (!mix) continue;
    if (delta.length >= 128) throw Error("Over 128 corrective keys");
    function skinMatrix(indices, weights) {
      const result = new Matrix4();
      for (let i = 0; i < 16; i++)
        result.elements[i] = weights.reduce((sum, w, k) => sum + w * transforms[indices[k]][i], 0);
      result.elements[15] = 1;
      return result;
    }
    const changes = [];
    for (const { pi, vertices } of parts) {
      for (const { i, point, index, weight, alt, desired } of vertices) {
        const j = index.slice(),
          w = weight.slice();
        writeWeights(new Map(), alt, desired, mix, j, w, 0);
        const original = skinMatrix(index, weight);
        if (Math.abs(original.determinant()) < 1e-5) throw Error("Singular skin transform");
        const shift = point
          .clone()
          .applyMatrix4(skinMatrix(j, w))
          .applyMatrix4(original.invert())
          .sub(point);
        // A flared hem can be farther from the pivot than the knee.
        // Bound by the diameter of the vertex orbit and check the inverse.
        const diameter = 2 * Math.max(length, point.distanceTo(hip));
        const restored = point.clone().add(shift).applyMatrix4(skinMatrix(index, weight));
        const residual = restored.distanceTo(point.clone().applyMatrix4(skinMatrix(j, w)));
        if (!(shift.length() < diameter && residual < 1e-6))
          throw Error("Invalid corrective displacement");
        if (shift.lengthSq() > 1e-16) changes.push([pi, i, ...shift.toArray()]);
      }
    }
    if (changes.length) delta.push({ frame, changes });
  }
  return delta;
}
