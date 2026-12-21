[RobustSkinWeightsTransferCode](https://github.com/rin-23/RobustSkinWeightsTransferCode/tree/a60263c17f38625b98a62bea09c91f61f7b865f0)
by Rinat Abdrashitov, MIT, original LICENSE retained. No weights.
Imported complete checkout excluding .git, compared recursively, archived
cpp_src, imgs, meshes and src/sphere_to_plane_transfer.py with original
paths in .local/runs/weight-study-01/removed. Restore from there or the pinned
checkout. The original README describes the full upstream distribution.
File hashes before pruning are in the batch upstream.sha256.

Only src/utils.py changed. For libigl 2.6.3 use barycentric_coordinates,
omit empty equality constraints, and accept the returned solution matrix
instead of a status pair. Nonfinite results are rejected. Clamp normal
dot products to the arccos domain to avoid roundoff. No change to objective.

- Original SHA256 24c5c4fadcdda353c28a4c7358995fc5e42110f2e54816f7fdea922a566f8dbd
- Adapted SHA256 64389458cb90bc0124a59d2a319556867dbe7ce1728af48a42713fd880db260d
