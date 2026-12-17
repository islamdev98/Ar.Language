import sys, json, re
sys.path.insert(0, "python")
from ar_lang import keywords as k, runtime
b, e = r"(?<![\p{L}\p{M}\p{N}_])", r"(?![\p{L}\p{M}\p{N}_])"
alt = lambda ws: b + "(" + "|".join(sorted(map(re.escape, ws), key=len, reverse=True)) + ")" + e
kw = dict(k.KEYWORDS)
consts = [a for a, v in kw.items() if v in ("True", "False", "None")]
other = [a for a in kw if a not in consts] + ["أو", "او", "استيراد", "استورد"]
g = {"name": "ar", "scopeName": "source.ar", "patterns": [
 {"match": "#.*$", "name": "comment.line.ar"},
 {"begin": "(\"\"\"|''')", "end": "\\1", "name": "string.quoted.triple.ar"},
 {"begin": "([\"'])", "end": "\\1|$", "name": "string.quoted.ar", "patterns": [{"match": r"\\.", "name": "constant.character.escape.ar"}]},
 {"match": r"(دالة|داله)\s+([\p{L}_][\p{L}\p{M}\p{N}_]*)", "captures": {"1": {"name": "storage.type.function.ar"}, "2": {"name": "entity.name.function.ar"}}},
 {"match": r"(فئة|صنف)\s+([\p{L}_][\p{L}\p{M}\p{N}_]*)", "captures": {"1": {"name": "storage.type.class.ar"}, "2": {"name": "entity.name.type.class.ar"}}},
 {"match": alt(consts), "name": "constant.language.ar"},
 {"match": alt(other), "name": "keyword.control.ar"},
 {"match": alt(runtime.__all__), "name": "support.function.ar"},
 {"match": b + r"\d+(\.\d+)?" + e, "name": "constant.numeric.ar"}]}
json.dump(g, open("syntaxes/ar.json", "w", encoding="utf-8"), ensure_ascii=False)
