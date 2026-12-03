#!/usr/bin/env python3
"""Download the pinned Maven Central JARs used by the JGraphT oracles."""

import argparse
import hashlib
import os
from pathlib import Path
import subprocess
import sys
import tempfile


MAVEN_CENTRAL = "https://repo.maven.apache.org/maven2"
CORE = (
    "org/jgrapht/jgrapht-core/1.5.2/jgrapht-core-1.5.2",
    "dfa596e9f0d0838f1b5e81dd0cd60e3a76c2c290ac25a0a029ffde58cf5e4c14",
)
IO = (
    "org/jgrapht/jgrapht-io/1.5.2/jgrapht-io-1.5.2",
    "d2bb4f98ef7888112e80bd791fef5d970c91a3372cf3b248a7fff6f0c966069b",
)
JHEAPS = (
    "org/jheaps/jheaps/0.14/jheaps-0.14",
    "49a9898da3758659388f1333c53ccadb6fbd142a7d18aa7b1a33577090684279",
)
APFLOAT = (
    "org/apfloat/apfloat/1.10.1/apfloat-1.10.1",
    "a1480f560f37355f6c0458c523bda46658da4cd3e23cc64e309fedcd7b0782ba",
)
ANTLR = (
    "org/antlr/antlr4-runtime/4.12.0/antlr4-runtime-4.12.0",
    "db353b34927d6e10cd790905cea3c8e17283db464daf572e3eadbb9ee569da34",
)


def matches_checksum(path: Path, expected: str) -> bool:
    digest = hashlib.sha256()
    try:
        with path.open("rb") as jar:
            for block in iter(lambda: jar.read(65536), b""):
                digest.update(block)
    except FileNotFoundError:
        return False
    return digest.hexdigest() == expected


def fetch_jar(directory: Path, artifact: str, checksum: str) -> Path:
    name = f"{artifact.rsplit('/', 1)[-1]}.jar"
    cached = directory / name
    if matches_checksum(cached, checksum):
        return cached

    # Both oracles share this cache and can run at the same time. Publish only
    # a verified download and keep each process's temporary file separate.
    with tempfile.TemporaryDirectory(prefix=".jars-", dir=directory) as temporary:
        downloaded = Path(temporary) / name
        subprocess.run(
            ["curl", "-fsSL", "--retry", "2", "--retry-all-errors",
             "--retry-max-time", "60", "--max-time", "30",
             f"{MAVEN_CENTRAL}/{artifact}.jar", "-o", str(downloaded)],
            check=True,
        )
        if not matches_checksum(downloaded, checksum):
            raise ValueError(f"SHA-256 mismatch for {name} from Maven Central")
        try:
            downloaded.replace(cached)
        except PermissionError:
            # A concurrent download may have already published this JAR.
            if not matches_checksum(cached, checksum):
                raise
    return cached


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--with-io", action="store_true")
    default_env = Path.home() / ".cache" / "oracle-env"
    default_cache = Path(os.environ.get("ORACLE_ENV") or default_env) / "jars"
    parser.add_argument("directory", type=Path, nargs="?", default=default_cache)
    args = parser.parse_args()
    artifacts = (CORE, IO, JHEAPS, APFLOAT, ANTLR) if args.with_io else (CORE, JHEAPS, APFLOAT)

    try:
        args.directory.mkdir(parents=True, exist_ok=True)
        jars = [fetch_jar(args.directory, path, digest) for path, digest in artifacts]
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        print(f"JGraphT dependencies: {error}", file=sys.stderr)
        return 1

    print(":".join(map(str, jars)))
    return 0


if __name__ == "__main__":
    sys.exit(main())
