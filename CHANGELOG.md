# Changelog

## 0.5.0

- **Move manifest compatibility and runtime fields:** Move manifests now include `robots`
  (`["4", "4P", "4Q"]` by default, validated on build and publish), `abi` (automatically set to
  the installed SDK's `MPX_ABI_VERSION`), `timeout_ms` (watchdog milliseconds, `0` = unlimited,
  default `60000`) and `features` (capabilities auto-detected from `.wasm` host imports such as
  `display`, `network`, `audio`, `microphone`, `motion`, `servos`, `imu`, `filesystem` and `rl`).
- **Embedded Move metadata:** `mpx move build` and `mpx publish` embed Move metadata as an `"mpx"`
  custom section in the `.wasm` so the firmware skill registry and watchdog pick up `timeout_ms`
  and `abi` directly from the uploaded binary.
- **Move inspection:** new `mpx move inspect <wasm> [--json]` command reports detected features
  (with the triggering host functions), the minimum ABI implied by imports, and embedded metadata.

## 0.4.0

- **Move host ABI v10:** the C header, AssemblyScript declarations and WAT reference now match the
  firmware's v10 host table. New `mpx_rl_select`, `mpx_rl_start`, `mpx_rl_cmd`, `mpx_rl_stop` and
  `mpx_rl_status` imports let a Move skill select, start, command, stop and monitor an on-device RL
  policy. Policy teardown remains owned by the firmware.
- **Compatibility:** v10 is additive, so v9-built skills continue to run on v10 firmware. Skills
  importing v10 functions require v10 firmware; firmware on host ABI v9 should use SDK 0.3.4.
- **Release checks:** ABI resource tests keep the example C header synchronized and verify the v10
  imports in all three Move languages.

## 0.3.4

- **PyPI and GitHub Releases:** the Python distribution is now `mpx-sdk`, with versioned wheel and
  source archives published to PyPI and GitHub Releases by a tag-driven release workflow. The
  installed command remains `mpx`.
- **Legacy commands removed:** the development-only `mpx-cli` and `mpx-awa` commands, their
  compatibility dispatch and their legacy authentication-file migration have been removed.
- **Package metadata:** added project links and classifiers, modernized license metadata, and added
  a clean-wheel release smoke test covering command installation and bundled Move resources.

## 0.3.3

- **Storefront media:** `mpx publish` discovers optional `media/icon.*` and `media/banner.*` files,
  converts any Pillow-supported image to static WebP, and warns about low resolution or unexpected
  aspect ratios without resizing or cropping, with a `Proceed? (Y/n)` confirmation before upload.
  `--clear-icon` and `--clear-banner` remove managed
  artwork explicitly. New Move and Web scaffolds include `media/README.md`. Local uploads require
  store support for managed media.

## 0.3.2

- **External storefront artwork:** `icon_url` and `banner_url` support publicly hosted HTTPS WebP
  images (512 × 512 icons and 1600 × 900 banners), editable with `mpx update-manifest` using
  `--icon-url` and `--banner-url`.
- **Robot storage and RAM:** `mpx doctor --robot` and `mpx rl status` show how full the robot's storage is and
  how much RAM is left, with a warning when either runs low (firmware `GET /v1/system/health`; older firmware:
  the storage from `/v1/fs/info`). `mpx rl upload` checks for room before sending and says how much is free;
  the robot's own "storage full" refusal (HTTP 507) is shown as it is. `mpx rl log` warns when the robot could
  not keep the log or the file has fewer steps than the run logged.
- **Publishing format 2 policies:** `mpx rl manifest` and `mpx publish` accept the format `mpx rl export` makes
  by default (format 2, with the skill block) as well as format 1; they used to refuse it. A one-shot skill (a
  hop, a jump) gets `policy_kind: oneshot`, and the skill's title and summary become the listing's default title
  and readme.

## 0.3.1

- **RL publishing:** `mpx rl manifest <policy.mpxp>` generates marketplace metadata, and
  `mpx publish` validates and uploads `skill_type: RL` artifacts.

## 0.3.0

- **RL skills:** `mpx rl export | upload | status | use | run | stop | log`. Pack a walk policy
  trained with [mini_pupper_4_rl](https://github.com/mangdangroboticsclub/mini_pupper_4_rl) into
  a `.mpxp` file, upload it to the robot (firmware `POST /v1/policy/upload`) and run it there with
  a dead-man keepalive. Guide: [docs/rl/GUIDE.md](docs/rl/GUIDE.md).

- **No Docker needed for Move skills:** `pip install "mpx-sdk[local]"` adds zig (C) and wasmtime
  (WAT, validation, inspection). `mpx move build` uses them when Docker is missing or stopped.
- `mpx doctor`: checks the toolchains, Docker, numpy and (with `--robot`) the robot.
- `mpx move build` warns when a project's `include/mpx_host.h` differs from the bundled header.
- The robot's own error message is shown when it refuses a request, instead of `HTTP 409`.
- Documentation: a new README, plus `docs/INSTALL.md`, `docs/move/GUIDE.md`, `docs/rl/GUIDE.md`
  and `docs/PUBLISHING.md`.
