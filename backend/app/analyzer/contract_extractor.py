"""
Contract extractor for RepoSentinel.
Scans Python source files, extracts endpoints and Pydantic models, and cross-references schemas.
"""

import ast
import re
from typing import Collection, Dict, Iterator, List, Optional
from app.analyzer.python_parser import PythonParser
from app.analyzer.router_mounts import MountResolver, Router
from app.models.contract import ContractSnapshot, ModelContract, RouteContract


# Names that only wrap other types, so List[User] never means a model called "List"
_WRAPPERS = {
    "Annotated", "Deque", "Dict", "FrozenSet", "Iterable", "List", "Mapping", "Optional",
    "Sequence", "Set", "Tuple", "Union", "dict", "frozenset", "list", "set", "tuple",
}


def _type_names(node: ast.AST) -> Iterator[str]:
    """Yield the names in an annotation that can be a model, from left to right.

    `Optional[schemas.User]` gives `User`.
    """
    if isinstance(node, ast.Subscript):
        outer = next(_type_names(node.value), "")
        if outer == "Literal":
            return  # Literal["User"] holds plain text, not types
        if outer not in _WRAPPERS:
            yield outer
        inner = node.slice
        if outer == "Annotated" and isinstance(inner, ast.Tuple) and inner.elts:
            inner = inner.elts[0]  # The rest is metadata
        yield from _type_names(inner)
    elif isinstance(node, ast.Name):
        yield node.id
    elif isinstance(node, ast.Attribute):
        yield node.attr
    elif isinstance(node, ast.Constant) and isinstance(node.value, str):
        # A forward reference such as List["User"]
        yield from _parse_type_names(node.value)
    else:
        for child in ast.iter_child_nodes(node):
            yield from _type_names(child)


def _parse_type_names(annotation: str) -> List[str]:
    try:
        return list(_type_names(ast.parse(annotation.strip(), mode="eval").body))
    except SyntaxError:
        return []


class ContractExtractor:
    def __init__(self):
        self.routes: List[RouteContract] = []
        self.models: Dict[str, ModelContract] = {}
        self.warnings: List[str] = []

    def extract_from_files(
        self,
        files_dict: Dict[str, str],
        revision: Optional[str] = None,
        other_side: Optional[Collection[str]] = None,
    ) -> ContractSnapshot:
        """
        Process a dictionary of {file_path: file_content} and return a consolidated ContractSnapshot.

        All include_router calls in the files count. Whoever compares two sides of a pull request
        passes the file names of the other side as `other_side`. If a route file is on both sides,
        a mount in a file that is only on this side is then left out for it. Otherwise its routes
        would look removed.
        """
        self.routes = []
        self.models = {}
        self.warnings = []

        # Two files can have different models with one name, so a route looks in its own file first
        models_by_file: Dict[str, Dict[str, ModelContract]] = {}
        parsers: Dict[str, PythonParser] = {}

        # First pass: parse all files and collect models and routes
        for path, content in files_dict.items():
            norm_path = path.replace("\\", "/")
            # Skip test files and hidden files for API contracts
            if any(part.startswith(".") for part in norm_path.split("/")):
                continue
            if "/venv/" in norm_path or "/.venv/" in norm_path or "/site-packages/" in norm_path:
                continue

            parser = PythonParser(file_path=norm_path, source_code=content)
            routes, models, warnings = parser.parse()

            parsers[norm_path] = parser
            models_by_file[norm_path] = models
            self.models.update(models)
            self.warnings.extend(warnings)

        self.routes = self._mount_routes(parsers, other_side)

        # Second pass: Link routes to their declared response models. The declared model
        # wins over fields that the parser guessed from a returned dictionary.
        for route in self.routes:
            if route.response_model_name:
                own_models = models_by_file[route.location.file_path]
                # Handles List[Model], Optional[Model], Model | None and schemas.Model
                for name in _parse_type_names(route.response_model_name):
                    model = own_models.get(name) or self.models.get(name)
                    if model:
                        route.response_fields = model.fields or route.response_fields
                        break

        return ContractSnapshot(
            routes=self.routes,
            models=self.models,
            revision=revision,
            warnings=self.warnings,
        )

    def _mount_routes(
        self,
        parsers: Dict[str, PythonParser],
        other_side: Optional[Collection[str]],
    ) -> List[RouteContract]:
        """Return the routes of all files with the prefixes of the include_router calls.

        A router that is mounted twice gives each of its routes twice.
        """
        names = {path: parser.names for path, parser in parsers.items()}
        mounts = {path: parser.mounts for path, parser in parsers.items()}
        shared = {path.replace("\\", "/") for path in other_side or ()}
        all_mounts = MountResolver(names, mounts)
        shared_mounts = MountResolver(names, {path: mounts[path] for path in mounts if path in shared})

        mounted: List[RouteContract] = []
        prefixes: Dict[Router, List[str]] = {}
        for file_path, parser in parsers.items():
            resolver = shared_mounts if file_path in shared else all_mounts
            for route, router in zip(parser.routes, parser.route_routers):
                if router and router not in prefixes:
                    prefixes[router] = resolver.prefixes(router, f"'{route.path}' in {file_path}")
                paths = [prefix + route.path for prefix in prefixes[router]] if router else [route.path]
                for path in dict.fromkeys(re.sub("/{2,}", "/", path) for path in paths):
                    if path:
                        mounted.append(route.model_copy(update={"path": path}))
        self.warnings.extend(all_mounts.warnings + shared_mounts.warnings)
        return mounted
