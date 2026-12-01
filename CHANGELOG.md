# Changelog

## 0.3.1

- **RL publishing:** `mpx rl manifest <policy.mpxp>` generates marketplace metadata, and
  `mpx publish` validates and uploads `skill_type: RL` artifacts. Server contract:
  [docs/RL_PUBLISHING_BACKEND.md](docs/RL_PUBLISHING_BACKEND.md).

## 0.3.0

- **RL skills:** `mpx rl export | upload | status | use | run | stop | log`. Pack a walk policy
  trained with [mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl) into
  a `.mpxp` file, upload it to the robot (firmware `POST /v1/policy/upload`) and run it there with
  a dead-man keepalive. Guide: [docs/RL_SKILLS.md](docs/RL_SKILLS.md).

- **No Docker needed for Move skills:** `pip install "mpx[local]"` adds zig (C) and wasmtime
  (WAT, validation, inspection). `mpx move build` uses them when Docker is missing or stopped.
- `mpx doctor`: checks the toolchains, Docker, numpy and (with `--robot`) the robot.
- `mpx move build` warns when a project's `include/mpx_host.h` differs from the bundled header.
- The robot's own error message is shown when it refuses a request, instead of `HTTP 409`.
- Documentation: a new README, plus `docs/INSTALL.md`, `docs/MOVE_SKILLS.md`, `docs/RL_SKILLS.md`
  and `docs/PUBLISHING.md`.
