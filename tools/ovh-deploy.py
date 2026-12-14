# Run by .github/workflows/deploy.yml right after `live` moves: sends the files this commit changed to copius.fr's
# server over SFTP, then waits until copius.fr serves this commit. OVH's own Git deploy, asked through its API, was the
# way until deployment 204670 stuck in « doing » on 3 Dec 2026 and OVH refused every deploy after it with a 409 (ticket
# CS17308849, unanswered on 14 Dec); GitHub's webhook before that had been refused since 27 Oct. The site's folder on
# the hosting is still OVH's Git checkout: nothing asks OVH to pull into it any more.
#
# What the server holds is the commit named in DEPLOYED, a file beside the site's folder and outside what it serves;
# without it, FIRST, the last commit OVH's Git deploy put there (its log, 3 Dec). The run diffs that commit against
# this one and, in one SFTP session, puts every added or changed file, then removes every deleted one, then rewrites
# DEPLOYED. A run that stops halfway leaves DEPLOYED on the old commit, so the next run sends the same files again,
# and sending a file twice changes nothing.
# Secrets: OVH_SFTP_USER, OVH_SFTP_PASSWORD (sshpass reads it from the environment, never from the command line).
# The server's host keys are pinned in KNOWN_HOSTS (checked against a Mac that had connected before, 14 Dec 2026).
#
# Once sent, the files the move changed and the front pages are compared with the site: the run is green only when
# every one comes out as committed (a deleted one as a 404 or a redirect) and the full version's data still answers
# 404, once SETTLE has passed, so a deploy that breaks the site or opens the paid files goes red too, and red if one is
# still off WAIT after that.
import http.client, os, pathlib, re, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request

SITE = "https://copius.fr/"
HOST = "ftp.cluster131.hosting.ovh.net"
ROOT = "copius"                                  # the site's folder in the hosting's home
DEPLOYED = "copius-deployed.sha"                 # beside ROOT, so the site never serves it
FIRST = "82bfa131fd330d94dc83a2e5f76f94bef130f2d1"                            # OVH's last Git deploy (deployment 204670 pulled it, 3 Dec 2026)
KNOWN_HOSTS = """\
ftp.cluster131.hosting.ovh.net ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFsQKOu5B2nC2z50wCM/7wpKTGrT+yAPTpKqyiUDMvpm
ftp.cluster131.hosting.ovh.net ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAACAQDgthWLAxOwq97+Wtohjnlrsv8GjpqBv1doY+fUKBZmafI4g4cPULeB2x0YnnzZUoEUrd8/boJotPk55M7YQLRok/gtNo/sUHvuq3R0ZyaaVMCwSdW+DCtHjmxYSA5hKLZuuowvk+QeXqrYDU+igrgC3acB6o5g4HOFqP4GYrnmG4eP4K51taT2Czp5r4jUMuFSigOHGoLx4VCmchDc1K7xfHEDrq/+WYHi5U2YbNg8ddeLZv5BMLsr+qQgumBSxXRwuYm7eMDMwxmLJFz8yrSq9SBBK5g3x5WpXcYTE+EwEj552KrX6/tmB4ph1IjncUPgsrxKyo1519L2aaxutHvn2WjoKlqwKuKkoFz4i4mjHEzWg82/QurtwPtIfNWlTslotaOqqGbo36uzT1EjpIZz3pkCQppuj345kvWEjkADL9+AijYFEFj29pM4ejYHPNL6fYkmGL0e5AEZaydTseidf4fzpGjIOFTbpMQlfLH/Zi7+g6NMPuzZoFhFU3kB6OCMKRYE80vxRyZy7EtQYgbK6K0b4QtxksTATnO6ICZ6FWyCm/dK0zIO6qt5WTYDX9n/tOir6m+wd8541ouzBlO14B0kNIuTLhzaQ661qziUCyCl0M+pK2HAxUX8Fh4mxWpjXnU2oQX5iHhy4LLxdoTDLfqXa+RJQ2b5SHG+bSEF1Q==
"""
MAX_FILES = 20000                                # far above a full rebuild (about 4,000 pages); above it, stop
WAIT, SETTLE, EVERY = 12 * 60, 60, 15
LOOK = 12
# What the site never serves as is: .htaccess answers 404 for tools/, docs/ and any name starting with . or _ at any
# depth, and the PHP under api/ is not what the site sends.
NOT_SERVED = ("tools/", "docs/", "api/")
# api/card.php answers social/'s and social/en/'s cards only on their days (.htaccess); social/reels/ is served as committed.
CARD = re.compile(r"social/(en/)?[a-z0-9-]+(\.2)?\.jpg")
# js/ answers 404 for anything else, the full version's data above all (.htaccess, PUBLISHED_JS in tools/validate.js).
PUBLIC_JS = ("js/app.js", "js/i18n.js", "js/photos.js", "js/page.js", "js/free.js", "js/data-techniques.js", "js/smooth.js")
# One of each family of those files, asked every run: if one answers, paid content is public.
LOCKED = ("js/data-meat.js", "js/trios-premium.js", "js/plate.js")
# No .mp4: a reel is 12 MB on every pass, and social/reels.json and the covers land with it.
SERVED = (".html", ".css", ".js", ".xml", ".json", ".txt", ".svg", ".png", ".jpg", ".webp", ".ico", ".pdf", ".woff2")
# Loaded on every visit, and rewritten by every version bump.
FRONT = ("index.html", "atlas.html", "css/style.css", "js/app.js", "js/i18n.js", "service-worker.js")
# A network blip, a connection cut mid-answer included: http.client's errors are not OSErrors.
NET = (urllib.error.URLError, OSError, http.client.HTTPException)


class NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *args):   # a retired page's redirect would read as its target's bytes
        return None


def git(*args):
    return subprocess.run(("git",) + args, stdout=subprocess.PIPE, check=True).stdout   # git's errors reach the log


def sftp(batch, known):
    """One SFTP session running `batch`; its output, or a RuntimeError naming the step that failed."""
    with tempfile.NamedTemporaryFile("w", suffix=".sftp", delete=False) as f:
        f.write(batch)
    r = subprocess.run(["sshpass", "-e", "sftp", "-b", f.name, "-o", "BatchMode=no", "-o", "StrictHostKeyChecking=yes",
                        "-o", "UserKnownHostsFile=" + known, "-o", "ConnectTimeout=30", "-o", "ServerAliveInterval=15",
                        "%s@%s" % (os.environ["OVH_SFTP_USER"], HOST)],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=15 * 60)
    os.unlink(f.name)
    if r.returncode:
        tail = [l for l in r.stdout.splitlines() if l and not l.startswith("sftp>")][-3:]
        raise RuntimeError("SFTP stopped (exit %d): %s" % (r.returncode, " | ".join(tail) or "no message"))
    return r.stdout


def q(path):
    if any(c in path for c in '"\n\\'): raise RuntimeError("a file name this run cannot quote: %r" % path)
    return '"%s"' % path


def send(known):
    """Sends what changed since the server's commit; returns that commit."""
    with tempfile.TemporaryDirectory() as tmp:
        sftp('-get %s %s\n' % (DEPLOYED, q(tmp + "/d")), known)                  # '-': a missing file is not an error
        p = pathlib.Path(tmp, "d")
        base = p.read_text().strip() if p.exists() else FIRST
    if not re.fullmatch(r"[0-9a-f]{40}", base): raise RuntimeError("%s holds no full commit id" % DEPLOYED)
    head = git("rev-parse", "HEAD").decode().strip()
    if base == head:
        print("the server already holds %s" % head[:11]); return base
    # Only the trees are needed to list names, so the base commit comes without its 870 MB of file contents.
    git("fetch", "-q", "--depth=1", "--filter=blob:none", "--no-tags", "origin", base)
    out = git("diff", "-z", "--name-status", "--no-renames", base, "HEAD").decode().split("\0")
    pairs = list(zip(out[0::2], out[1::2]))
    put = [n for s, n in pairs if s[0] in "AMT"]
    gone = [n for s, n in pairs if s[0] == "D"]
    if len(put) + len(gone) > MAX_FILES: raise RuntimeError("%d files to send: more than %d, stopped" % (len(put) + len(gone), MAX_FILES))
    new = [n for s, n in pairs if s[0] == "A"]                                  # a changed file's folder exists
    dirs = sorted({"/".join(n.split("/")[:k]) for n in new for k in range(1, n.count("/") + 1)})
    lines = ["-mkdir %s" % q(ROOT + "/" + d) for d in dirs]
    lines += ["put %s %s" % (q(n), q(ROOT + "/" + n)) for n in put]
    lines += ["-rm %s" % q(ROOT + "/" + n) for n in gone]
    with tempfile.NamedTemporaryFile("w", delete=False) as f:
        f.write(head + "\n")
    lines += ["put %s %s" % (q(f.name), DEPLOYED)]                              # last: only a full send moves it
    print("sending %s..%s: %d files put, %d removed" % (base[:11], head[:11], len(put), len(gone)))
    sftp("\n".join(lines) + "\n", known)
    os.unlink(f.name)
    return base


def fetch(path):
    # The site's bytes, its error status, or None on a network blip. A fresh query every time, and no-cache, so that
    # no cache between here and the site answers with what it kept from an earlier fetch.
    url = SITE + urllib.parse.quote(path[:-len("index.html")] if path.endswith("index.html") else path)
    req = urllib.request.Request(url + "?deploy=%d" % time.time_ns(), headers={"Cache-Control": "no-cache"})
    try:
        with urllib.request.build_opener(NoRedirect).open(req, timeout=20) as r:
            return r.read()
    except urllib.error.HTTPError as e:
        return e.code
    except NET:
        return None   # a network blip: the next pass asks again


def committed(path):
    if not os.path.isfile(path):
        return 404   # deleted by the move: the site must stop serving it
    with open(path, "rb") as f:
        return f.read()


def served(path):
    if path.startswith(NOT_SERVED) or CARD.fullmatch(path) or any(part[0] in "._" for part in path.split("/")):
        return False
    return path in PUBLIC_JS if path.startswith("js/") else path.endswith(SERVED)


def landed(path, got):
    want = expected[path]
    return got == want or (want == 404 and isinstance(got, int) and 300 <= got < 400)


def files(base):
    # What the send changed, bounded: LOOK files first to last, then the front pages and the locked files.
    names = [os.fsdecode(n) for n in git("diff", "-z", "--name-only", "--no-renames", base, "HEAD").split(b"\0")]
    moved = [p for p in names if p and served(p)]
    if not moved:
        print("::warning::this send changed no file the run can compare: green only means the site still answers")
    picks = moved
    if len(moved) > LOOK:
        print("%d changed files, comparing %d from first to last" % (len(moved), LOOK))
        picks = [moved[i * (len(moved) - 1) // (LOOK - 1)] for i in range(LOOK)]
    return {**{p: committed(p) for p in picks + [p for p in FRONT if p not in picks]}, **{p: 404 for p in LOCKED}}


try:
    if not (os.environ.get("OVH_SFTP_USER") and os.environ.get("SSHPASS")):
        raise RuntimeError("the OVH_SFTP_USER and OVH_SFTP_PASSWORD secrets are not set, so nothing was sent")
    with tempfile.NamedTemporaryFile("w", delete=False) as kh:
        kh.write(KNOWN_HOSTS)
    base = send(kh.name)
    expected = files(base)
except (RuntimeError, subprocess.CalledProcessError, subprocess.TimeoutExpired, OSError) as e:
    print("::error::" + str(e))
    sys.exit(1)

sent = time.time()
while True:
    last = {p: fetch(p) for p in expected}
    pending = [p for p in expected if not landed(p, last[p])]
    waited = time.time() - sent
    if (not pending and waited >= SETTLE) or waited > WAIT:
        break
    time.sleep(EVERY)
if pending:
    def says(p):
        r = last[p]
        if r is None or isinstance(r, int):
            return "no answer" if r is None else "HTTP %d" % r
        return "the file itself, not a 404" if expected[p] == 404 else "another copy"
    print("::error::%d minutes after the send, copius.fr still answers %s" % (
        WAIT // 60, ", ".join("%s with %s" % (p, says(p)) for p in pending)))
    sys.exit(1)
print("copius.fr serves this commit's " + ", ".join(expected))
