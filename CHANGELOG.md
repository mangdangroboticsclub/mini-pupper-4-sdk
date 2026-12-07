# Changelog

## Unreleased

- **Storefront media:** `mpx publish` discovers optional `media/icon.*` and `media/banner.*` files,
  converts any Pillow-supported image to static WebP, and warns about low resolution or unexpected
  aspect ratios without resizing or cropping, with a `Proceed? (Y/n)` confirmation before upload.
  `--clear-icon` and `--clear-banner` remove managed
  artwork explicitly. New Move and Web scaffolds include `media/README.md`. The gateway's managed
  media handler is required before local uploads can be served from the CDN.
- **Robot storage and RAM:** `mpx doctor --robot` and `mpx rl status` show how full the robot's storage is and
  how much RAM is left, with a warning when either runs low (firmware `GET /v1/system/health`; older firmware:
  the storage from `/v1/fs/info`). `mpx rl upload` checks for room before sending and says how much is free;
  the robot's own "storage full" refusal (HTTP 507) is shown as it is. `mpx rl log` warns when the robot could
  not keep the log or the file has fewer steps than the run logged.
- **Publishing format 2 policies:** `mpx rl manifest` and `mpx publish` accept the format `mpx rl export` makes
  by default (format 2, with the skill block) as well as format 1; they used to refuse it. A one-shot skill (a
  hop, a jump) gets `policy_kind: oneshot`, and the skill's title and summary become the listing's default title
  and readme. Server rules: [docs/RL_PUBLISHING_BACKEND.md](docs/RL_PUBLISHING_BACKEND.md) (checks 4 and 8).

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
