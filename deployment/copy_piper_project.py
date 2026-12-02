#!/usr/bin/env python3
"""Copy a readable measurement-tools checkout into a local working directory."""
from argparse import ArgumentParser
from fnmatch import fnmatch
from pathlib import Path
import shutil
from tempfile import TemporaryDirectory


WEB_ROOT = Path(__file__).resolve().parent.parent
SOURCE = "/home/kaiz/ros2_ws/measurement-tools"
PROFILES = ("ph_profiles/ph_meter.json", "tds_profiles/tds_meter.json")
EXCLUDED = (
    ".git", ".venv", "venv", "__pycache__", ".pytest_cache", ".mypy_cache",
    ".env", ".env.*", ".*api_key*", "*.key", "*.pem", "logs", "recordings",
    "checkpoints", "*.mcap", "*.bag",
)


def copy_project(source, destination):
    controller = Path("deployment/ros2_task_control.py")
    environment = Path("deployment/source_ros2_environment.bash")
    for needed in (controller, environment):
        if not (source / needed).is_file():
            raise OSError(f"Missing or unreadable project file: {source / needed}")

    def ignore(directory, names):
        here = Path(directory)
        skipped = {"tmp"} if here == source else set()
        for name in names:
            path = here / name
            if any(fnmatch(name, pattern) for pattern in EXCLUDED):
                skipped.add(name)
            elif path.is_symlink():
                target = path.readlink()
                if target.is_absolute() or not path.resolve().is_relative_to(source):
                    skipped.add(name)
                    print(f"Skipped link outside the working copy: {path.relative_to(source)}")
            elif not (path.is_file() or path.is_dir()):
                skipped.add(name)
        return skipped

    with TemporaryDirectory(prefix=".piper-copy-", dir=destination.parent) as temp:
        staged = Path(temp) / destination.name
        shutil.copytree(source, staged, symlinks=True, ignore=ignore)
        for relative in PROFILES:
            profile = source / "tmp" / relative
            if not profile.is_file() or not profile.resolve().is_relative_to(source):
                print(f"Profile unavailable: {profile}")
                continue
            copied = staged / "tmp" / relative
            copied.parent.mkdir(parents=True, exist_ok=True)
            shutil.copy2(profile, copied)
        for needed in (controller, environment):
            if not (staged / needed).is_file():
                raise OSError(f"Required file did not copy: {needed}")
        staged.rename(destination)


def main():
    parser = ArgumentParser(description=__doc__)
    parser.add_argument("--source", default=SOURCE)
    args = parser.parse_args()
    source = Path(args.source).expanduser().resolve()
    destination = WEB_ROOT / "measurement-tools"
    if WEB_ROOT.is_relative_to(Path("/home/kaiz")) or WEB_ROOT.is_relative_to(source):
        parser.error("Extract the web panel into a separate writable directory outside the source checkout.")
    if destination.exists() or destination.is_symlink():
        parser.error(f"Working copy already exists: {destination}")
    try:
        copy_project(source, destination)
    except OSError as exc:
        parser.exit(1, f"Cannot copy project: {exc}\n")
    print(f"Working copy: {destination}")


if __name__ == "__main__":
    main()
