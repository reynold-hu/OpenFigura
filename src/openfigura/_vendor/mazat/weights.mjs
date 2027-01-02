// Mazat 1.4.1, Maravilla Labs LLC, MIT. See LICENSE and SOURCE.json.
export const clamp = (x, a, b) => Math.min(b, Math.max(a, x));
export const sat = (x) => clamp(x, 0, 1);
export const smooth = (a, b, x) => {
  const t = sat((x - a) / (b - a));
  return t * t * (3 - 2 * t);
};
function sharing(x, width, rate) {
  let u = Math.abs(x) / width;
  u *= 1 + rate * Math.min(0.9, u * u);
  return 0.5 + Math.sign(x) * 0.5 * (u < 0.8 ? u : 1 - 0.2 * Math.exp(-5 * (u - 0.8)));
}

function writeWeights(weights, ids, target, fade, j, w, a) {
  weights.clear();
  if (fade < 1)
    for (let n = a; n < a + 4; n++)
      if (w[n]) weights.set(j[n], (weights.get(j[n]) || 0) + w[n] * (1 - fade));
  for (let n = 0; n < target.length; n++)
    if (target[n]) weights.set(ids[n], (weights.get(ids[n]) || 0) + target[n] * fade);
  const best = [...weights].sort((a, b) => b[1] - a[1]).slice(0, 4);
  const sum = best.reduce((s, pair) => s + pair[1], 0);
  for (let n = 0; n < 4; n++) {
    j[a + n] = best[n]?.[0] ?? 0;
    w[a + n] = best[n] ? best[n][1] / sum : 0;
  }
}

export { writeWeights, sharing };
