# Where the policies come from

`policies/sku1` and `policies/sku2` are unchanged copies of the walker's exported policy folders
in [mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl)
(`mp4_rl/skills/walker/policies/`), commit `64021d2` (2026-11-24). They are Apache-2.0, © 2026 MangDang.
Each folder's calibration (`*_contract.json`) and joint limits (`*_joint_limits.json`) come from
[mini_pupper_4_sim](https://github.com/mangdangroboticsclub/mini_pupper_4_sim).

| File | Trained from | sha256 |
|---|---|---|
| `policies/sku2/policy.npz` | `checkpoints/sku2/walker/model_10793.pt` | `5f7f2d70864c377c87aef3ae7546ed9def5c7deac862e21b22644c6a083372dd` |
| `policies/sku1/policy.npz` | `checkpoints/sku1/walker/model_11792.pt` | `0168c007d4c7a6d56495d64725cecdbade39dd18c31929f65952094a6727a492` |

The hashes match mini_pupper_4_rl's `PROVENANCE.md`. The SKU1 walker exported from here is,
except for its name, byte for byte the policy built into the firmware as `sku1v2_recovery`.

To update them, copy the folders again from a newer mini_pupper_4_rl and update this table.
