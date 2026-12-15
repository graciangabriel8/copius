#!/usr/bin/env python3
"""tools/ovh-deploy.py's SFTP batch keeps its order: removals, folders, then each file put under a temporary name and
renamed over the old one, assets before pages, each .htaccess last, the commit marker after everything.
Run: python3 tools/test-ovh-deploy.py   (deploy.yml runs it before any send)"""
import importlib.util, pathlib, sys

spec = importlib.util.spec_from_file_location("d", pathlib.Path(__file__).with_name("ovh-deploy.py"))
d = importlib.util.module_from_spec(spec); spec.loader.exec_module(d)

pairs = [("M", ".htaccess"), ("M", "index.html"), ("A", "i/new/index.html"), ("M", "css/style.css"),
         ("D", "old/page.html"), ("A", "-odd.txt"), ("M", "js/.htaccess"), ("T", "api/x.php")]
phases, n_put, n_gone = d.plan(pairs, "/tmp/marker")
lines = [l for ph in phases for b in ph for l in b]
fail = []
def check(ok, what):
    if not ok: fail.append(what)

ops = [l.split(" ", 1)[0] for l in lines]
check(ops[0] == "-rm" and lines[0] == '-rm "copius/old/page.html"', "removals come first")
check(ops[1:3] == ["-mkdir", "-mkdir"] and '"copius/i/new"' in lines[2], "folders of added files only, parents first")
puts = [l for l in lines if l.startswith("put ")]
targets = [l.split('"')[3] for l in puts]
check(all(t.endswith(d.TMP) for t in targets), "every file goes up under the temporary name")
for k, l in enumerate(lines):
    if l.startswith("put "):
        tmp = l.split('"')[3]
        check(lines[k + 1] == 'rename "%s" "%s"' % (tmp, tmp[:-len(d.TMP)]), "each put is renamed over its file at once: " + tmp)
order = [t[len("copius/"):-len(d.TMP)] for t in targets[:-1]]
check(order.index("css/style.css") < order.index("index.html"), "assets before pages")
check(order[-2:] == [".htaccess", "js/.htaccess"], "each .htaccess after every other file")
check(lines[-2].startswith('put "/tmp/marker" "%s' % d.DEPLOYED) and lines[-1].endswith('"%s"' % d.DEPLOYED), "the marker moves last")
check('put "./-odd.txt"' in "\n".join(lines), "a name starting with - is read as a file, not an option")
check((n_put, n_gone) == (7, 1), "counts")
try:
    d.q('a"b'); fail.append("a quote in a name is refused")
except RuntimeError:
    pass
a = d.argv("b", "k", "u")
check(a.index("BatchMode=no") < a.index("-b"), "BatchMode=no before -b, or password login is off")
many = [("M", "i/%d/index.html" % k) for k in range(100)] + [("M", "css/a.css"), ("M", ".htaccess")]
ph, _, _ = d.plan(many, "/tmp/marker")
check([len(b) for b in ph] == [1, d.LANES, 1], "pages shared between the lanes, assets before them, .htaccess and the marker alone at the end")
check(sorted(l for b in ph[1] for l in b if l[:3] == "put") == sorted('put "./%s" "copius/%s%s"' % (n, n, d.TMP) for _, n in many[:100]), "every page in one lane, once")
print("\n".join("FAIL: " + f for f in fail) or "ovh-deploy plan: ok (%d lines)" % len(lines))
sys.exit(1 if fail else 0)
