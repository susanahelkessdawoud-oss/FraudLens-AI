"""Static checks on the notebook: every code cell compiles; no undefined names; definitions precede use."""
import ast, builtins, json, sys
nb = json.load(open(sys.argv[1]))
code = ["".join(c["source"]) for c in nb["cells"] if c["cell_type"] == "code"]
defined = set(dir(builtins)) | {"display", "get_ipython"}
first_def, first_use, errors = {}, {}, 0
for i, src in enumerate(code, 1):
    try:
        tree = ast.parse(src)
    except SyntaxError as e:
        print(f"cell {i}: SYNTAX ERROR {e}"); errors += 1; continue
    local_names = set()
    for n in ast.walk(tree):
        names = []
        if isinstance(n, ast.Name) and isinstance(n.ctx, (ast.Store, ast.Del)): names = [n.id]
        elif isinstance(n, (ast.FunctionDef, ast.ClassDef)): names = [n.name]
        elif isinstance(n, ast.arg): local_names.add(n.arg)
        elif isinstance(n, (ast.Import, ast.ImportFrom)): names = [(a.asname or a.name).split(".")[0] for a in n.names]
        elif isinstance(n, ast.ExceptHandler) and n.name: names = [n.name]
        for x in names:
            defined.add(x); first_def.setdefault(x, i)
    defined |= local_names
    for n in ast.walk(tree):
        if isinstance(n, ast.Name) and isinstance(n.ctx, ast.Load):
            first_use.setdefault(n.id, i)
missing = sorted({(first_use[x], x) for x in first_use if x not in defined})
print(f"{len(code)} code cells parsed, syntax errors: {errors}")
print("undefined names:", missing or "none")
late = sorted((first_use[k], k, v) for k, v in first_def.items() if k in first_use and first_use[k] < v and k not in dir(builtins))
print("used in an earlier cell than the one defining them:", late or "none")
