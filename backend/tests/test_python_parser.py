"""
Unit tests for PythonParser and ContractExtractor.
"""

import pytest

from app.analyzer.python_parser import PythonParser
from app.analyzer.contract_extractor import ContractExtractor
from app.models.contract import HTTPMethod


def test_parse_pydantic_model():
    code = """
from pydantic import BaseModel

class UserResponse(BaseModel):
    user_id: int
    name: str = "Anonymous"
    email: str
"""
    parser = PythonParser("backend/models.py", code)
    routes, models, warnings = parser.parse()
    assert "UserResponse" in models
    model = models["UserResponse"]
    assert "user_id" in model.fields
    assert model.fields["user_id"].type_annotation == "int"
    assert model.fields["user_id"].is_required is True
    assert model.fields["name"].is_required is False
    assert model.fields["name"].default_value == "'Anonymous'"


def test_parse_fastapi_route():
    code = """
from fastapi import FastAPI
app = FastAPI()

@app.get("/api/users/{user_id}", response_model=UserResponse)
def get_user(user_id: int, query: str = None):
    return {"user_id": user_id, "name": "Test"}
"""
    parser = PythonParser("backend/main.py", code)
    routes, models, warnings = parser.parse()
    assert len(routes) == 1
    r = routes[0]
    assert r.path == "/api/users/{user_id}"
    assert r.method == HTTPMethod.GET
    assert r.response_model_name == "UserResponse"
    assert len(r.parameters) == 2
    assert r.parameters[0].name == "user_id"
    assert r.parameters[0].is_required is True
    assert r.parameters[1].name == "query"
    assert r.parameters[1].is_required is False


def test_malformed_python_syntax():
    code = "def broken_code( : invalid"
    parser = PythonParser("backend/broken.py", code)
    routes, models, warnings = parser.parse()
    assert len(warnings) == 1
    assert "Syntax error" in warnings[0]


def test_cross_file_contract_extractor():
    models_code = """
from pydantic import BaseModel
class OrderResponse(BaseModel):
    order_id: int
    amount: float
"""
    routes_code = """
from fastapi import FastAPI
from .models import OrderResponse
app = FastAPI()

@app.post("/api/orders", response_model=OrderResponse)
def create_order():
    pass
"""
    files = {
        "backend/models.py": models_code,
        "backend/main.py": routes_code,
    }
    extractor = ContractExtractor()
    snapshot = extractor.extract_from_files(files)
    assert len(snapshot.routes) == 1
    route = snapshot.routes[0]
    assert route.response_model_name == "OrderResponse"
    assert "order_id" in route.response_fields
    assert "amount" in route.response_fields


def _paths(code):
    routes, _, warnings = PythonParser("backend/routes.py", code).parse()
    return [r.path for r in routes], warnings


def test_router_prefix_is_added_to_the_path():
    code = """
from fastapi import APIRouter
router = APIRouter(tags=["items"], prefix="/api/v1")

@router.get("/items")
def list_items():
    pass

@router.api_route(path="/items/{item_id}", methods=["DELETE"])
def delete_item(item_id: int):
    pass

@router.get("")
def root():
    pass
"""
    assert _paths(code) == (["/api/v1/items", "/api/v1/items/{item_id}", "/api/v1"], [])


@pytest.mark.parametrize(
    "assignment",
    [
        'router = fastapi.APIRouter(prefix="/security")',
        'router: APIRouter = APIRouter(prefix="/security")',
        'router = api = APIRouter(prefix="/security")',
        'from fastapi import APIRouter as Router\nrouter = Router(prefix="/security")',
    ],
)
def test_router_prefix_in_other_assignments(assignment):
    code = f"{assignment}\n@router.get('/posture')\ndef posture(): pass"
    assert _paths(code) == (["/security/posture"], [])


def test_each_route_gets_the_prefix_of_its_own_router():
    code = """
app = FastAPI()
users = APIRouter(prefix="/users")
orders = APIRouter(prefix="/orders")
plain = APIRouter()

@app.get("/health")
def health(): pass

@orders.get("/{order_id}")
def get_order(order_id: int): pass

@users.get("/{user_id}")
def get_user(user_id: int): pass

@plain.get("/version")
def version(): pass

users = APIRouter(prefix="/v2/users")

@users.get("/{user_id}")
def get_user_v2(user_id: int): pass
"""
    assert _paths(code) == (
        ["/health", "/orders/{order_id}", "/users/{user_id}", "/version", "/v2/users/{user_id}"],
        [],
    )


def test_router_prefix_that_is_not_a_plain_string_gives_a_warning():
    code = """
router = APIRouter(prefix=settings.API_PREFIX)

@router.get("/items")
def list_items(): pass
"""
    paths, warnings = _paths(code)
    assert paths == ["/items"]
    assert len(warnings) == 1
    assert "backend/routes.py:2" in warnings[0]
    assert "'router'" in warnings[0]


OTHERS = "class List(BaseModel):\n    entry: str\nclass Page(BaseModel):\n    items: int\n"
USER = "class User(BaseModel):\n    password_hash: str\n"
USER_RESPONSE = "class UserResponse(BaseModel):\n    user_id: int\n"


@pytest.mark.parametrize("models", [USER + USER_RESPONSE, USER_RESPONSE + USER])
@pytest.mark.parametrize(
    "annotation, field",
    [
        ("UserResponse", "user_id"),
        ("schemas.UserResponse", "user_id"),
        ("List[UserResponse]", "user_id"),
        ("list[schemas.UserResponse]", "user_id"),
        ("Optional[UserResponse]", "user_id"),
        ("UserResponse | None", "user_id"),
        ("Dict[str, List['UserResponse']]", "user_id"),
        ("User", "password_hash"),
        ("List[User]", "password_hash"),
        ("UserResponseV2", None),
        ("User.UserList", None),
        ("Literal['User']", None),
        ("Annotated[UserResponse, 'User']", "user_id"),
        ("Page[User]", "items"),
    ],
)
def test_response_model_is_matched_by_its_exact_name(models, annotation, field):
    files = {
        "backend/schemas.py": OTHERS + models,
        "backend/main.py": (
            f"@app.get('/users', response_model={annotation})\ndef users(): pass"
        ),
    }
    route = ContractExtractor().extract_from_files(files).routes[0]
    assert list(route.response_fields) == ([field] if field else [])


@pytest.mark.parametrize("annotation", ["User", "Optional[User]"])
def test_declared_model_wins_over_a_returned_dictionary(annotation):
    files = {
        "backend/schemas.py": USER,
        "backend/main.py": (
            f"@app.get('/me', response_model={annotation})\ndef me():\n    return {{'other': 1}}"
        ),
    }
    route = ContractExtractor().extract_from_files(files).routes[0]
    assert list(route.response_fields) == ["password_hash"]


def test_returned_dictionary_is_kept_when_the_model_is_unknown():
    code = "@app.get('/me', response_model=Missing)\ndef me():\n    return {'other': 1}"
    route = ContractExtractor().extract_from_files({"backend/main.py": code}).routes[0]
    assert list(route.response_fields) == ["other"]


@pytest.mark.parametrize("annotation", ["User", "List[User]"])
def test_model_in_the_same_file_wins_over_a_later_one_with_that_name(annotation):
    route_code = f"@app.get('/me', response_model={annotation})\ndef me(): pass"
    files = {
        "backend/main.py": USER + route_code,
        "backend/other.py": "class User(BaseModel):\n    other: int\n",
    }
    route = ContractExtractor().extract_from_files(files).routes[0]
    assert list(route.response_fields) == ["password_hash"]
