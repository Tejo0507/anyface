# Supported types

| Type hint | CLI | Web form | REST API and MCP |
| --- | --- | --- | --- |
| `str`, `int`, `float` | value | text or number box | string, integer, number |
| `bool` | `--flag` / `--no-flag` | checkbox | boolean |
| `Path` | file path | file upload | string path |
| `datetime.date` | `2026-12-08` | date picker | string (`date`) |
| `datetime.datetime` | `2026-12-08T14:30:00Z` | local date and time picker | string (`date-time`) |
| `Decimal`, `UUID` | value | text box | string |
| `Literal["a", "b"]` or an `Enum` | one of the choices | dropdown | enum |
| `list[str]`, `list[int]`, `list[float]` | several values | one item per line | array |
| `list[Literal[...]]`, `list[Enum]` | several choices | one checkbox per choice | array of enum |
| `list[date]`, `list[datetime]` | several values | one item per line | array of string (`date` / `date-time`) |
| `list[Path]` | several paths | multi-file upload | array of paths |
| `tuple[X, ...]`, `set[X]`, `frozenset[X]` | like a list | like a list | array |
| `dict[str, X]` with `X` as `str`, `int`, `float` or `bool` | `--labels key=value`, repeated | one `key=value` per line | object |
| a dataclass or Pydantic model | `--size-width` per field | grouped fields | object |
| `X | None` or `Optional[X]` | optional | optional | nullable |

Parameters without a type hint are treated as `str`, or take the type of their default value. `async def` functions work in every interface. An unsupported type gives a clear error when the function is registered, naming the parameter and its type.

## Lists, tuples and sets

Tuples and sets take the same values as a list, and the function gets back the type it asked for, so a `set[str]` drops repeated items. Fixed-length tuples such as `tuple[int, int]` are not supported yet.

## Mappings

A `dict[str, X]` parameter takes `key=value` pairs on the command line (`--labels env=prod team=data`, or `--labels env=prod --labels team=data`) and one pair per line in the web form. The REST API and MCP take a JSON object. Each value is converted to `X`, and only the first `=` splits a pair, so a value may contain `=`. A plain `dict` means `dict[str, str]`.

## Dates and times

Datetimes are passed on with or without a timezone, as given. The web picker has no timezone, so it starts blank for a timezone-aware default, and a blank field uses that default.

## Dataclasses and Pydantic models

A dataclass or Pydantic model parameter gets one input per field, and the function receives an instance of it:

```python
@dataclass
class Size:
    width: Annotated[int, "Width in pixels."]
    height: int = 600

@anyface
def resize(image: Path, size: Size) -> Path: ...
```

On the command line each field is an option named after the parameter (`--size-width 800 --size-height 400`), the web form groups the fields under the parameter's name, and the REST API and MCP take a nested object (`{"size": {"width": 800}}`). Defaults come from the class, or from a default instance such as `size: Size = Size(800, 600)`. Pydantic validators and `__post_init__` checks run as usual, and their errors are shown like any other input error. Fields can use every type in the table except another model.

## Return values

Anything JSON can hold is returned as it is: text, numbers, lists and dicts. Dataclasses, Pydantic models, `Path`, `date`, `Decimal`, `UUID` and `Enum` values are turned into their JSON form. A function can return `bytes`, for an image or a PDF made in memory. The CLI writes them as they are when the output is redirected, the web form offers them as a download, and the REST API and MCP send them as base64.

## Help text

Write help text with `Annotated`:

```python
def resize(width: Annotated[int, "New width in pixels."] = 800): ...
```

`Annotated[int, Field(description="...")]` from pydantic and `Annotated[int, Doc("...")]` from `typing_extensions` work too, and a plain string wins if a parameter has both.

Or keep the docstrings you already have. Google and NumPy styles both work. The first paragraph becomes the function's description, and the `Args:` or `Parameters` section gives each parameter its help text.
