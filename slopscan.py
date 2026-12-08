#!/usr/bin/env python3
"""slopscan - static analysis for common Python code smells.

Reads a directory, never executes the code. Returns a JSON-able dict.
"""
import ast, json, os, re, sys
from collections import Counter, defaultdict

SKIP_DIRS = {".git", ".hg", "node_modules", "venv", ".venv", "__pycache__", "build", "dist", ".tox", ".mypy_cache"}
MAX_FILE = 600_000
DISPATCH_PREFIX = ("watch_", "on_", "action_", "visit_", "test_", "setup_", "teardown_", "compose_", "render_")


def collect(root):
    out = []
    for dirpath, dirnames, filenames in os.walk(root):
        dirnames[:] = [d for d in dirnames if d not in SKIP_DIRS and not d.startswith(".")]
        for fn in filenames:
            if not fn.endswith(".py"):
                continue
            p = os.path.join(dirpath, fn)
            try:
                if os.path.getsize(p) > MAX_FILE:
                    continue
                with open(p, encoding="utf-8", errors="replace") as f:
                    out.append((os.path.relpath(p, root), f.read()))
            except OSError:
                continue
    return out


def body_len(node):
    """Number of source lines in a function body, excluding the docstring."""
    body = list(node.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    if not body:
        return 0, 0
    first = min(getattr(n, "lineno", node.lineno) for n in body)
    last = max(getattr(n, "end_lineno", getattr(n, "lineno", first)) or first for n in body)
    return last - first + 1, len(body)


def doc_len(node):
    if node.body and isinstance(node.body[0], ast.Expr) and isinstance(getattr(node.body[0], "value", None), ast.Constant) \
            and isinstance(node.body[0].value.value, str):
        d = node.body[0]
        return (getattr(d, "end_lineno", d.lineno) or d.lineno) - d.lineno + 1
    return 0


def norm(node):
    body = list(node.body)
    if body and isinstance(body[0], ast.Expr) and isinstance(getattr(body[0], "value", None), ast.Constant) \
            and isinstance(body[0].value.value, str):
        body = body[1:]
    return ast.dump(ast.Module(body=body, type_ignores=[]), annotate_fields=False)


def scan(root):
    files = collect(root)
    ident = Counter()
    for _, text in files:
        ident.update(re.findall(r"[A-Za-z_]\w*", text))

    findings = []
    dupes = defaultdict(list)
    total_lines = 0
    parsed = 0

    for rel, text in files:
        total_lines += text.count("\n") + 1
        try:
            tree = ast.parse(text)
        except SyntaxError:
            continue
        parsed += 1
        lines = text.split("\n")

        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                name = node.name
                bl, stmts = body_len(node)
                dl = doc_len(node)
                # docstring longer than the code it describes
                if dl >= 6 and dl > bl + 2:
                    findings.append({"type": "docstring_bloat", "file": rel, "line": node.lineno,
                                     "name": name, "detail": f"{dl} docstring lines for {bl} lines of body"})
                # unreferenced private helper
                if name.startswith("_") and not name.startswith("__") \
                        and not name.startswith(DISPATCH_PREFIX) and ident[name] == 1 and stmts >= 1:
                    findings.append({"type": "unreferenced_private", "file": rel, "line": node.lineno,
                                     "name": name, "detail": f"name appears once in the repository ({bl} lines)"})
                # duplicate body
                if bl >= 6:
                    dupes[norm(node)].append((rel, node.lineno, name, bl))
            elif isinstance(node, ast.ExceptHandler):
                if len(node.body) == 1 and isinstance(node.body[0], ast.Pass):
                    kind = "bare except" if node.type is None else ast.unparse(node.type) if hasattr(ast, "unparse") else "except"
                    findings.append({"type": "swallowed_exception", "file": rel, "line": node.lineno,
                                     "name": kind, "detail": "exception caught and discarded with pass"})
            elif isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                pass

        # mutable default arguments
        for node in ast.walk(tree):
            if isinstance(node, (ast.FunctionDef, ast.AsyncFunctionDef)):
                for d in list(node.args.defaults) + [x for x in node.args.kw_defaults if x is not None]:
                    if isinstance(d, (ast.List, ast.Dict, ast.Set)):
                        findings.append({"type": "mutable_default", "file": rel, "line": node.lineno,
                                         "name": node.name, "detail": "mutable default argument"})

    dup_groups = 0
    for key, group in dupes.items():
        if len(group) < 2:
            continue
        dup_groups += 1
        first = group[0]
        for rel, line, name, bl in group[1:]:
            findings.append({"type": "duplicate_body", "file": rel, "line": line, "name": name,
                             "detail": f"identical to {first[0]}:{first[1]} ({bl} lines)"})

    counts = Counter(f["type"] for f in findings)
    order = ["duplicate_body", "swallowed_exception", "unreferenced_private", "mutable_default", "docstring_bloat"]
    by_type = defaultdict(list)
    for f in findings:
        by_type[f["type"]].append(f)

    def weight(f):
        is_test = 1 if "test" in f["file"].lower() else 0
        if f["type"] == "docstring_bloat":
            m = re.match(r"(\d+) docstring lines for (\d+)", f["detail"])
            return (is_test, -(int(m.group(1)) - int(m.group(2))) if m else 0)
        return (is_test, 0)

    picked = []
    for t in order:
        picked.extend(sorted(by_type.get(t, []), key=weight)[:25])
    return {
        "files": len(files), "parsed": parsed, "lines": total_lines,
        "counts": dict(counts), "findings": picked, "total_findings": len(findings),
    }


if __name__ == "__main__":
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    root = args[0] if args else "."
    r = scan(root)
    if "--json" in sys.argv:
        print(json.dumps(r))
        raise SystemExit(0)
    print(json.dumps({k: v for k, v in r.items() if k != "findings"}, indent=1))
    for f in r["findings"][:12]:
        print(f'{f["type"]:22} {f["file"]}:{f["line"]:5} {f["name"][:40]:40} {f["detail"]}')
