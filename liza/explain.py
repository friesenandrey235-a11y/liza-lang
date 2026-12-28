"""Профиль инструкций и первые события исполнения без значений программы."""
from collections import Counter
from pathlib import Path


class Explanation:
    def __init__(self):
        self.counts = Counter()
        self.events = []
        self.skipped = 0
        self.depth = 0

    def observe(self, name, ins, stack, depth):
        self.counts[name] += 1
        self.depth = max(self.depth, depth)
        if ins.op not in ("MATCH", "IF_FALSE", "CALL", "INVOKE", "RETURN", "THROW", "NEW"):
            return
        if len(self.events) >= 40:
            self.skipped += 1
            return
        if ins.op == "MATCH":
            event = "выбор ветви match"
        elif ins.op == "IF_FALSE":
            event = "условие истинно" if stack[-1] else "условие ложно"
        elif ins.op in ("CALL", "NEW"):
            event = ("вызов " if ins.op == "CALL" else "создание ") + ins.arg[0]
        else:
            event = {"RETURN": "возврат", "THROW": "исключение", "INVOKE": "вызов по ссылке"}[ins.op]
        file = Path(ins.pos.path).name
        self.events.append(f"{file}:{ins.pos.line} · {name} · {event}")

    def report(self):
        yield from self.events
        if self.skipped:
            yield f"Пропущено событий: {self.skipped}"
        yield f"Инструкций ВМ: {sum(self.counts.values())} · глубина вызовов: {self.depth}"
        for name, count in self.counts.most_common(8):
            yield f"  {name} · {count}"
