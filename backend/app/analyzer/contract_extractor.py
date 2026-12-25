"""
Contract extractor for RepoSentinel.
Scans Python source files, extracts endpoints and Pydantic models, and cross-references schemas.
"""

import ast
from typing import Dict, Iterator, List, Optional
from app.analyzer.python_parser import PythonParser
from app.models.contract import ContractSnapshot, ModelContract, RouteContract


def _type_names(node: ast.AST) -> Iterator[str]:
    """Yield the type names in an annotation from left to right.

    `Optional[schemas.User]` gives `Optional` and `User`.
    """
    if isinstance(node, ast.Name):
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

            self.models.update(models)
            self.routes.extend(routes)
            self.warnings.extend(warnings)

        # Second pass: Link routes to response models if response_fields were empty
        for route in self.routes:
            if not route.response_fields and route.response_model_name:
                # Handles List[Model], Optional[Model], Model | None and schemas.Model
                for name in _parse_type_names(route.response_model_name):
                    if name in self.models:
                        route.response_fields = self.models[name].fields
                        break

        return ContractSnapshot(
            routes=self.routes,
            models=self.models,
            revision=revision,
            warnings=self.warnings,
        )
