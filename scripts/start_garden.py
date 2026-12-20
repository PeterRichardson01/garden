"""Load Garden's .env settings, initialize SQLite, and start the bot."""

import argparse
import os
import pathlib
import re
import subprocess
import sys

_ENVIRONMENT_NAME = re.compile(r"[A-Za-z_][A-Za-z0-9_]*\Z")


def main() -> int:
    """Load configuration and start the database bootstrap and bot.

    Returns:
        Zero on normal shutdown or a non-zero child/startup status.
    """
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--env-file",
        type=pathlib.Path,
        help=(
            "Read settings from this .env file instead of searching checkouts."
        ),
    )
    parser.add_argument(
        "--validate-only",
        action="store_true",
        help=(
            "Validate settings without initializing SQLite or starting Discord."
        ),
    )
    arguments = parser.parse_args()

    repository_root = pathlib.Path(__file__).resolve().parents[1]
    sys.path.insert(0, str(repository_root))
    import garden.config

    try:
        if arguments.env_file is not None:
            environment_file = _find_environment_file(
                repository_root,
                arguments.env_file,
            )
            _load_environment(environment_file)
        else:
            try:
                garden.config.load_bot_config()
            except garden.config.ConfigurationError:
                environment_file = _find_environment_file(
                    repository_root,
                    None,
                )
                _load_environment(environment_file)
        garden.config.load_bot_config()
        python_executable = _find_python_executable(repository_root)
    except (OSError, ValueError) as error:
        print(f"Garden startup setup failed: {error}", file=sys.stderr)
        return 1

    if arguments.validate_only:
        print("Configuration is valid. Startup was not run.")
        return 0

    bootstrap_result = subprocess.run(
        [str(python_executable), "-m", "garden.bootstrap"],
        cwd=repository_root,
        check=False,
    )
    if bootstrap_result.returncode != 0:
        return bootstrap_result.returncode

    print("Starting Garden bot. Press Ctrl+C to stop.")
    bot_result = subprocess.run(
        [str(python_executable), "-m", "garden.bot"],
        cwd=repository_root,
        check=False,
    )
    return bot_result.returncode


def _find_environment_file(
    repository_root: pathlib.Path,
    requested_path: pathlib.Path | None,
) -> pathlib.Path:
    """Find a checkout-local or primary-checkout .env file."""
    if requested_path is not None:
        candidate = requested_path.expanduser()
        if not candidate.is_absolute():
            candidate = pathlib.Path.cwd() / candidate
        if candidate.is_file():
            return candidate.resolve()
        raise FileNotFoundError("The specified .env file was not found.")

    primary_checkout = repository_root.parent.parent
    candidates = (
        repository_root / ".env",
        primary_checkout / ".env",
    )
    for candidate in candidates:
        if candidate.is_file():
            return candidate.resolve()
    raise FileNotFoundError(
        "No .env file found in this checkout or the primary checkout. "
        "Pass its location with --env-file."
    )


def _load_environment(environment_file: pathlib.Path) -> None:
    """Load KEY=value entries without displaying or overriding process values.

    Args:
        environment_file: File containing simple .env assignments.

    Raises:
        ValueError: If a non-comment line is not a valid assignment.
    """
    for line_number, raw_line in enumerate(
        environment_file.read_text(encoding="utf-8-sig").splitlines(),
        start=1,
    ):
        line = raw_line.strip()
        if not line or line.startswith("#"):
            continue
        if line.startswith("export "):
            line = line[len("export ") :].lstrip()

        name, separator, value = line.partition("=")
        name = name.strip()
        if not separator or _ENVIRONMENT_NAME.fullmatch(name) is None:
            raise ValueError(
                f"Malformed .env assignment on line {line_number}."
            )

        value = value.strip()
        if len(value) >= 2 and value[0] == value[-1] and value[0] in ("'", '"'):
            value = value[1:-1]
        os.environ.setdefault(name, value)


def _find_python_executable(
    repository_root: pathlib.Path,
) -> pathlib.Path:
    """Find the checkout's Windows or POSIX virtual-environment interpreter."""
    primary_checkout = repository_root.parent.parent
    relative_paths = (
        pathlib.Path(".venv") / "Scripts" / "python.exe",
        pathlib.Path(".venv") / "bin" / "python",
    )
    for checkout in (repository_root, primary_checkout):
        for relative_path in relative_paths:
            candidate = checkout / relative_path
            if candidate.is_file():
                return candidate
    raise FileNotFoundError(
        "Could not find .venv in this checkout or the primary checkout."
    )


if __name__ == "__main__":
    raise SystemExit(main())
