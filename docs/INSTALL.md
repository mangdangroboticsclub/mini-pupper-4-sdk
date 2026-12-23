# Installing `mpx`

`mpx` is the command installed by the **`mpx-sdk`** Python distribution. **Docker is optional.** The
SDK's Move and RL build/export tools install with `pip`; [RL training](rl/TRAINING.md) has separate
Linux and NVIDIA requirements.

## Contents

1. [Recommended: pip in a virtual environment](#recommended-pip-in-a-virtual-environment)
2. [Isolated command with pipx](#isolated-command-with-pipx)
3. [Install an exact version or GitHub Release](#install-an-exact-version-or-github-release)
4. [What each extra installs](#what-each-extra-installs)
5. [Install from source for SDK development](#install-from-source-for-sdk-development)
6. [Docker (optional)](#docker-optional)
7. [Updating and uninstalling](#updating-and-uninstalling)
8. [Troubleshooting](#troubleshooting)

## Recommended: pip in a virtual environment

You need **Python 3.10 or newer**:
- Windows: [python.org](https://www.python.org/downloads/). Tick *Add python.exe to PATH*.
- macOS: `brew install python`.
- Linux: your distribution's `python3` and `python3-venv`.

### Windows (PowerShell)

```powershell
py -m venv $HOME\mpx-venv
& $HOME\mpx-venv\Scripts\Activate.ps1
python -m pip install "mpx-sdk[all]"
mpx doctor
```

If PowerShell refuses to run `Activate.ps1`, allow local scripts once:
`Set-ExecutionPolicy -Scope CurrentUser RemoteSigned`.

### macOS / Linux

```bash
python3 -m venv ~/mpx-venv
source ~/mpx-venv/bin/activate
python -m pip install "mpx-sdk[all]"
mpx doctor
```

Activate the environment in each new terminal (`Activate.ps1` / `source …/activate`), or add its
`Scripts` (Windows) or `bin` (macOS, Linux) folder to your PATH.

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

> The PyPI distribution is `mpx-sdk`. The unrelated `mpx` package on PyPI is not this SDK.

## Isolated command with pipx

[pipx](https://pipx.pypa.io/) installs one global `mpx` command in an isolated Python environment:

```bash
pipx install "mpx-sdk[all]"
mpx doctor
```

This is convenient when you do not want to activate a virtual environment in each terminal.

## Install an exact version or GitHub Release

PyPI retains published versions, so you can select the SDK you used before:

```bash
python -m pip install --upgrade --force-reinstall "mpx-sdk[all]==0.4.0"
```

With pipx:

```bash
pipx install --force "mpx-sdk[all]==0.4.0"
```

Every tagged release also publishes the same wheel and source archive to
[GitHub Releases](https://github.com/mangdangroboticsclub/mpx-sdk/releases). Install the 0.4.0 wheel
directly with:

```bash
python -m pip install "mpx-sdk[all] @ https://github.com/mangdangroboticsclub/mpx-sdk/releases/download/v0.4.0/mpx_sdk-0.4.0-py3-none-any.whl"
```

The wheel filename uses `mpx_sdk`; the distribution and requirement name uses `mpx-sdk`.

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
   | C | `WASI_CC` / WASI SDK clang → **zig** (`mpx-sdk[local]`) → system clang |
   | WAT | `wat2wasm` (WABT) → **wasmtime** (`mpx-sdk[local]`) |
   | TS | `asc` (`npm install -g assemblyscript`, needs Node.js) |

`mpx move build --show-toolchains` lists what was found. The zig build uses the same link
settings as the Docker image: no entry point, `on_start` exported, host functions imported from
`env`, and a 64 KB stack.

## Install from source for SDK development

```bash
git clone https://github.com/mangdangroboticsclub/mpx-sdk.git
cd mpx-sdk
python3 -m venv .venv && source .venv/bin/activate     # Windows: .venv\Scripts\Activate.ps1
python -m pip install -e ".[all]"
python -m unittest discover -s tests
```

## Docker (optional)

Install Docker Desktop (Windows, macOS) or Docker Engine (Linux). When it is running:

- `mpx move build` uses the pinned toolchain image (pulled on first use), and it can build
  TypeScript with no Node.js;
- `mpx web up` starts the local AWA worker and storage emulator for testing Web skills.

If Docker is installed but stopped, `mpx move build` says so and builds locally.

## Updating and uninstalling

```bash
python -m pip install --upgrade "mpx-sdk[all]"
mpx --version
```

With pipx, use `pipx upgrade mpx-sdk`. To install or return to a specific version, use the exact
version commands above. After an update, rebuild your Move skills: the SDK header ships with `mpx`
([why](move/ROBOT.md#host-abi-compatibility)).

If you installed the development distribution under its former `mpx` name, use a fresh virtual
environment or pipx environment when moving to `mpx-sdk`; pip treats them as different
distributions.

To uninstall from a virtual environment, run `python -m pip uninstall mpx-sdk`, or delete the
virtual environment folder. With pipx, use `pipx uninstall mpx-sdk`. This removes only the Python
environment. Delete `~/.mpx-token` and `~/.mpx-state.json` as well if you want to remove your login
token and SDK state. Docker resources and separately installed tools are not removed.

## Troubleshooting

| Problem | Fix |
|---|---|
| `mpx: command not found` / not recognized | activate the virtual environment, run `pipx ensurepath`, or open a new terminal after installing |
| `error: externally-managed-environment` | you are installing into the system Python: use a virtual environment or pipx |
| `No C compiler for WebAssembly found` | `python -m pip install "mpx-sdk[local]"` in the same environment |
| zig is slow the first time | it builds its runtime once, then caches it (seconds afterwards) |
| behind a proxy | `pip` reads `HTTPS_PROXY` |
