"""``concord frontend export`` (`06` P52, P62, T54; ADR 0023).

Copies the installed package's bundled frontend, build manifest included, into a directory for the proxy to serve.
Needs no configuration, database, secret, or Node. Files and directories get the operator's umask (as if created by
hand), never the modes the package was installed with.

- A missing or empty directory is filled in place, so a bind mount or an existing owner and mode are kept. If the copy
  fails, what was copied is removed again: nothing changed.
- A non-empty directory is refused with nothing changed, unless ``replace`` is set. Then the new release is written
  into a staging directory beside it and swapped in by renaming, so the path never holds files of two releases. The
  directory itself is replaced: a proxy must serve it by path (as nginx does), not hold it open as a mount.

The path is resolved through every symbolic link before it is judged, and an export holds a lock on the nearest
existing directory above the target, so a second export started meanwhile is refused rather than interleaved.
"""

import fcntl
import os
import shutil
import tempfile
from pathlib import Path

BUNDLED = Path(__file__).resolve().parent / "frontend"


class FrontendExportError(Exception):
    def __init__(self, code: str, message: str) -> None:
        super().__init__(message)
        self.code = code


def bundled_frontend() -> Path:
    if not (BUNDLED / "build-manifest.json").is_file():
        raise FrontendExportError(
            "FrontendNotBundled",
            "This installation has no bundled frontend (a source checkout or editable install); "
            "install the built package, or build the frontend with npm.",
        )
    return BUNDLED


def _umask() -> int:
    mask = os.umask(0)
    os.umask(mask)
    return mask


def _copy_into(source: Path, target: Path) -> None:
    """Copy ``source``'s tree into the existing directory ``target`` with umask modes, following no symlinks."""
    mask = _umask()
    for path in sorted(source.rglob("*")):
        destination = target / path.relative_to(source)
        if path.is_symlink():
            raise FrontendExportError("ExportFailed", f"The bundled frontend holds a symbolic link: {path.name}.")
        if path.is_dir():
            destination.mkdir(mode=0o777 & ~mask)
        else:
            shutil.copyfile(path, destination)
            os.chmod(destination, 0o666 & ~mask)


def _check_target(target: Path, source: Path) -> None:
    if target.exists() and not target.is_dir():
        raise FrontendExportError(
            "ExportTargetInvalid", f"{target} exists and is not a directory; nothing was changed."
        )
    if target == source or target in source.parents or source in target.parents:
        raise FrontendExportError(
            "ExportTargetInvalid", f"{target} is inside, or contains, the installed package; nothing was changed."
        )


def export(target: Path, *, replace: bool) -> tuple[Path, str | None]:
    """Export into ``target``. Returns the directory and, rarely, a warning about a leftover to remove by hand."""
    source = bundled_frontend()
    target = Path(os.path.realpath(target))  # every link in the path, so the guard compares real locations
    _check_target(target, source)
    anchor = next(a for a in target.parents if a.is_dir())
    try:
        lock = os.open(anchor, os.O_RDONLY)
    except OSError as exc:
        raise FrontendExportError("ExportFailed", f"{exc.strerror or exc}; nothing was changed.") from None
    try:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except BlockingIOError:
            raise FrontendExportError(
                "ExportFailed", f"Another export into {anchor} is running; nothing was changed."
            ) from None
        return _export_locked(source, target, replace=replace)
    finally:
        os.close(lock)


def _export_locked(source: Path, target: Path, *, replace: bool) -> tuple[Path, str | None]:
    occupied = target.is_dir() and any(target.iterdir())
    if occupied and not replace:
        raise FrontendExportError(
            "ExportTargetNotEmpty", f"{target} is not empty; nothing was changed. Pass --replace to replace it whole."
        )
    try:
        if not occupied:
            # The highest directory this run creates, if any: removed again on failure, parents included.
            created = next((a for a in [*reversed(target.parents), target] if not a.exists()), None)
            target.mkdir(mode=0o777 & ~_umask(), parents=True, exist_ok=True)
            try:
                _copy_into(source, target)
            except BaseException as failure:
                # The directory was empty or missing: put it back that way.
                try:
                    if created is not None:
                        shutil.rmtree(created)
                    else:
                        for child in target.iterdir():
                            shutil.rmtree(child) if child.is_dir() else child.unlink()
                except OSError:
                    raise FrontendExportError(
                        "ExportFailed", f"The copy failed and could not be undone; {target} is partly filled."
                    ) from failure
                raise
            return target, None
        staging = Path(tempfile.mkdtemp(prefix=f".{target.name}.new-", dir=target.parent))
        try:
            os.chmod(staging, 0o777 & ~_umask())
            _copy_into(source, staging)
            retired = staging.with_name(staging.name.replace(".new-", ".old-", 1))
            os.rename(target, retired)
            try:
                os.rename(staging, target)
            except BaseException as failure:
                try:
                    os.rename(retired, target)  # the previous release is back: nothing changed
                except OSError:
                    raise FrontendExportError(
                        "ExportFailed",
                        f"The swap failed and could not be undone; the previous release is in {retired}.",
                    ) from failure
                raise
        finally:
            shutil.rmtree(staging, ignore_errors=True)
    except FrontendExportError:
        raise
    except OSError as exc:
        raise FrontendExportError("ExportFailed", f"{exc.strerror or exc}; nothing was changed.") from None
    try:
        shutil.rmtree(retired)
    except OSError:
        return target, f"The previous release was moved to {retired}; remove it by hand."
    return target, None
