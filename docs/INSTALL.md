# Installing `mpx`

`mpx` is a Python package. **Docker is optional.** The SDK's Move and RL build/export tools install
with `pip`; [RL training](rl/TRAINING.md) has separate Linux and NVIDIA requirements.

## Contents

1. [Recommended: pip in a virtual environment](#recommended-pip-in-a-virtual-environment)
2. [What each extra installs](#what-each-extra-installs)
3. [Other ways to install](#other-ways-to-install)
4. [Docker (optional)](#docker-optional)
5. [Updating and uninstalling](#updating-and-uninstalling)
6. [Troubleshooting](#troubleshooting)

## Recommended: pip in a virtual environment

You need **Python 3.10 or newer**:
- Windows: [python.org](https://www.python.org/downloads/). Tick *Add python.exe to PATH*.
- macOS: `brew install python`.
- Linux: your distribution's `python3` and `python3-venv`.

### Windows (PowerShell)

```powershell
py -m venv $HOME\mpx-venv
& $HOME\mpx-venv\Scripts\Activate.ps1
pip install "mpx[all] @ https://github.com/mangdangroboticsclub/mini_pupper_4_sdk/archive/refs/heads/main.zip"
mpx doctor
```

If PowerShell refuses to run `Activate.ps1`, allow local scripts once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### macOS / Linux

```bash
python3 -m venv ~/mpx-venv
source ~/mpx-venv/bin/activate
pip install "mpx[all] @ https://github.com/mangdangroboticsclub/mini_pupper_4_sdk/archive/refs/heads/main.zip"
mpx doctor
```

The install link is a zip of the repository, so you don't need git. Activate the environment in
each new terminal (`Activate.ps1` / `source …/activate`), or add its `Scripts` (Windows) or `bin`
(macOS, Linux) folder to your PATH.

`mpx doctor` should end with **All set.**:

```
Move skills (C / WAT / TS → .wasm)
  ⚠️  Docker                     not installed (optional)
  ✅ C compiler                 zig, from the ziglang package
  ✅ WAT compiler               python wasmtime
  ⚠️  TypeScript (asc)           optional → npm install -g assemblyscript
RL skills
  ✅ numpy (mpx rl export)      installed
...
All set.
```

> **Never `pip install mpx` without the link.** The name `mpx` on PyPI belongs to an unrelated
> package.

## What each extra installs

| Extra | Packages | Gives you |
|---|---|---|
| *(none)* | `Pillow` | the store, WebP artwork conversion, robot upload/run, and builds through Docker |
| `local` | `ziglang`, `wasmtime` | `mpx move build` for C and WAT **without Docker** |
| `rl` | `numpy` | `mpx rl export` |
| `all` | all of the above | recommended |

How the build picks a toolchain:

1. **Docker**, if it is installed *and running*: the pinned toolchain image (the same compiler
   on every machine).
2. **Local** otherwise, or always with `--local`:

   | Source | Toolchain, in order of preference |
   |---|---|
   | C | `WASI_CC` / WASI SDK clang → **zig** (`mpx[local]`) → system clang |
   | WAT | `wat2wasm` (WABT) → **wasmtime** (`mpx[local]`) |
   | TS | `asc` (`npm install -g assemblyscript`, needs Node.js) |

`mpx move build --show-toolchains` lists what was found. The zig build uses the same link
settings as the Docker image: no entry point, `on_start` exported, host functions imported from
`env`, and a 64 KB stack.

## Other ways to install

**From a clone (for developing `mpx` itself):**

```bash
git clone https://github.com/mangdangroboticsclub/mini_pupper_4_sdk.git
cd mini_pupper_4_sdk
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\Activate.ps1
pip install -e ".[all]"
python -m unittest discover -s tests
```

**With pipx** (one global `mpx` command, isolated):

```bash
pipx install "mpx[all] @ git+https://github.com/mangdangroboticsclub/mini_pupper_4_sdk.git"
```

**With git instead of the zip:** replace the link with
`git+https://github.com/mangdangroboticsclub/mini_pupper_4_sdk.git` (needs git).

## Docker (optional)

Install Docker Desktop (Windows, macOS) or Docker Engine (Linux). With Docker running:

- `mpx move build` uses the pinned toolchain image (pulled on first use), and it can build
  TypeScript with no Node.js;
- `mpx web up` starts the local AWA worker and storage emulator for testing Web skills.

If Docker is installed but stopped, `mpx move build` says so and builds locally.

## Updating and uninstalling

```bash
pip install --upgrade --force-reinstall "mpx[all] @ https://github.com/mangdangroboticsclub/mini_pupper_4_sdk/archive/refs/heads/main.zip"
mpx --version
```

After an update, rebuild your Move skills: the SDK header ships with `mpx`
([why](move/ROBOT.md#host-abi-compatibility)).

To uninstall, delete the virtual environment folder (`mpx-venv`). This removes only the Python
environment. Delete `~/.mpx-token` and `~/.mpx-state.json` as well if you want to remove your login
token and SDK state. Docker resources and separately installed tools are not removed.

## Troubleshooting

| Problem | Fix |
|---|---|
| `mpx: command not found` / not recognized | activate the virtual environment, or open a new terminal after installing |
| `error: externally-managed-environment` | you are installing into the system Python: use a virtual environment as above |
| `No C compiler for WebAssembly found` | `pip install "mpx[local]"` in the same environment |
| zig is slow the first time | it builds its runtime once, then caches it (seconds afterwards) |
| behind a proxy | `pip` reads `HTTPS_PROXY` |
