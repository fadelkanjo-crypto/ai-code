"""AI Code 0.1.0 — private prototype. Concept: Fadel Alkanjo (فاضل كنجو)."""
import argparse
import json
import re
import sys
from dataclasses import dataclass

MAX_SOURCE = 16_384
MAX_TOKENS = 2_048
MAX_TEXT = 4_096
MAX_INT = (1 << 63) - 1
TYPE = re.compile(r"int|text|bool")
TOKEN = re.compile(r'(?P<ws>\s+)|(?P<comment>//[^\n]*)|(?P<text>"(?:[^"\\\r\n]|\\["\\/bfnrt]|\\u[0-9a-fA-F]{4})*")|(?P<int>[0-9]+)|(?P<name>[a-zA-Z_][a-zA-Z_0-9]*)|(?P<symbol>[(){};,+*=\-])')
RESERVED = {"void", "int", "text", "bool", "secret", "final", "return", "true", "false", "print", "main"}

class Rejected(Exception):
    """Phase-tagged diagnostic; never includes source text or values."""
    def __init__(self, code, line=0):
        self.code = code
        self.line = line
        super().__init__(f"{code}" + (f" at line {line}" if line else ""))

@dataclass(frozen=True)
class Token:
    kind: str
    value: str
    line: int

@dataclass(frozen=True)
class Expr:
    op: str
    arg: object
    children: tuple
    line: int

@dataclass(frozen=True)
class Stmt:
    op: str
    name: str
    expr: Expr
    line: int
    secret: bool = False

@dataclass(frozen=True)
class Fun:
    name: str
    params: tuple
    result: tuple
    body: tuple
    line: int

def tokenize(source):
    if len(source) > MAX_SOURCE:
        raise Rejected("E_SOURCE_LIMIT")
    out = []
    pos, line = 0, 1
    while pos < len(source):
        m = TOKEN.match(source, pos)
        if not m:
            raise Rejected("E_TOKEN", line)
        s = m.group()
        if m.lastgroup not in ("ws", "comment"):
            out.append(Token(m.lastgroup, s, line))
            if len(out) > MAX_TOKENS:
                raise Rejected("E_TOKEN_LIMIT", line)
        line += s.count("\n")
        pos = m.end()
    return out + [Token("eof", "", line)]

class Parser:
    def __init__(self, tokens):
        self.tokens, self.i = tokens, 0
    def peek(self):
        return self.tokens[self.i]
    def take(self, value=None):
        t = self.peek()
        if t.kind == "eof" or (value is not None and t.value != value):
            raise Rejected("E_SYNTAX", t.line)
        self.i += 1
        return t
    def match(self, value):
        if self.peek().value == value:
            self.take(value)
            return True
        return False
    def name(self, allow_main=False):
        t = self.take()
        if t.kind != "name" or (t.value in RESERVED and not (allow_main and t.value == "main")):
            raise Rejected("E_NAME", t.line)
        return t
    def dtype(self, allow_void=False):
        secret = self.match("secret")
        t = self.take()
        if not TYPE.fullmatch(t.value) and not (allow_void and t.value == "void" and not secret):
            raise Rejected("E_TYPE", t.line)
        return (t.value, secret)
    def functions(self):
        out = []
        while self.peek().kind != "eof":
            result = self.dtype(True)
            ident = self.name(True)
            self.take("(")
            params = []
            if self.peek().value != ")":
                while True:
                    dtype = self.dtype()
                    params.append((self.name().value, dtype))
                    if not self.match(","):
                        break
            self.take(")")
            self.take("{")
            body = []
            while self.peek().value != "}":
                body.append(self.statement())
            self.take("}")
            out.append(Fun(ident.value, tuple(params), result, tuple(body), ident.line))
        return tuple(out)
    def statement(self):
        t = self.take()
        if t.value == "final":
            secret = self.match("secret")
            name = self.name().value
            self.take("=")
            result = Stmt("bind", name, self.expression(), t.line, secret)
        elif t.value == "return":
            result = Stmt("return", "", self.expression(), t.line)
        elif t.value == "print":
            self.take("(")
            result = Stmt("print", "", self.expression(), t.line)
            self.take(")")
        else:
            raise Rejected("E_STATEMENT", t.line)
        self.take(";")
        return result
    def expression(self, depth=0, min_prec=0):
        if depth > 40:
            raise Rejected("E_DEPTH", self.peek().line)
        t = self.take()
        if t.kind == "int":
            if len(t.value) > 19 or int(t.value) > MAX_INT:
                raise Rejected("E_INTEGER_LIMIT", t.line)
            left = Expr("int", int(t.value), (), t.line)
        elif t.kind == "text":
            v = json.loads(t.value)
            if len(v) > MAX_TEXT or any(ord(c) < 32 or 127 <= ord(c) < 160 or 0xD800 <= ord(c) <= 0xDFFF for c in v):
                raise Rejected("E_TEXT_LIMIT", t.line)
            left = Expr("text", v, (), t.line)
        elif t.value in ("true", "false"):
            left = Expr("bool", t.value == "true", (), t.line)
        elif t.value == "(":
            left = self.expression(depth + 1)
            self.take(")")
        elif t.kind == "name" and t.value not in RESERVED:
            if self.match("("):
                xs = []
                if self.peek().value != ")":
                    while True:
                        xs.append(self.expression(depth + 1))
                        if not self.match(","):
                            break
                self.take(")")
                left = Expr("call", t.value, tuple(xs), t.line)
            else:
                left = Expr("load", t.value, (), t.line)
        else:
            raise Rejected("E_EXPRESSION", t.line)
        precs = {"+": 1, "-": 1, "*": 2}
        n = 0
        while (p := precs.get(self.peek().value, -1)) >= min_prec:
            n += 1
            if n > 40:
                raise Rejected("E_DEPTH", self.peek().line)
            op = self.take()
            left = Expr(op.value, None, (left, self.expression(depth + 1, p + 1)), op.line)
        return left

def fits(actual, expected):
    return actual[0] == expected[0] and (not actual[1] or expected[1])

def compile_program(source):
    functions = Parser(tokenize(source)).functions()
    checked = {}
    for f in functions:
        if len(checked) >= 30:
            raise Rejected("E_FUNCTION_LIMIT", f.line)
        if f.name in checked:
            raise Rejected("E_DUPLICATE", f.line)
        env = dict(f.params)
        if len(env) != len(f.params):
            raise Rejected("E_DUPLICATE", f.line)
        returned = False
        def infer(e, depth=0):
            if depth > 60:
                raise Rejected("E_DEPTH", e.line)
            if e.op in ("int", "text", "bool"):
                return (e.op, False)
            if e.op == "load":
                if e.arg not in env:
                    raise Rejected("E_UNBOUND", e.line)
                return env[e.arg]
            if e.op == "call":
                g = checked.get(e.arg)
                if g is None or g.result[0] == "void":
                    raise Rejected("E_CALL_DENIED", e.line)
                if len(g.params) != len(e.children):
                    raise Rejected("E_ARITY", e.line)
                for node, (_, expected) in zip(e.children, g.params):
                    if not fits(infer(node, depth + 1), expected):
                        raise Rejected("E_ARGUMENT_FLOW", e.line)
                return g.result
            a, b = [infer(x, depth + 1) for x in e.children]
            if a[0] != b[0] or (a[0] != "int" and not (a[0] == "text" and e.op == "+")):
                raise Rejected("E_OPERATOR_TYPE", e.line)
            return (a[0], a[1] or b[1])
        for s in f.body:
            if returned:
                raise Rejected("E_UNREACHABLE", s.line)
            t = infer(s.expr)
            if s.op == "bind":
                if s.name in env:
                    raise Rejected("E_DUPLICATE", s.line)
                env[s.name] = (t[0], t[1] or s.secret)
            elif s.op == "print" and t[1]:
                raise Rejected("E_SECRET_OUTPUT", s.line)
            elif s.op == "return":
                if not fits(t, f.result):
                    raise Rejected("E_RETURN_FLOW", s.line)
                returned = True
        if f.result[0] != "void" and not returned:
            raise Rejected("E_RETURN_REQUIRED", f.line)
        checked[f.name] = f
    main = checked.get("main")
    if main is None or main.result != ("void", False) or main.params:
        raise Rejected("E_ENTRYPOINT")
    return checked

def run(source):
    checked = compile_program(source)
    output = []
    fuel = 8_192
    def call(f, args):
        nonlocal fuel
        env = dict(zip((name for name, _ in f.params), args))
        def evaluate(e):
            nonlocal fuel
            fuel -= 1
            if fuel < 0:
                raise Rejected("E_RUNTIME_BUDGET", e.line)
            if e.op in ("int", "text", "bool"):
                return e.arg
            if e.op == "load":
                return env[e.arg]
            if e.op == "call":
                return call(checked[e.arg], [evaluate(x) for x in e.children])
            a, b = [evaluate(x) for x in e.children]
            v = a + b if e.op == "+" else a - b if e.op == "-" else a * b
            if (type(v) is int and not (-MAX_INT - 1 <= v <= MAX_INT)) or (isinstance(v, str) and len(v) > MAX_TEXT):
                raise Rejected("E_VALUE_LIMIT", e.line)
            return v
        for s in f.body:
            v = evaluate(s.expr)
            if s.op == "return":
                return v
            if s.op == "bind":
                env[s.name] = v
            if s.op == "print":
                if len(output) >= 40:
                    raise Rejected("E_OUTPUT_LIMIT", s.line)
                output.append(str(v).lower() if type(v) is bool else str(v))
    try:
        call(checked["main"], [])
    except RecursionError:
        raise Rejected("E_RUNTIME_DEPTH") from None
    return output

def main():
    ap = argparse.ArgumentParser(description="AI Code — private prototype")
    ap.add_argument("action", choices=["check", "run"])
    ap.add_argument("source")
    ns = ap.parse_args()
    try:
        with open(ns.source, "rb") as reader:
            raw = reader.read(MAX_SOURCE + 1)
        if len(raw) > MAX_SOURCE:
            raise Rejected("E_SOURCE_LIMIT")
        source = raw.decode("utf-8")
        if ns.action == "check":
            compile_program(source)
            print("OK")
        else:
            for line in run(source):
                print(line)
    except (UnicodeError, OSError):
        print("E_INPUT", file=sys.stderr)
        return 2
    except Rejected as err:
        print(err, file=sys.stderr)
        return 2
    return 0

if __name__ == "__main__":
    sys.exit(main())
