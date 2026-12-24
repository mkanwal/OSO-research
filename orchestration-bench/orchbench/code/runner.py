"""Loads the pieces of an answer and calls them. Runs inside the box as `python3 -I -S runner.py`.

It is given inputs and prints outputs. It never knows what is right: that is compared outside.
Job on stdin: {"order": names, the goal first; "call": names to call; "pieces": {name: text};
"stuck": names of pieces that stopped an earlier program and are not loaded again;
"given": {name: [[input, output], ...]}, stand-ins for modules that are taken as right; "inputs": [...]}.
Each line it prints is one JSON list: ["ready"], ["loading", name], ["loaded", name, error],
["out", name, input number, value, error, names of the pieces to blame for it], ["used", name, names]."""
import ast
import json
import os
import sys
import traceback
import types
from functools import lru_cache


@lru_cache(1000)
def read(name, text):
    """The compiled text, and the names of everything it imports."""
    tree = ast.parse(text, f"{name}.py")
    nodes = list(ast.walk(tree))
    names = [a.name for n in nodes if isinstance(n, ast.Import) for a in n.names]
    names += [n.module for n in nodes if isinstance(n, ast.ImportFrom) and n.module]
    return compile(tree, f"{name}.py", "exec"), names


def explain(e):
    try:
        where = [f"  {f.filename}, line {f.lineno}, in {f.name}" for f in traceback.extract_tb(e.__traceback__)
                 if f.filename != __file__]
        return "\n".join([*where[-5:], "".join(traceback.format_exception_only(e)).strip()[-1000:]])
    except BaseException:
        return "an error that cannot be shown"


def as_table(rows):
    return {tuple(xs): tuple(out) for xs, out in rows}


def plain(xs):
    return type(xs) in (tuple, list) and all(type(v) is int for v in xs)


class Program:
    """The pieces, loaded as modules. Every NAME function remembers its results; without that, shared
    dependencies would make the number of calls grow exponentially."""

    def __init__(self, pieces, given, emit=lambda *line: None):
        self.pieces, self.emit = pieces, emit
        self.names = [*pieces, *given]
        self.errors, self.loading = {}, []         # name -> "" or why it does not load
        self.used, self.calling = set(), []        # the calls that are open, outermost first
        self.raised, self.blamed = None, []        # the last error, and the pieces it may come from
        for name, table in given.items():
            self.add(name, self.stand_in(name, table))

    def add(self, name, function):
        module = sys.modules.setdefault(name, types.ModuleType(name))
        setattr(module, name, function)

    def stand_in(self, name, table):
        def call(xs):
            self.used.add(name)
            if tuple(xs) not in table:
                raise LookupError(f"in this check {name} can only be called with the xs that was passed in")
            return table[tuple(xs)]
        return call

    def remember(self, name, function):
        known = {}

        def call(*args, **more):
            self.used.add(name)
            self.calling.append(name)
            xs = args[0] if len(args) == 1 and not more else None
            key = (type(xs), tuple(xs)) if plain(xs) else None      # a list and a tuple are not the same
            try:
                if key in known:
                    return known[key][:]
                result = function(*args, **more)
                # Remembered only if that cannot be noticed: not with other arguments, not a result that can be used
                # up, not when the function changed the list it was given or gave that very list back.
                if key and plain(result) and list(xs) == list(key[1]) and (type(xs) is tuple or result is not xs):
                    known[key] = result[:]
                return result
            except BaseException as e:
                if e is not self.raised:           # the innermost call comes first
                    # Given something else than a series, the piece that called it may be wrong as well.
                    self.raised, self.blamed = e, self.calling[-1:] if key else self.calling[-2:]
                raise
            finally:
                self.calling.pop()
        return call

    def load(self, name):
        """Loads the piece, and first the pieces it imports."""
        if name in self.errors:
            return
        self.loading.append(name)
        self.emit("loading", name)
        try:
            code, imports = read(name, self.pieces[name])
            for other in imports:
                if other in self.loading:
                    raise ImportError(f"{name} and {other} import each other in a circle")
                if other in self.pieces:
                    self.load(other)
                    if self.errors[other]:
                        raise ImportError(f"{other} does not load")
            module = sys.modules[name] = types.ModuleType(name)
            exec(code, module.__dict__)
            if not callable(getattr(module, name, None)):
                raise NameError(f"there is no function {name}")
            self.add(name, self.remember(name, getattr(module, name)))
            self.errors[name] = ""
        except BaseException as e:                 # also sys.exit() in a piece
            sys.modules.pop(name, None)
            self.errors[name] = explain(e)
        self.loading.remove(name)
        self.emit("loaded", name, self.errors[name])

    def call(self, name, xs):
        """(value, error, pieces to blame). A tuple comes back as a list; anything else as its text."""
        try:
            value = getattr(sys.modules[name], name)(xs)
            return list(value) if type(value) in (tuple, list) else repr(value)[:200], "", []
        except BaseException as e:
            return None, explain(e), self.blamed if e is self.raised else []

    def close(self):
        for name in self.names:
            sys.modules.pop(name, None)


def main():
    job = json.loads(sys.stdin.read())
    out = os.fdopen(os.dup(1), "w")
    null = os.open("/dev/null", os.O_RDWR)
    for fd in (0, 1, 2):
        os.dup2(null, fd)

    def emit(*line, dumps=json.dumps, write=out.write, flush=out.flush):
        write(dumps(line, default=repr) + "\n")
        flush()

    emit("ready")
    given = {name: as_table(rows) for name, rows in job["given"].items()}
    program = Program(job["pieces"], given, emit)
    program.errors.update(dict.fromkeys(job["stuck"], "stopped the program"))
    for name in job["order"]:                      # the goal first, so that no other piece can spoil its result
        program.load(name)
        if name in job["call"] and not program.errors[name]:
            program.used.clear()
            for i, xs in enumerate(job["inputs"]):
                try:
                    emit("out", name, i, *program.call(name, tuple(xs)))
                except Exception as e:             # a value that cannot be written down
                    emit("out", name, i, None, explain(e), [name])
            emit("used", name, sorted(program.used))


if __name__ == "__main__":
    main()
