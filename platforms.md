---
title: Platforms
layout: default
nav_order: 12
---

{% raw %}

# Platforms: the tools on Linux, macOS and Windows

The reference outputs of this repository are written on Linux. The same oracle scripts, with the same pinned tool versions, are also run on macOS and Windows, and every output is compared with the Linux one. Where a tool answers differently on another platform, or cannot be installed there, that is recorded as data: [`harness/platforms/`](https://github.com/knapply/net-oracles/tree/main/harness/platforms). The measuring runner (`runner/`) is checked on the three platforms too.

## What runs

The `platforms` workflow (`.github/workflows/platforms.yml`) runs on GitHub-hosted runners: `ubuntu-24.04`, `macos-latest` and `windows-latest`. Linux runs on the image the oracle workflow writes the reference outputs on, the one `harness/tools/locks/r-system.txt` names: the R snapshot's Linux binaries are built for one distribution, and the system libraries they link (GEOS for sf) come from its package archive, not from the snapshot. Until 22 December 2026 Linux ran on `ubuntu-latest`, which had become Ubuntu 26.04, and sf linked GEOS 3.14.1 there against the 3.12.1 of the outputs; `scripts/version_lock.py check` now fails a job that installs R on another image, and `tools/r_install.R --system` fails on Linux when the image or GEOS differs from the pin. It runs on demand, and on every push to `main` that changes `runner/`, `scripts/`, `harness/platforms/` or the workflow.

- **runner**, on each platform: the runner's selftest (every planted fault at its exact outcome), its unit tests, the known-answer catalog against its generator, the example candidate on the known answers, and `verify` of the example candidate on the reference pack it pins.
- **oracles**, on each platform, one job per set of scripts: `base-a` and `base-b` (the scripts of the main interpreter: NetworkX, NumPy, SciPy and exact arithmetic, in two halves: as one job they ran 5 h 45 min on a Windows runner in run 50511720460 and were stopped at the job limit of 345 min), `envs` (each tool in its own Python environment), `graph-tool`, `system` (native tools: Boost, nauty, Octave, the JVM tools) and `r`. Every script of the oracle workflow runs, with `--all`, on the pinned small inputs (`harness/fixtures`); the sized tier is not run.

Tools are installed from the oracle workflow's locks: the main interpreter from `harness/tools/locks/main.txt`, each Python environment from `harness/oracles/envs/`, R and its packages from the dated CRAN snapshot of `harness/tools/locks/r.txt`. Where a lock exists for Linux only (the explicit conda lock of graph-tool), the other platforms install the locked versions of graph-tool and Python from conda-forge, and the job's log says so. The native tools' private prefix (`harness/tools/oracle_env.sh`) uses the conda-forge build of each tool for the platform.

An install that fails does not stop the job: it is recorded with its log, and every script of the set still runs. A script whose tool is missing exits as skipped, and is recorded as **unavailable** on that platform, with the reason (the script's own message and the end of the install log). Nothing is dropped silently.

A script is stopped after 240 minutes on these runners (150 in the oracle workflow, on Linux): the hosted macOS and Windows runners are slower, and on the run of 03ac02939 the REM definition oracle took 82 minutes on Linux, 143 on macOS and more than 150 on Windows. The stop still catches a script that does not end.

GitHub's macOS arm64 runners are short at times: a job that waits too long for a machine is cancelled before its first step ("The job was not acquired by Runner of type hosted even after multiple attempts"), and its platform and set then have no results. The `platforms-retry` workflow runs when a platforms run ends: if the run failed and one of its jobs says so in its annotations, it reruns the failed and cancelled jobs, and the jobs that need them, up to the third attempt (`scripts/platforms.py retry`). A run that failed on its own is not rerun. Artifacts belong to the run, so the rerun's differences job reads those of the jobs that passed in the earlier attempt with the new ones.

Text files are read and written as UTF-8 on every platform (`PYTHONUTF8=1`), and the checkout keeps the committed line endings (`core.autocrlf false`).

## How outputs are compared

`scripts/platforms.py collect` runs in each job after the scripts. It compares every reference output a script rewrote with the committed (Linux) file by the rules of the oracle workflow (`classify` in `scripts/oracle_jobs.py`): byte for byte; else every number within 1e-9 (absolute plus relative) and every integer equal, with every other cell equal: a deterministic or seeded oracle reproduces its value, whatever tolerance the manifest gives a candidate. Only an oracle side that the manifest marks `sampled` (it draws without a seed it controls) keeps twice its tolerance, and a deterministic side whose tool cannot reproduce its last digits from one CPU to another declares its own band (`rerun`, with `rerun_reason`) and is held to it. `compare: sets` and `sorted` ignore row order, `partition` ignores group labels, `ge` and `le` entries are bounds; an input that the manifest names as one where the oracle's answer is not unique is a documented input. No tolerance is added or loosened for platforms: what a platform answers beyond these rules is a difference, recorded with its size and its reason. Beside the outcome it measures the largest absolute and relative difference over the numbers compared. Each output that differs (or is new) is kept in the job's artifact (`outputs/`, under its repository path), so the reason of a difference can be checked against the platform's own values.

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

`harness/platforms/reasons.tsv` says why: one row per platform, tool and measure (`platform`, `tool`, `measure`, `reason`), written by whoever records the difference after understanding it. Every row of kind `differs` or `removed` needs one, and so does every script that could not run (`unavailable` or `fails`, tool `script:NAME`, measure `*`); `merge` names those that have none, and the check fails on them.

What a script that could not run leaves out is listed in the agreement lane's terms in `data/agreement/platforms.csv` (`scripts/agreement.py`, regenerated and checked with the rest of `data/agreement/`): one row per platform, tool and manifest entry the script computes, with the measure the entry belongs to, the outcome (`not-run` or `fails`), the script and its reason, so an entry without a value on Windows reads "not run on windows: reason" rather than being absent.

Kinds, counted per platform and tool in `summary.tsv`: `identical` (byte for byte), `equal_values` (every number equal, only the bytes differ, such as line endings or the formatting of a number), `within_tolerance` (every number within the tolerance), `bound` (a one-sided heuristic entry), `documented_input`, `differs`, `new`, `removed`, `version` (the tool reports another version on that platform), `unavailable` (the script was skipped: its tool is not installed there) and `fails` (the script ran and failed).

Outputs of the other kinds are counted in `summary.tsv`, not listed: which outputs differ from the reference in their last bits, and by how much, changes from run to run even on Linux (iterative and threaded solvers), so a list of them would not be reproducible; the counts can move by a few between runs for the same reason. The `linux` rows are the Linux job of the same run against the committed outputs: drift of the tools since the outputs were written, not a platform difference, and the reference for reading the other two.

Neither file holds a time or a run id: a run that finds the same differences regenerates the same rows of `differences.tsv`. Rows are keyed by fixture id (the `input` column, the name of the network in `harness/fixtures`), never by a file path or a host: the details have every absolute path of the machine that ran the job cut to its last component. The data keeps to its own folder, so it can be read per network wherever the fixtures are published.

## What differs

Recorded from the run of the platforms workflow on the pinned small inputs; `differences.tsv` has the rows.

- **macOS**, seeded streams and heuristic searches: the same seed does not always give the same answer on macOS (an arm64 build, compiled with clang against libc++, where Linux runs x86-64 builds compiled with gcc). graph-tool's six simulated epidemic processes (SI, SIS, SIR, SIRS, SEIR, SIS with spontaneous infection) draw another sequence from the same seed, so every one of their 213 outputs moves by a Monte Carlo amount (under 0.01; the entries' tolerance is 0.04). ergm's seeded MCMC leaves the Linux chain on the one simulation with a real-valued covariate (`ergm_sim_dyadind_undirected`, on all 20 fixtures, at most 1.5 % relative), while Windows reproduces it byte for byte; both platforms' means lie well within the entry's tolerance of the exact expectation the definition oracle computes (at most 0.38 of it on macOS, 0.71 on Linux). Leiden in igraph (the 20-run means of `leiden_cpm_quality` and `leiden_quality`, at most 0.0018) ends some searches at other partitions; on `real_small_activsg200` igraph's Leiden mean moves by 0.00014, and the power-law fit stops 6.3e-9 apart on `real_small_bea_use71`. Outputs that macOS answered differently because the value itself is not unique are no longer recorded here: the manifest declares them undefined for that oracle, with the evidence (Infomap's codelength where seeds 1 to 40 stop at several codelengths, python-igraph's most frequent Leiden outcome where its lead over the next is not significant, igraph's `fast_greedy` and Walktrap merges on `real_small_activsg200`, which has exactly tied mergers and twin leaves), so a rerun there is a documented input. Each of these is the same in every macOS run, and `reasons.tsv` gives the reason of each measure.
- **macOS and Windows**, Gephi's Louvain: it has no seed, and its 20 runs follow the JVM's object identity hash order, which another build of the JDK changes: every platform runs the pinned OpenJDK 25.0.2 (`harness/tools/locks/system-*.conda.lock`), but conda-forge builds it from source on Linux ("25.0.2-internal") and repackages another build on macOS and Windows ("25.0.2 2026-01-20 LTS"), so the 20-run means of `louvain_quality` and `louvain_quality_weighted` are another draw on both (at most 0.0056 and 0.0012 on macOS, 0.0083 and 0.00093 on Windows; tolerances 0.02 and 0.005). Until run 50511720460 the macOS and Windows jobs ran the runner's own JDK (21 and 17): the prefix's JDK was not on their PATH, which `harness/oracles/system_run.py` now refuses.
- **Windows**, scikit-network's HITS on `real_small_go_slim` (`hits_hubs_networkx`, `hits_authorities_networkx`): a wrong value, not a convention. The leading singular value there is unique, the Linux outputs are its singular vectors, and the Windows outputs are not singular vectors at all (residual 1.3 and 2.6, Rayleigh quotients 9.7 and 9.0 against 15.1): scipy's Lanczos solver, from the start vector of ones the oracle pins, ends away from the leading vector with Windows' arithmetic, as it does on Linux from 85 of 300 random starts, and HITS then flips and clips what it returns ([F120](findings.md#f120)). Recorded with its size in run 50983017319; the cause past the solver's end point was not traced.
- **Windows**, iterative solvers: python-igraph's power-law fit (L-BFGS) on `gnp_dir_dense` stops 2.5e-8 from where it stops on Linux, within its own convergence tolerance and far within the entry's. sna's `lnam` (R's BFGS on a likelihood flat at its maximum) also stops a little apart from one machine to another, on Windows (`karate`, 8.9e-8) and between Linux CPUs (`gnp_und_sparse`, 1.9e-8 on an AMD EPYC 7763); its side declares a rerun band in the manifest (`rerun: {abs: 1e-7, rel: 1e-7}`, with `rerun_reason`), which this comparison applies as the oracle workflow does, so these are counted within tolerance, not listed.
- **sna's LR-QAP p-values** (`lr_qap_p`, `lr_qap_y_p`): some drawn relabelings give a statistic equal to the observed one in exact arithmetic but a few units in the last place off, so an exact comparison let the machine's rounding decide the count (between Linux machines too). The oracle now counts a draw within 1e-10 of the observed statistic in both tails, the definition oracle's rule, so the p-values reproduce on every platform.
- **macOS**: every script runs. The other strict rows are the JVM tools: the JDK build differs (above), so the Gephi and JGraphT version strings differ; with the pinned build every Gephi Louvain run finishes (with the runner's JDK 21 seven runs on `two_triangles_isolate` hung). Two outputs that differed on macOS have no unique value, and the manifest says so for that oracle and input (`undefined_on`, with the reason), so they are counted as documented inputs: igraph's `walktrap_merges` on `les_miserables` (in exact arithmetic 24 of its 76 merges have several pairs at the smallest delta sigma, twin vertices at 0, so floating-point rounding picks the pair) and NetworkX's `nx_edge_current_flow_partition` on `cycle7_dir` (the 7-cycle's edges tie exactly in current-flow betweenness, and the two middle edges of the path left after the first removal tie again; the computed values differ in the last bit, so the platform's linear algebra picks the edge).
- **Windows**, unavailable: graph-tool (conda-forge has no Windows build), nauty through pynauty (no Windows wheel, and its source build needs a POSIX toolchain), Octave (no Windows build: the BCT oracle), and the Boost oracles (they compile with `g++`; the Windows compiler package of conda-forge is MSVC). Each has its reason in `reasons.tsv`, and `data/agreement/platforms.csv` lists the tool's entries it leaves without a value there.
- **Windows**, JVM tools: the Gephi and JGraphT scripts fetch their pinned jars in Python (`harness/tools/pinned_fetch.py`; they once ran `bash`, which Windows resolves to the WSL launcher), and run. The JDK build differs (above), so the Gephi and JGraphT version strings differ, and Gephi records one error in its `ERRORS.tsv`: one of the 20 Louvain runs on `two_triangles_isolate` (run 16) does not finish within its 30 s limit.
- **Windows**, four definition scripts (blockmodels, css, inference, signed) set their per-case time limit with `signal.SIGALRM`, which Windows does not have, and failed before their first case. Their limit now goes through `harness/oracles/cell_limit.py`: `signal.alarm` where the platform has it (Linux and macOS, unchanged), a timer thread raising the same exception on Windows. In run 50983017319 all four ran on Windows and every output they wrote matched the committed one by the rules above.
- **macOS and Windows**, versions: sf reports GEOS 3.14.1 where the committed outputs name GEOS 3.12.1. The R snapshot's macOS and Windows binaries of sf carry their own GEOS, where on Linux sf links the distribution's (3.12.1 on Ubuntu 24.04, pinned in `harness/tools/locks/r-system.txt`). The Linux row of the same version string came from Ubuntu 26.04 (`ubuntu-latest`), not from the snapshot, and is gone with the pinned image.

## The check

The workflow's last job compares the run with the recorded data and fails when a row of kind `differs`, `new`, `removed`, `version`, `unavailable` or `fails` appears that `differences.tsv` does not record, when a recorded `differs` row comes back larger than recorded (its `max_abs` above the recorded one beyond the rounding of its three significant digits: a recorded difference holds its measured size, it does not excuse any value), when a recorded `differs` or `removed` row has no reason in `reasons.tsv`, or when a platform and set left no results. Recorded rows the run no longer shows are listed in the job summary without failing. Rows match on platform, tool, measure, input and kind. Each job records its machine (`host.txt` in its artifact: the architecture and the CPU), since compiled numerics, seeded streams and the BLAS kernel can follow it. The data regenerated from the run is uploaded as the `platform-data` artifact.

To record a run's differences after reviewing them:

```
python3 scripts/platforms.py fetch RUN_ID --dir DIR --head-sha SHA   # DIR outside the repository
python3 scripts/platforms.py merge DIR                                # writes harness/platforms/
```

`fetch` downloads through `scripts/artifact.py`, which checks each artifact's origin and digest. SHA is the commit whose run was reviewed (or `--require-main` for a run of a commit on main): a run of any other commit is refused. Before committing, write the reason of every new `differs` or `removed` measure in `reasons.tsv`.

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
