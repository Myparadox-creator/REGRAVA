"""
Router mounts for RepoSentinel.
Follows include_router(...) calls across files to find the prefixes that a router gets from its parents.
"""

from __future__ import annotations

from dataclasses import dataclass, replace
from typing import Dict, Iterator, List, Mapping, Optional, Tuple, Union

# The analyzed code is not trusted, so a tangle of mounts or imports has to end somewhere
MAX_MOUNTS_PER_FILE = 1000
MAX_STEPS_PER_ROUTER = 200
MAX_IMPORT_STEPS = 20


@dataclass(eq=False)
class Router:
    """One APIRouter or app. Two routers are never equal, even with the same prefix."""

    prefix: str = ""


@dataclass(frozen=True)
class ImportedName:
    """A name from another file, such as `app.users.router`.

    `folder` is where the search starts: the folder of the importing file, or for a
    relative import the only folder that counts.
    """

    folder: str
    parts: Tuple[str, ...]
    relative: bool = False


Reference = Union[Router, ImportedName]
# What a top-level name stands for. A tuple is a list of routers, for `for r in routers:`
Value = Union[Router, ImportedName, Tuple[Reference, ...]]


@dataclass(frozen=True)
class Mount:
    """`parent.include_router(target, prefix=...)`. An unknown parent counts as the app."""

    parent: Optional[Reference]
    target: Reference
    prefix: str


class MountResolver:
    """Finds the prefixes of a router from the names and mounts of all files.

    `names` holds the top-level names of each file and `mounts` its include_router calls.
    """

    def __init__(
        self,
        names: Mapping[str, Mapping[str, Value]],
        mounts: Mapping[str, List[Mount]],
    ):
        self._names = names
        self.warnings: List[str] = []
        self._parents: Dict[Router, List[Tuple[Optional[Router], str]]] = {}
        for file_mounts in mounts.values():
            for mount in file_mounts:
                target = self._find_router(mount.target)
                if target:
                    parent = self._find_router(mount.parent)
                    self._parents.setdefault(target, []).append((parent, mount.prefix))

    def prefixes(self, router: Router, label: str) -> List[str]:
        """Return what comes before the router's own prefix, once for each way it is mounted.

        A router that is never mounted gives one empty prefix.
        """
        found: Dict[str, None] = {}
        todo: List[Tuple[Optional[Router], str, Tuple[Optional[Router], ...]]] = [
            (router, "", (router,))
        ]
        steps = 0
        while todo:
            steps += 1
            if steps > MAX_STEPS_PER_ROUTER:
                self.warnings.append(
                    f"The router of {label} is mounted in too many ways, so its routes "
                    f"are listed without the include_router prefixes"
                )
                return [""]
            current, prefix, chain = todo.pop()
            parents = self._parents.get(current, []) if current else []
            if not parents:
                found[prefix] = None
            for parent, mount_prefix in reversed(parents):
                if parent is None:
                    todo.append((None, mount_prefix + prefix, chain))
                elif parent not in chain:  # Routers that include each other end here
                    todo.append((parent, parent.prefix + mount_prefix + prefix, chain + (parent,)))
        return list(found) or [""]

    def _find_router(self, value: Optional[Value]) -> Optional[Router]:
        for _ in range(MAX_IMPORT_STEPS):
            if not isinstance(value, ImportedName):
                break
            value = self._look_up(value)
        return value if isinstance(value, Router) else None

    def _look_up(self, name: ImportedName) -> Optional[Value]:
        """Take one step from an imported name to what it stands for in its own file."""
        for folder in [name.folder] if name.relative else _folders_up(name.folder):
            # The longest module first: app/users.py for app.users.router, then app/__init__.py
            for split in range(len(name.parts) - 1, -1 if name.relative else 0, -1):
                module = "/".join(filter(None, (folder, *name.parts[:split])))
                attribute, rest = name.parts[split], name.parts[split + 1:]
                for path in (f"{module}.py", f"{module}/__init__.py".lstrip("/")):
                    value = self._names.get(path, {}).get(attribute)
                    if isinstance(value, ImportedName):
                        return replace(value, parts=value.parts + rest)
                    if value is not None and not rest:
                        return value
        return None


def _folders_up(folder: str) -> Iterator[str]:
    """Yield the folder and all folders above it, because any of them can be the import root."""
    while folder:
        yield folder
        folder = folder.rpartition("/")[0]
    yield ""
