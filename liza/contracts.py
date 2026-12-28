"""Закрытый контракт JSON. Сначала проверяем схему целиком, затем данные."""
from .data import encode

KINDS = {"int": (int,), "number": (int, float), "bool": (bool,),
         "string": (str,), "list": (list,), "object": (dict,), "null": (type(None),)}


def prepare(schema):
    if isinstance(schema, str) and schema.removeprefix("?") in KINDS:
        return schema
    if isinstance(schema, list) and len(schema) == 1:
        return [prepare(schema[0])]
    if isinstance(schema, dict):
        fields = {}
        for key, rule in schema.items():
            field = key.removesuffix("?")
            if not field or "?" in field or field in fields:
                raise ValueError("Некорректный или повторный ключ контракта")
            fields[field] = (key.endswith("?"), prepare(rule))
        return fields
    raise ValueError("Некорректный контракт JSON")


def mismatch(value, schema, path):
    if isinstance(schema, dict):
        if isinstance(value, dict):
            for key in value:
                if key not in schema:
                    return {"code": "unknown_field", "path": path + [key]}
            for key, (optional, rule) in schema.items():
                if key not in value:
                    if optional:
                        continue
                    return {"code": "required", "path": path + [key]}
                error = mismatch(value[key], rule, path + [key])
                if error:
                    return error
            return None
        expected = "object"
    elif isinstance(schema, list):
        if isinstance(value, list):
            for index, item in enumerate(value):
                error = mismatch(item, schema[0], path + [index])
                if error:
                    return error
            return None
        expected = "list"
    else:
        if value is None and schema.startswith("?"):
            return None
        if type(value) in KINDS[schema.removeprefix("?")]:
            return None
        expected = schema
    return {"code": "type", "path": path, "expected": expected}


def json_check(value, schema):
    encode(value)
    return mismatch(value, prepare(schema), [])
