// Extracted from Mazat 1.4.1, Maravilla Labs LLC, MIT. See LICENSE and SOURCE.json.
// The caller supplies the two local packages. No authoring assets are loaded.
export function createScorer(three, png, validatePart) {
  const { Matrix4, Quaternion, Vector3, Ray, Triangle, Vector2, Box3 } = three;
  const { convertIndexedToRgb, decode } = png;
  function stream(model, index) {
    const a = model.doc.accessors[index],
      v = model.doc.bufferViews[a.bufferView];
    const ctor = {
      5126: Float32Array,
      5125: Uint32Array,
      5123: Uint16Array,
      5121: Uint8Array,
    }[a.componentType];
    if (
      !ctor ||
      a.sparse ||
      v.byteStride ||
      !Number.isSafeInteger(a.byteOffset ?? 0) ||
      (a.byteOffset ?? 0) < 0
    )
      throw Error("This model needs dense Studio vertex buffers for shape editing.");
    const width = { VEC2: 2, VEC3: 3, VEC4: 4, SCALAR: 1 }[a.type];
    const length = a.count * width * ctor.BYTES_PER_ELEMENT;
    if (!Number.isSafeInteger(length) || length <= 0 || (a.byteOffset ?? 0) + length > v.byteLength)
      throw Error("Invalid attribute length");
    return new ctor(
      model.binary.buffer,
      model.binary.byteOffset + (v.byteOffset || 0) + (a.byteOffset || 0),
      a.count * { VEC2: 2, VEC3: 3, VEC4: 4, SCALAR: 1 }[a.type],
    );
  }

  function bindMatrices(model, skin) {
    const a = model.doc.accessors[skin.inverseBindMatrices],
      v = model.doc.bufferViews[a.bufferView];
    return new Float32Array(
      model.binary.buffer,
      model.binary.byteOffset + (v.byteOffset || 0) + (a.byteOffset || 0),
      16 * a.count,
    );
  }

  function imageAt(model, i) {
    const { doc, binary } = model;
    const texture = doc.materials[i].pbrMetallicRoughness?.baseColorTexture;
    if (!texture) return;
    const image = doc.images[doc.textures[texture.index].source];
    const view = doc.bufferViews[image.bufferView];
    if (!view || image.mimeType !== "image/png") return;
    const start = view.byteOffset || 0;
    return binary.subarray(start, start + view.byteLength);
  }

  function matrices({ joints, binds, rolls = [], arms, ancestors }, rotations) {
    const result = [];
    const identity = new Matrix4();
    const chains = [
      ["spine", "chest", "upperChest"],
      ["leftUpperLeg", "leftLowerLeg"],
      ["rightUpperLeg", "rightLowerLeg"],
    ];
    if (arms) {
      chains.push([...chains[0], "neck", "head"]);
      for (const side of ["left", "right"])
        chains.push([
          ...chains[0],
          side + "Shoulder",
          side + "UpperArm",
          side + "LowerArm",
          side + "Hand",
        ]);
    }
    for (const chain of chains) {
      let parent = identity;
      for (const name of chain) {
        const k = joints[name];
        if (!(k >= 0)) continue;
        const pivot = new Vector3().setFromMatrixPosition(
          new Matrix4().fromArray(binds, 16 * k).invert(),
        );
        parent = parent
          .clone()
          .multiply(new Matrix4().makeTranslation(pivot))
          .multiply(new Matrix4().makeRotationFromQuaternion(rotations[name] ?? new Quaternion()))
          .multiply(new Matrix4().makeTranslation(pivot.negate()));
        result[k] = parent.elements;
      }
    }
    for (const { k, name, weight } of rolls) {
      const q = rotations[name];
      if (!q) continue;
      const pivot = new Vector3().setFromMatrixPosition(
        new Matrix4().fromArray(binds, 16 * k).invert(),
      );
      const twist = new Quaternion(q.x, 0, 0, q.w).normalize();
      result[k] = new Matrix4()
        .makeTranslation(pivot)
        .multiply(new Matrix4().makeRotationFromQuaternion(new Quaternion().slerp(twist, weight)))
        .multiply(new Matrix4().makeTranslation(pivot.negate())).elements;
    }
    // Joint weights can refer to helpers with no animation track, especially
    // on the chest. They inherit the parent transform in a real glTF player.
    if (arms)
      ancestors.forEach((path, k) => {
        if (result[k]) return;
        const parent = path.find((index) => result[index]);
        if (parent !== undefined) result[k] = result[parent];
      });
    return result;
  }

  function opacity(part) {
    if (!part.png) return () => true;
    if (
      part.png.length < 24 ||
      new DataView(part.png.buffer, part.png.byteOffset).getUint32(16) *
        new DataView(part.png.buffer, part.png.byteOffset).getUint32(20) >
        16777216
    )
      throw Error("Invalid PNG dimensions");
    const image = decode(part.png);
    const { width, height } = image;
    const data = image.palette ? convertIndexedToRgb(image) : image.data;
    const stride = data.length / (width * height);
    if (stride !== 2 && stride !== 4) return () => true;
    return (u, v) => {
      const x = Math.min(width - 1, Math.max(0, Math.floor(u * width)));
      const y = Math.min(height - 1, Math.max(0, Math.floor(v * height)));
      return data[(y * width + x + 1) * stride - 1] >= 255 * part.cutoff;
    };
  }

  // Intersect the two skinned triangle surfaces in 3D. A knee in front of
  // a shirt can be simple occlusion, so a depth comparison alone is misleading.
  function surface(part, { include }) {
    const { pos, tri, uv, indices, weights } = part;
    const visible = opacity(part);
    const vertices = new Map();
    const faces = [];
    function vertex(i) {
      if (!vertices.has(i))
        vertices.set(i, {
          rest: new Vector3().fromArray(pos, 3 * i),
          point: new Vector3(),
          tex: new Vector2().fromArray(uv, 2 * i),
        });
      return vertices.get(i);
    }
    for (let i = 0; i < tri.length; i += 3) {
      const ids = [tri[i], tri[i + 1], tri[i + 2]];
      if (!include(ids, pos)) continue;
      const corners = ids.map(vertex);
      faces.push({
        ids,
        slot: part.slot,
        rest: corners.map((c) => c.rest),
        points: corners.map((c) => c.point),
        tex: corners.map((c) => c.tex),
        visible,
        box: new Box3(),
      });
    }
    const tempSource = new Vector3(),
      temp = new Vector3(),
      m = new Matrix4();
    return (bones, morph) => {
      for (const [i, { rest, point }] of vertices) {
        const source = morph && part.targets?.length ? tempSource.copy(rest) : rest;
        if (source !== rest) {
          for (const [index, weight] of morph) {
            const target = part.targets[index];
            if (target) source.addScaledVector(temp.fromArray(target, i * 3), weight);
          }
        }
        point.copy(source);
        for (let k = i * 4; k < i * 4 + 4; k++) {
          const matrix = bones[indices[k]];
          if (!matrix || !weights[k]) continue;
          temp.copy(source).applyMatrix4(m.fromArray(matrix)).sub(source);
          point.addScaledVector(temp, weights[k]);
        }
      }
      for (const face of faces) face.box.setFromPoints(face.points);
      return faces;
    };
  }

  const ray = new Ray(),
    first = new Vector3(),
    hit = new Vector3();
  const sample = new Vector3(),
    uv = new Vector2();
  function opaque(face) {
    Triangle.getInterpolation(sample, ...face.points, ...face.tex, uv);
    return face.visible(uv.x, uv.y);
  }

  function intersection(a, b, record) {
    let found = false;
    for (const face of [a, b]) {
      const p = face.points;
      const q = face === a ? b.points : a.points;
      for (let i = 0; i < 3; i++) {
        ray.origin.copy(p[i]);
        ray.direction.subVectors(p[(i + 1) % 3], p[i]);
        if (
          !ray.intersectTriangle(...q, false, hit) ||
          hit.distanceToSquared(ray.origin) > ray.direction.lengthSq()
        )
          continue;
        if (!found) {
          first.copy(hit);
          found = true;
          continue;
        }
        const length = hit.distanceTo(first);
        if (length < 1e-6) continue;
        // Clip the segment against both alpha masks, including open shirts.
        const n = Math.ceil(length / 0.003);
        let count = 0;
        for (let k = 0; k < n; k++) {
          sample.lerpVectors(first, hit, (k + 0.5) / n);
          if (opaque(a) && opaque(b)) {
            count++;
            if (record && b.slot === "Skin") {
              // A sleeve crossing the opposite side of the chest isn't
              // local shirt clearance. Compare the two points at rest.
              const pa = Triangle.getInterpolation(sample, ...a.points, ...a.rest, new Vector3());
              const pb = Triangle.getInterpolation(sample, ...b.points, ...b.rest, new Vector3());
              if (pa && pb) record(uv.x, uv.y, pa.distanceTo(pb));
            }
          }
        }
        return (length * count) / n;
      }
    }
    return 0;
  }

  // Measure only the opaque part of each surface intersection, in mm.
  function contactLength(upper, lower, record) {
    const bins = new Map();
    const band = (x) => Math.floor(x * 35);
    for (const b of lower)
      for (let i = band(b.box.min.x); i <= band(b.box.max.x); i++) {
        if (!bins.has(i)) bins.set(i, []);
        bins.get(i).push(b);
      }
    let length = 0;
    for (const a of upper) {
      const start = band(a.box.min.x);
      for (let i = start; i <= band(a.box.max.x); i++) {
        for (const b of bins.get(i) ?? [])
          if ((i === start || i === band(b.box.min.x)) && a.box.intersectsBox(b.box))
            length += intersection(a, b, record);
      }
    }
    return Math.round(length * 1000);
  }

  const limits = { flipped: 1, crushed: 15, contact: 5 };

  function needsReview(score) {
    return Object.entries(limits).some(([metric, limit]) => score[metric] > limit);
  }

  const vec = () => new Vector3();
  const edge = vec(),
    normal = vec();
  function area([a, b, c]) {
    return normal.subVectors(b, a).cross(edge.subVectors(c, a));
  }

  // Use the actual exported vertex and skin buffers. Never evaluate VRM
  // constraints, spring simulation or an editor-only fabric correction.
  function skirtRig(model) {
    const d = model.doc;
    const body = d.nodes.find((n) => n.name === "Body" && n.mesh != null);
    const skin = d.skins[body.skin];
    const humanoid = d.extensions.VRMC_vrm.humanoid.humanBones;
    const joints = Object.fromEntries(
      Object.entries(humanoid).map(([name, b]) => [name, skin.joints.indexOf(b.node)]),
    );
    const binds = bindMatrices(model, skin);
    const pivot = (k) =>
      vec().setFromMatrixPosition(new Matrix4().fromArray(binds, 16 * joints[k]).invert());
    const hip = pivot("leftUpperLeg"),
      knee = pivot("leftLowerLeg");
    const parents = [];
    d.nodes.forEach((n, i) => n.children?.forEach((child) => (parents[child] = i)));
    const ancestors = skin.joints.map((id) => {
      const chain = [];
      let hops = 0;
      for (let i = parents[id]; i != null; i = parents[i]) {
        if (++hops > d.nodes.length) throw Error("Cyclic joint hierarchy");
        const k = skin.joints.indexOf(i);
        if (k >= 0) chain.push(k);
      }
      return chain;
    });
    return {
      model,
      parts: d.meshes[body.mesh].primitives,
      hip,
      knee,
      binds,
      joints,
      ancestors,
      arms: true,
      skin,
    };
  }

  function geometry(model, q) {
    const a = q.attributes;
    return {
      pos: stream(model, a.POSITION),
      tri: stream(model, q.indices),
      uv: stream(model, a.TEXCOORD_0),
      weights: stream(model, a.WEIGHTS_0),
      indices: stream(model, a.JOINTS_0),
      png: imageAt(model, q.material),
      cutoff: model.doc.materials[q.material].alphaCutoff ?? 0.45,
    };
  }

  function visible({ tex: [a, b, c], visible }) {
    return visible((a.x + b.x + c.x) / 3, (a.y + b.y + c.y) / 3);
  }

  // Compare the triangle's oriented area with a locally rigid copy of the
  // same triangle. A skirt lifting with the knee is not a fold. Projecting
  // against the bind normal alone would classify a seated panel as collapsed.
  function panels(pose, part, hip, knee) {
    const result = [];
    const h = hip.y - knee.y;
    const centre = vec();
    for (const face of pose([])) {
      centre.setScalar(0);
      for (const p of face.rest) centre.addScaledVector(p, 1 / 3);
      if (
        centre.y < knee.y - 0.13 * h ||
        centre.y > hip.y + 0.14 * h ||
        Math.abs(centre.x) > 1.2 * hip.x ||
        Math.abs(centre.z) < 0.58 * hip.x ||
        !visible(face)
      )
        continue;
      const n = area(face.rest).clone(),
        size = n.length();
      if (size < 1e-8 || Math.abs(n.z) < 0.45 * size) continue;
      const weights = new Map();
      for (const id of face.ids)
        for (let i = 4 * id; i < 4 * id + 4; i++) {
          if (!part.weights[i]) continue;
          const j = part.indices[i];
          weights.set(j, (weights.get(j) || 0) + part.weights[i] / 3);
        }
      result.push({ face, n: n.normalize(), size, weights: [...weights] });
    }
    return result;
  }

  function strain(panels, bones) {
    const m = new Matrix4(),
      forward = vec(),
      dir = vec();
    let total = 0,
      flipped = 0,
      crushed = 0;
    for (const { face, n, size, weights } of panels) {
      forward.setScalar(0);
      for (const [joint, w] of weights) {
        dir.copy(n);
        if (bones[joint]) dir.transformDirection(m.fromArray(bones[joint]));
        forward.addScaledVector(dir, w);
      }
      const ratio = area(face.points).dot(forward.normalize()) / size;
      if (!Number.isFinite(ratio)) throw Error("Non-finite deformation");
      total += size;
      if (ratio < 0) flipped += size;
      if (ratio < 0.35) crushed += size;
    }
    const percent = (x) => Math.round((1000 * x) / total) / 10;
    return { flipped: percent(flipped), crushed: percent(crushed) };
  }

  function scoreSkirt(modelInput, frames, id, targetsFor) {
    const rig = skirtRig(modelInput);
    const { hip, knee, parts, model, skin } = rig;
    const cloth = [],
      body = [],
      measured = [];
    for (const q of parts) {
      const m = model.doc.materials[q.material],
        f = m.extras?.mazatFabric;
      const bare = /_Body_\d+_SKIN/.test(m.name);
      if (!bare && !(id ? f?.key?.startsWith(id + ".") : f?.skirt)) continue;
      const part = geometry(model, q);
      validatePart(part, skin.joints.length);
      part.targets = targetsFor(q, part.pos.length);
      if (!bare && !f?.skirt && part.pos.length === 5035 * 3) continue;
      const pose = surface(part, {
        include: (ids, pos) =>
          ids.some(
            (i) =>
              pos[i * 3 + 1] < hip.y + hip.x * 0.86 &&
              pos[i * 3 + 1] > knee.y * 0.4 &&
              (!bare || Math.abs(pos[i * 3]) < hip.x * 3),
          ),
      });
      if (bare) {
        body.push(pose);
        continue;
      }
      for (const i of new Set(part.tri)) {
        let sum = 0;
        for (let a = 4 * i; a < 4 * i + 4; a++) {
          if (part.indices[a] >= skin.joints.length || !(part.weights[a] >= 0))
            throw Error("Invalid skirt skin");
          sum += part.weights[a];
        }
        if (Math.abs(1 - sum) > 0.0001) throw Error("Non-unit weights " + sum);
      }
      cloth.push(pose);
      measured.push(...panels(pose, part, hip, knee));
    }
    if (!measured.length || !body.some((apply) => apply([]).length))
      throw Error("No visible skirt panels or skin");
    return frames.map(({ rotations, transforms, morph }) => {
      const bones = transforms ?? matrices(rig, rotations);
      const faces = cloth.flatMap((apply) => apply(bones, morph));
      const skinFaces = body.flatMap((apply) => apply(bones, morph));
      return { ...strain(measured, bones), contact: contactLength(faces, skinFaces) };
    });
  }

  return { scoreSkirt, limits, needsReview, stream, bindMatrices };
}
