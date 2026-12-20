import enum
from typing import Annotated, Any, Literal

from pydantic import BeforeValidator, Field, create_model

from anyface.output import to_jsonable
from anyface.spec import FunctionSpec, Param, convert_value

JSON_TYPES = {"str": str, "int": int, "float": float, "bool": bool, "path": str, "decimal": str, "uuid": str}


def choice_type(param: Param) -> Any:
    values = tuple(choice.name if isinstance(choice, enum.Enum) else choice for choice in param.choices)
    return Literal[values]


def temporal_type(param: Param, kind: str) -> Any:
    # The same converter as every other interface, so a date list rejects a datetime
    # and a datetime list accepts the "Z" suffix that plain pydantic parsing would too,
    # but with anyface's error message naming the parameter.
    return Annotated[param.base_type, BeforeValidator(lambda value: convert_value(value, kind, param.name))]


def json_type(param: Param) -> Any:
    if param.kind == "model":
        # A nested JSON object with one property per field, checked like any other input.
        fields = {field.name: (json_field(field), json_default(field)) for field in param.fields}
        base = create_model(param.base_type.__name__, **fields)
    elif param.kind == "choice":
        base = choice_type(param)
    elif param.kind == "list":
        if param.item_kind == "choice":
            base = list[choice_type(param)]
        elif param.item_kind in ("date", "datetime"):
            base = list[temporal_type(param, param.item_kind)]
        else:
            base = list[JSON_TYPES[param.item_kind]]
    elif param.kind == "dict":
        base = dict[str, JSON_TYPES[param.item_kind]]
    elif param.kind in ("date", "datetime"):
        base = temporal_type(param, param.kind)
    else:
        base = JSON_TYPES[param.kind]
    return base | None if param.optional else base


def json_default(param: Param) -> Any:
    if param.required:
        return ...
    if param.kind in ("date", "datetime"):
        return param.default
    # Defaults go into the JSON schema as they are, so Path, Decimal, UUID and Enum values become plain strings.
    return to_jsonable(param.default)


def json_field(param: Param) -> Any:
    # A model's default is stored as a plain dict; validating it turns it into the nested model,
    # so it is serialized without warnings.
    validate_default = param.kind == "model" and not param.required
    return Annotated[json_type(param), Field(description=param.help or None, validate_default=validate_default)]


def convert_arguments(spec: FunctionSpec, arguments: dict[str, Any]) -> dict[str, Any]:
    values = {}
    for param in spec.params:
        if param.name not in arguments:
            continue
        value = arguments[param.name]
        values[param.name] = None if value is None else param.convert(value)
    return values
