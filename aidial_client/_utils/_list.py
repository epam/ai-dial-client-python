from typing import TypeVar

_T = TypeVar("_T")


def flatten_to_list(x: _T | list[_T] | None) -> list[_T] | None:
    if isinstance(x, list) or x is None:
        return x
    return [x]


def intersect_lists(
    x: _T | list[_T] | None, y: _T | list[_T] | None
) -> list[_T] | None:
    match flatten_to_list(x), flatten_to_list(y):
        case (None, None):
            return None
        case (list() as v, None):
            return v
        case (None, list() as v):
            return v
        case (a, b):
            return [elem for elem in a if elem in b]
