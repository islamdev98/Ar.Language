import sys, json
from ar_lang import keywords as k, runtime
from ar_lang.frontend import analyze_source
sys.stdin.reconfigure(encoding="utf-8-sig"); sys.stdout.reconfigure(encoding="utf-8")
if sys.argv[1] == "meta":
    out = {"keywords": {**k.KEYWORDS, "أو": "or"}, "attrs": k.ATTR_MAP, "modules": k.MODULE_MAP,
           "builtins": {n: (getattr(getattr(runtime, n), "__doc__", "") or "") if callable(getattr(runtime, n)) else "" for n in runtime.__all__}}
else:
    r = analyze_source(sys.stdin.read(), sys.argv[2])
    out = [{"code": d.code, "message": d.message, "hint": d.hint, "severity": d.severity, "line": d.line,
            "col": d.col, "endLine": d.end_line, "endCol": d.end_col} for d in r.diagnostics]
print(json.dumps(out, ensure_ascii=False))
