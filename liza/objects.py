"""Модель классов, таблицы методов и проверка типов Liza."""
from dataclasses import dataclass, field
from .frontend import Error

BUILTINS = {"int": int, "float": float, "number": (int, float), "string": str,
            "bool": bool, "list": list, "object": dict, "set": frozenset,
            "void": type(None)}
ACCESS = {"private": 0, "protected": 1, "public": 2}


@dataclass(eq=False)
class Instance:
    kind: str
    fields: dict = field(default_factory=dict)

    def __repr__(self):
        return f"<{self.kind}>"


@dataclass(eq=False)
class Function:
    name: str
    bound: object = None
    captures: dict = field(default_factory=dict)

    def __repr__(self):
        return f"<fn {self.name}>"


@dataclass
class Member:
    owner: str
    node: object

    @property
    def access(self):
        return next(m for m in self.node.mods if m in ACCESS)

    @property
    def key(self):
        return self.owner + "::" + self.node.value[0]


@dataclass
class Layout:
    kind: str
    name: str
    parent: str
    flags: tuple
    ancestors: set = field(default_factory=set)
    fields: dict = field(default_factory=dict)
    methods: dict = field(default_factory=dict)


@dataclass(frozen=True, slots=True)
class Variant:
    kind: str
    name: str

    def __repr__(self):
        return f"{self.kind}::{self.name}"


def valid_type(types, typ, pos, result=False):
    if "|" in typ:
        parts = typ.split("|")
        if len(set(parts)) < len(parts) or "any" in parts or "void" in parts:
            raise Error(pos, f"Некорректное объединение {typ}")
        for part in parts:
            valid_type(types, part, pos)
        return
    base = typ.lstrip("?")
    if base == "void" and (not result or typ != "void"):
        raise Error(pos, "void допустим только для результата")
    if base not in BUILTINS and base not in ("any", "callable") and base not in types:
        raise Error(pos, f"Неизвестный тип {typ}")
    if base in types and types[base].kind == "trait":
        raise Error(pos, "Трейт не является типом значения")


def require(types, value, typ):
    if "|" in typ:
        for part in typ.split("|"):
            try:
                require(types, value, part)
                return
            except TypeError:
                pass
        raise TypeError(f"Ожидался тип {typ}")
    if typ == "any" or (value is None and typ.startswith("?")):
        return
    base = typ.lstrip("?")
    if base == "any":
        return
    if base == "callable":
        ok = isinstance(value, Function)
    elif isinstance(value, Variant):
        ok = value.kind == base
    elif base in BUILTINS:
        expected = BUILTINS[base]
        ok = type(value) in (expected if isinstance(expected, tuple) else (expected,))
    else:
        ok = isinstance(value, Instance) and base in types[value.kind].ancestors
    if not ok:
        actual = value.kind if isinstance(value, (Instance, Variant)) else type(value).__name__
        raise TypeError(f"Ожидался тип {typ}, получен {actual}")


def visible(types, member, caller):
    if member.access == "public" or caller == member.owner:
        return
    if member.access == "protected" and caller and (
            member.owner in types[caller].ancestors or caller in types[member.owner].ancestors):
        return
    raise TypeError(f"{member.access}: нет доступа к члену {member.owner}")


def read_member(types, obj, key, caller):
    layout = types[obj.kind]
    if key in layout.fields:
        visible(types, layout.fields[key], caller)
        if key not in obj.fields:
            raise ValueError(f"Поле {key} не инициализировано")
        return obj.fields[key]
    member = layout.methods.get(key)
    if not member or "static" in member.node.mods or key == "__construct":
        raise ValueError(f"Нет метода {obj.kind}.{key}")
    visible(types, member, caller)
    return Function(member.key, obj)


def write_member(types, obj, key, value, caller):
    if not isinstance(obj, Instance) or key not in types[obj.kind].fields:
        raise ValueError(f"Нет объявленного поля {key}")
    member = types[obj.kind].fields[key]
    visible(types, member, caller)
    require(types, value, member.node.types[0])
    obj.fields[key] = value


def instantiate(types, name, caller):
    layout = types[name]
    obj = Instance(name)
    for key, member in layout.fields.items():
        if member.node.children:
            obj.fields[key] = member.node.children[0].value
        elif member.node.types[0] == "any" or member.node.types[0].startswith("?"):
            obj.fields[key] = None
    ctor = layout.methods.get("__construct")
    if ctor:
        visible(types, ctor, caller)
    return obj, ctor


def check_signature(impl, base):
    n, other = impl.node, base.node
    if base.access == "private":
        raise Error(n.pos, f"Конфликт с private {base.key}")
    if "final" in other.mods:
        raise Error(n.pos, f"Нельзя переопределить final {base.key}")
    if ACCESS[impl.access] < ACCESS[base.access]:
        raise Error(n.pos, f"Сужение видимости {base.key}")
    if (("static" in n.mods) != ("static" in other.mods) or
            ((n.value[0] != "__construct" or "abstract" in other.mods) and n.types != other.types)):
        raise Error(n.pos, f"Несовместимая сигнатура {base.key}")


def link(nodes):
    declarations = {}
    layouts = {}
    for n in nodes:
        if n.op in ("class", "interface", "trait", "enum"):
            name, parent, _ = n.value
            if name in layouts or name in BUILTINS or name in ("any", "callable", "self", "parent"):
                raise Error(n.pos, f"Повтор или занятое имя типа {name}")
            declarations[name] = n
            layouts[name] = Layout(n.op, name, parent, n.mods)
    done, active = set(), set()

    def visit(name, kind, pos):
        layout = layouts.get(name)
        if not layout or layout.kind != kind:
            raise Error(pos, f"Ожидался {kind} {name}")
        if name in done:
            return layout
        if name in active:
            raise Error(pos, f"Цикл наследования: {name}")
        active.add(name)
        n = declarations[name]
        layout.ancestors.add(name)
        if layout.parent:
            base = visit(layout.parent, "class", n.pos)
            if "final" in base.flags:
                raise Error(n.pos, "Нельзя наследовать final класс")
            layout.ancestors.update(base.ancestors)
            layout.fields.update(base.fields)
            layout.methods.update(base.methods)
        required = []
        for interface in n.value[2]:
            contract = visit(interface, "interface", n.pos)
            layout.ancestors.update(contract.ancestors)
            required.extend(contract.methods.values())
        members = []
        for child in n.children:
            if child.op == "use":
                trait = visit(child.value, "trait", child.pos)
                members.extend(m.node for m in (*trait.fields.values(), *trait.methods.values()))
            else:
                members.append(child)
        local = set()
        for child in members:
            field_decl = child.op == "field"
            key = child.value if field_decl else child.value[0]
            if key in local or key in layout.fields or (field_decl and key in layout.methods):
                raise Error(child.pos, f"Конфликт члена {name}.{key}")
            local.add(key)
            member = Member(name, child)
            if field_decl:
                typ = child.types[0]
                valid_type(layouts, typ, child.pos)
                if child.children:
                    default = child.children[0]
                    if default.op != "const":
                        raise Error(child.pos, "Начальное значение поля должно быть литералом")
                    try:
                        require(layouts, default.value, typ)
                    except TypeError as err:
                        raise Error(child.pos, str(err)) from None
                layout.fields[key] = member
                continue
            flags = child.mods
            if kind == "interface" and member.access != "public":
                raise Error(child.pos, "Методы интерфейса должны быть public")
            if "abstract" in flags and ("final" in flags or member.access == "private"):
                raise Error(child.pos, "Недопустимый модификатор абстрактного метода")
            if key == "__construct" and ("static" in flags or child.types[1] not in ("void","any")):
                raise Error(child.pos, "Некорректный конструктор")
            if key in layout.methods:
                check_signature(member, layout.methods[key])
            layout.methods[key] = member
        for contract in required:
            key = contract.node.value[0]
            if key in layout.methods:
                check_signature(layout.methods[key], contract)
            else:
                layout.methods[key] = contract
        if kind == "class" and "abstract" not in layout.flags:
            for m in layout.methods.values():
                if "abstract" in m.node.mods:
                    raise Error(n.pos, f"Не реализован метод {m.key}")
        done.add(name)
        active.remove(name)
        return layout

    for key, node in declarations.items():
        visit(key, node.op, node.pos)
    return layouts
