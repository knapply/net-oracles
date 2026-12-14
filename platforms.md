---
title: Platforms
layout: default
nav_order: 12
---

{% raw %}

# Platforms: the tools on Linux, macOS and Windows

The reference outputs of this repository are written on Linux. The same oracle scripts, with the same pinned tool versions, are also run on macOS and Windows, and every output is compared with the Linux one. Where a tool answers differently on another platform, or cannot be installed there, that is recorded as data: [`harness/platforms/`](https://github.com/knapply/net-oracles/tree/main/harness/platforms). The measuring runner (`runner/`) is checked on the three platforms too.

## What runs

The `platforms` workflow (`.github/workflows/platforms.yml`) runs on GitHub-hosted runners: `ubuntu-latest`, `macos-latest` and `windows-latest`. It runs on demand, and on every push to `main` that changes `runner/`, `scripts/`, `harness/platforms/` or the workflow.

- **runner**, on each platform: the runner's selftest (every planted fault at its exact outcome), its unit tests, the known-answer catalog against its generator, the example candidate on the known answers, and `verify` of the example candidate on the reference pack it pins.
- **oracles**, on each platform, one job per set of scripts: `base` (the scripts of the main interpreter: NetworkX, NumPy, SciPy and exact arithmetic), `envs` (each tool in its own Python environment), `graph-tool`, `system` (native tools: Boost, nauty, Octave, the JVM tools) and `r`. Every script of the oracle workflow runs, with `--all`, on the pinned small inputs (`harness/fixtures`); the sized tier is not run.

Tools are installed from the oracle workflow's locks: the main interpreter from `harness/tools/locks/main.txt`, each Python environment from `harness/oracles/envs/`, R and its packages from the dated CRAN snapshot of `harness/tools/locks/r.txt`. Where a lock exists for Linux only (the explicit conda lock of graph-tool), the other platforms install the locked versions of graph-tool and Python from conda-forge, and the job's log says so. The native tools' private prefix (`harness/tools/oracle_env.sh`) uses the conda-forge build of each tool for the platform.

An install that fails does not stop the job: it is recorded with its log, and every script of the set still runs. A script whose tool is missing exits as skipped, and is recorded as **unavailable** on that platform, with the reason (the script's own message and the end of the install log). Nothing is dropped silently.

Text files are read and written as UTF-8 on every platform (`PYTHONUTF8=1`), and the checkout keeps the committed line endings (`core.autocrlf false`).

## How outputs are compared

`scripts/platforms.py collect` runs in each job after the scripts. It compares every reference output a script rewrote with the committed (Linux) file by the rules of the oracle workflow (`classify` in `scripts/oracle_jobs.py`): byte for byte; else every number within the tolerance of its manifest entry, doubled (the tolerance bounds each run's distance from the reference value, so two runs can be twice as far apart), and never tighter than 1e-9, with every other cell equal; `compare: sets` and `sorted` ignore row order, `partition` ignores group labels, `ge` and `le` entries are bounds; an input that the manifest names as one where the oracle's answer is not unique is a documented input. No tolerance is added or loosened for platforms. Beside the outcome it measures the largest absolute and relative difference over the numbers compared.

The Linux jobs of the same run are the control: a script that does not run on Linux in that run is not compared on the other platforms (it is named in the job summary). The oracle workflow is what checks Linux against the committed outputs.

## The data

`harness/platforms/differences.tsv` has one row per output whose outcome on a platform is a strict kind (`differs`, `new`, `removed`, `version`), and one per script that could not run there (`unavailable`, `fails`). Tab-separated, with a header, sorted by its first five columns:

| Column | Meaning |
|---|---|
| `platform` | `linux`, `macos` or `windows` |
| `tool` | the oracle directory of the output (`harness/golden/TOOL/...`), or `script:NAME` for a script that could not run |
| `measure` | the manifest entry of the output (its file name), `VERSION` for the tool version, `*` for a script |
| `input` | the fixture, `*` for a script or a version |
| `kind` | the outcome (below) |
| `max_abs`, `max_rel` | the largest absolute and relative difference over the numbers compared (three significant digits; empty where no numbers line up; `inf` where one side is infinite or NaN and the other not) |
| `detail` | what else differs (row counts, non-numeric cells), the version change, or why a script could not run |

Kinds, counted per platform and tool in `summary.tsv`: `identical` (byte for byte), `equal_values` (every number equal, only the bytes differ, such as line endings or the formatting of a number), `within_tolerance` (every number within the tolerance), `bound` (a one-sided heuristic entry), `documented_input`, `differs`, `new`, `removed`, `version` (the tool reports another version on that platform), `unavailable` (the script was skipped: its tool is not installed there) and `fails` (the script ran and failed).

Outputs of the other kinds are counted in `summary.tsv`, not listed: which outputs differ from the reference in their last bits, and by how much, changes from run to run even on Linux (iterative and threaded solvers), so a list of them would not be reproducible; the counts can move by a few between runs for the same reason. The `linux` rows are the Linux job of the same run against the committed outputs: drift of the tools since the outputs were written, not a platform difference, and the reference for reading the other two.

Neither file holds a time or a run id: a run that finds the same differences regenerates the same rows of `differences.tsv`. Rows are keyed by fixture id (the `input` column, the name of the network in `harness/fixtures`), never by a file path or a host: the details have every absolute path of the machine that ran the job cut to its last component. The data keeps to its own folder, so it can be read per network wherever the fixtures are published.

## What differs

Recorded from the run of the platforms workflow on the pinned small inputs; `differences.tsv` has the rows.

- **macOS**: every script runs. Numbers stay within the tolerances; the strict rows are the JVM tools: conda-forge resolves another OpenJDK on macOS (21 against 25 on Linux), so the Gephi and JGraphT versions differ, and Gephi's Louvain quality writes no output for one fixture (`two_triangles_isolate`) and records seven errors in its `ERRORS.tsv`. Two outputs that differed on macOS have no unique value, and the manifest says so for that oracle and input (`undefined_on`, with the reason), so they are counted as documented inputs: igraph's `walktrap_merges` on `les_miserables` (in exact arithmetic 24 of its 76 merges have several pairs at the smallest delta sigma, twin vertices at 0, so floating-point rounding picks the pair) and NetworkX's `nx_edge_current_flow_partition` on `cycle7_dir` (the 7-cycle's edges tie exactly in current-flow betweenness, and the two middle edges of the path left after the first removal tie again; the computed values differ in the last bit, so the platform's linear algebra picks the edge).
- **Windows**, unavailable: graph-tool (conda-forge has no Windows build), nauty through pynauty (its wheel does not build), Octave (no Windows build: the BCT oracle), and the Boost oracles (they compile with `g++`; the Windows compiler package of conda-forge is MSVC).
- **Windows**, JVM tools: the Gephi and JGraphT scripts fetch their pinned jars in Python (`harness/tools/pinned_fetch.py`; they once ran `bash`, which Windows resolves to the WSL launcher), and run. conda-forge resolves OpenJDK 17 on Windows (25 on Linux), so the Gephi and JGraphT versions differ, and Gephi records one error in its `ERRORS.tsv`: one of the seeded Louvain runs on `two_triangles_isolate` does not finish within its 30 s limit, the same hang macOS shows on that fixture (three of its seven errors are listed in the row's detail); on Windows the other 19 runs finish and their mean is the Linux value byte for byte.
- **Windows**, fails: four definition scripts (blockmodels, css, inference, signed) set their per-case time limit with `signal.SIGALRM`, which Windows does not have. These are portability limits of the scripts, recorded rather than changed: changing a script changes its input hash, and so the committed hashes of the outputs.
- **All three**, versions: sf links GEOS 3.14.1 from the R snapshot, where the committed outputs name GEOS 3.12.1. Linux shows the same, so these are drift of the snapshot, not of the platform.

## The check

The workflow's last job compares the run with the recorded data and fails when a row of kind `differs`, `new`, `removed`, `version`, `unavailable` or `fails` appears that `differences.tsv` does not record, or when a platform and set left no results. Recorded rows the run no longer shows are listed in the job summary without failing. Rows match on platform, tool, measure, input and kind. The data regenerated from the run is uploaded as the `platform-data` artifact.

To record a run's differences after reviewing them:

```
python3 scripts/platforms.py fetch RUN_ID --dir DIR --head-sha SHA   # DIR outside the repository
python3 scripts/platforms.py merge DIR                                # writes harness/platforms/
```

`fetch` downloads through `scripts/artifact.py`, which checks each artifact's origin and digest. SHA is the commit whose run was reviewed (or `--require-main` for a run of a commit on main): a run of any other commit is refused.

## The runner on each platform

The runner was written for Linux, where it reads `/proc` for the CPU time and memory of an adapter's process group. `runner/portable.py` holds every platform difference in one place; on Linux nothing changed. Each run prints what its platform measures differently (`[platform]` lines, and `platform` in `summary.json` of `verify`).

| What | Linux | macOS | Windows |
|---|---|---|---|
| CPU time and memory of an adapter (the stall rule and the memory limit) | `/proc`, the process group | libproc, each process of the group (CPU of processes that already exited is not counted) | a job object holding the adapter and what it starts (a process started before the adapter is placed in the job is not counted) |
| Peak memory | sampled group RSS and the adapter's high-water mark | the largest sampled RSS | the adapter's peak working set |
| Ending an adapter and what it started | `killpg` | `killpg` | the job object |
| Reading an adapter's output | `select` | `select` | a reader thread (same bytes, same order) |
| Side files (long vectors) | one open with `O_NOFOLLOW` and `O_NONBLOCK` | the same | `lstat` refuses a link or anything but a regular file, then the opened file must be the one checked (`st_dev`, `st_ino`); binary mode |
| `pool.sized_jobs` "auto" | cgroup limit and `MemTotal` | the machine's memory | the machine's memory |
| Store writer lock | `flock` | `flock` | `msvcrt.locking` |

Where no memory size can be read at all, "auto" takes one sized session at a time. A peak that cannot be measured is reported as unavailable (empty), never as 0. The tests of every fallback (`runner/tests/test_portable.py`) run on the three platforms, the Windows paths forced on Linux and macOS where they can run there.

{% endraw %}
