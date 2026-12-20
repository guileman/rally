#!/usr/bin/env python3
"""Hace que la generación del circuito avance con la pestaña en segundo plano.
Los navegadores frenan setTimeout(0) en pestañas ocultas (a 1 por segundo o peor); MessageChannel no se frena."""
import sys, re
p = sys.argv[1] if len(sys.argv) > 1 else "index.html"
s = open(p, encoding="utf-8").read()
if "function __yb" in s:
    print("ya aplicado"); sys.exit(0)
DEF = ("  function __yb() { return new Promise((r) => { const c = __yb.c || (__yb.c = new MessageChannel()); "
       "(__yb.q || (__yb.q = [], c.port1.onmessage = () => { const f = __yb.q.shift(); f && f(); })); __yb.q.push(r); c.port2.postMessage(0); }); }\n")
reps = [
 ("const yieldNow = () => new Promise((r) => setTimeout(r, 0));", "const yieldNow = () => __yb();"),
 ("var yieldMain = () => new Promise((r) => setTimeout(r, 0));", "var yieldMain = () => __yb();"),
 ("var yieldMain2 = () => new Promise((r) => setTimeout(r, 0));", "var yieldMain2 = () => __yb();"),
 ("if (v & 1) await new Promise((res) => setTimeout(res, 0));", "if (v & 1) await __yb();"),
 ("if ((l & 1) === 1) await new Promise((rr) => setTimeout(rr, 0));", "if ((l & 1) === 1) await __yb();"),
 ("      await new Promise((r) => setTimeout(r, 0));\n      expYieldT = performance.now();", "      await __yb();\n      expYieldT = performance.now();"),
]
n = 0
for a, b in reps:
    c = s.count(a); n += c
    s = s.replace(a, b)
import re as _re
s, k = _re.subn(r"await new Promise\(\((\w+)\) => setTimeout\(\1(?:, 0)?\)\)", "await __yb()", s)
n += k
s, k = _re.subn(r"var nextTick = \(\) => new Promise\(\((\w+)\) => setTimeout\(\1, 0\)\);", "var nextTick = () => __yb();", s)
n += k
anchor = "  var tick = () => new Promise"
assert anchor in s
s = s.replace(anchor, DEF + anchor, 1)
open(p, "w", encoding="utf-8").write(s)
print("reemplazos:", n)
