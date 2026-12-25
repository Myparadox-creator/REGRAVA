"""
Contract extractor for RepoSentinel.
Scans Python source files, extracts endpoints and Pydantic models, and cross-references schemas.
"""

import ast
from typing import Dict, Iterator, List, Optional
from app.analyzer.python_parser import PythonParser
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
        revision: Optional[str] = None
    ) -> ContractSnapshot:
        """
        Process a dictionary of {file_path: file_content} and return a consolidated ContractSnapshot.
        """
        self.routes = []
        self.models = {}
        self.warnings = []

        # Two files can have different models with one name, so a route looks in its own file first
        models_by_file: Dict[str, Dict[str, ModelContract]] = {}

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

            models_by_file[norm_path] = models
            self.models.update(models)
            self.routes.extend(routes)
            self.warnings.extend(warnings)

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
