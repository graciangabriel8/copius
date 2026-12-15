# Run by .github/workflows/deploy.yml right after `live` moves: sends the files this commit changed to copius.fr's
# server over SFTP, then waits until copius.fr serves this commit. OVH's own Git deploy, asked through its API, was the
# way until deployment 204670 stuck in « doing » on 3 Dec 2026 and OVH refused every deploy after it with a 409 (ticket
# CS17308849, unanswered on 14 Dec); GitHub's webhook before that had been refused since 27 Oct. The site's folder on
# the hosting is still OVH's Git checkout: nothing asks OVH to pull into it any more.
#
# What the server holds is the commit named in DEPLOYED, a file beside the site's folder and outside what it serves;
# when that file does not exist, FIRST, the last commit OVH's Git deploy put there (its log, 3 Dec). The run diffs that
# commit against this one and, in four phases (plan() below): removes the deleted files, so a folder that became a
# file or the reverse never blocks a put; puts every added or changed file under a temporary name and renames it over
# the old one, which OpenSSH's SFTP server does in one step, so no visitor ever gets half a file; LANES sessions share
# the files, since one session sends about two a second and a version bump rewrites 4,000 pages; sends the assets
# before the pages and each .htaccess last, so a page never asks for CSS or JS older than itself and the rules that
# keep the paid data private are never half written; and rewrites DEPLOYED last. A run that stops halfway leaves
# DEPLOYED on the old commit, so the next run sends the same files again, and sending a file twice changes nothing.
# Secrets: OVH_SFTP_USER, OVH_SFTP_PASSWORD (sshpass reads it from the environment, never from the command line).
# The server's host keys are pinned in KNOWN_HOSTS (checked against a Mac that had connected before, 14 Dec 2026).
# tools/test-ovh-deploy.py checks plan()'s order.
#
# Once sent, the files the send changed (every deleted one, a sample of the rest) and the front pages are compared with
# the site: the run is green only when every one comes out as committed (a deleted one as a 404 or a redirect) and the
# full version's data still answers 404, once SETTLE has passed, and red if one is still off WAIT after that.
import concurrent.futures, http.client, os, pathlib, re, subprocess, sys, tempfile, time, urllib.error, urllib.parse, urllib.request

SITE = "https://copius.fr/"
HOST = "ftp.cluster131.hosting.ovh.net"
ROOT = "copius"                                  # the site's folder in the hosting's home
DEPLOYED = "copius-deployed.sha"                 # beside ROOT, so the site never serves it
FIRST = "82bfa131fd330d94dc83a2e5f76f94bef130f2d1"   # OVH's last Git deploy (deployment 204670 pulled it, 3 Dec 2026)
TMP = ".deploying"                               # a name .htaccess never serves (it starts with a dot after the /)
KNOWN_HOSTS = """\
ftp.cluster131.hosting.ovh.net ssh-ed25519 AAAAC3NzaC1lZDI1NTE5AAAAIFsQKOu5B2nC2z50wCM/7wpKTGrT+yAPTpKqyiUDMvpm
ftp.cluster131.hosting.ovh.net ssh-rsa AAAAB3NzaC1yc2EAAAADAQABAAACAQDgthWLAxOwq97+Wtohjnlrsv8GjpqBv1doY+fUKBZmafI4g4cPULeB2x0YnnzZUoEUrd8/boJotPk55M7YQLRok/gtNo/sUHvuq3R0ZyaaVMCwSdW+DCtHjmxYSA5hKLZuuowvk+QeXqrYDU+igrgC3acB6o5g4HOFqP4GYrnmG4eP4K51taT2Czp5r4jUMuFSigOHGoLx4VCmchDc1K7xfHEDrq/+WYHi5U2YbNg8ddeLZv5BMLsr+qQgumBSxXRwuYm7eMDMwxmLJFz8yrSq9SBBK5g3x5WpXcYTE+EwEj552KrX6/tmB4ph1IjncUPgsrxKyo1519L2aaxutHvn2WjoKlqwKuKkoFz4i4mjHEzWg82/QurtwPtIfNWlTslotaOqqGbo36uzT1EjpIZz3pkCQppuj345kvWEjkADL9+AijYFEFj29pM4ejYHPNL6fYkmGL0e5AEZaydTseidf4fzpGjIOFTbpMQlfLH/Zi7+g6NMPuzZoFhFU3kB6OCMKRYE80vxRyZy7EtQYgbK6K0b4QtxksTATnO6ICZ6FWyCm/dK0zIO6qt5WTYDX9n/tOir6m+wd8541ouzBlO14B0kNIuTLhzaQ661qziUCyCl0M+pK2HAxUX8Fh4mxWpjXnU2oQX5iHhy4LLxdoTDLfqXa+RJQ2b5SHG+bSEF1Q==
"""
MAX_FILES = 20000                                # far above a full rebuild (about 4,000 pages); above it, stop
SEND = 20 * 60                                   # the whole send's limit; with the checks and WAIT, inside the job's 40
LANES = 6                                        # 15 Dec 2026: one session got 1,970 of 4,055 files through in 15 min
WAIT, SETTLE, EVERY = 3 * 60, 60, 15             # the send is done before the wait starts: a file off after 3 min stays off
LOOK, GONE = 12, 200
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


def argv(batch, known, user):
    # BatchMode=no goes before -b: -b itself turns BatchMode on, ssh keeps the first value it is given, and BatchMode
    # switches password login off (« Permission denied », 14 and 15 Dec 2026, with a password that was right).
    return ["sshpass", "-e", "sftp", "-o", "BatchMode=no", "-b", batch, "-o", "StrictHostKeyChecking=yes",
            "-o", "UserKnownHostsFile=" + known, "-o", "ConnectTimeout=30", "-o", "ServerAliveInterval=15", "%s@%s" % (user, HOST)]


def sftp(batch, known, limit=SEND):
    """One SFTP session running `batch`; its output, or a RuntimeError naming the step that failed."""
    with tempfile.NamedTemporaryFile("w", suffix=".sftp", delete=False) as f:
        f.write(batch)
    try:
        r = subprocess.run(argv(f.name, known, os.environ["OVH_SFTP_USER"]),
                           stdout=subprocess.PIPE, stderr=subprocess.STDOUT, text=True, timeout=limit)
    except subprocess.TimeoutExpired:   # its message would print the command line, the user name in it
        raise RuntimeError("the send ran past %d minutes and was stopped" % (SEND // 60))
    finally:
        os.unlink(f.name)
    if r.returncode:
        tail = [l for l in r.stdout.splitlines() if l and not l.startswith("sftp>")][-3:]
        raise RuntimeError("SFTP stopped (exit %d): %s" % (r.returncode, " | ".join(tail) or "no message"))
    return r.stdout


def q(path):
    if any(c in path for c in '"\n\\'): raise RuntimeError("a file name this run cannot quote: %r" % path)
    return '"%s"' % path


def rank(name):
    """Assets first, then pages, then each .htaccess."""
    base = name.rsplit("/", 1)[-1]
    return 2 if base == ".htaccess" else 1 if base.endswith((".html", ".php")) else 0


def swap(local, remote):
    return ["put %s %s" % (q(local), q(remote + TMP)), "rename %s %s" % (q(remote + TMP), q(remote))]


def plan(pairs, marker):
    """The phases for git's (status, name) pairs, each a list of SFTP batches that can run side by side; `marker` is a
    local file holding the new commit."""
    put = sorted(n for s, n in pairs if s[0] in "AMT")
    gone = sorted(n for s, n in pairs if s[0] == "D")
    new = [n for s, n in pairs if s[0] == "A"]                                  # a changed file's folder exists
    dirs = sorted({"/".join(n.split("/")[:k]) for n in new for k in range(1, n.count("/") + 1)})
    first = ["-rm %s" % q(ROOT + "/" + n) for n in gone]                        # '-': gone already on a re-run
    first += ["-mkdir %s" % q(ROOT + "/" + d) for d in dirs]                    # '-': there already
    lanes = lambda names: [[l for n in names[k::LANES] for l in swap("./" + n, ROOT + "/" + n)] for k in range(min(LANES, len(names)))]
    last = [l for n in put if rank(n) == 2 for l in swap("./" + n, ROOT + "/" + n)] + swap(marker, DEPLOYED)
    phases = [[first] if first else [], lanes([n for n in put if rank(n) == 0]), lanes([n for n in put if rank(n) == 1]), [last]]
    return [ph for ph in phases if ph], len(put), len(gone)


def run(phases, known):
    """Each phase's batches side by side, a phase only once the one before it is whole."""
    end = time.time() + SEND
    for batches in phases:
        with concurrent.futures.ThreadPoolExecutor(len(batches)) as pool:
            jobs = [pool.submit(sftp, "\n".join(b) + "\n", known, max(1, end - time.time())) for b in batches]
        for job in jobs: job.result()


def send(known):
    """Sends what changed since the server's commit; returns the commit to compare against."""
    head = git("rev-parse", "HEAD").decode().strip()
    with tempfile.TemporaryDirectory() as tmp:
        said = sftp('-get %s %s\n' % (q(DEPLOYED), q(tmp + "/d")), known)        # '-': its absence is read below
        p = pathlib.Path(tmp, "d")
        if p.exists():
            base = p.read_text().strip()
        elif "not found" in said:
            print("::warning::%s is not on the server yet: sending from %s, OVH's last Git deploy" % (DEPLOYED, FIRST[:11]))
            base = FIRST
        else:
            raise RuntimeError("%s could not be read: %s" % (DEPLOYED, " | ".join(said.splitlines()[-2:])))
    if not re.fullmatch(r"[0-9a-f]{40}", base):
        raise RuntimeError("%s holds no full commit id: put the server's commit in it by hand" % DEPLOYED)
    if base == head:
        print("the server already holds %s" % head[:11])
        return "HEAD^"                                                          # deploy.yml fetches live two deep
    # Only the trees are needed to list names, so the base commit comes without its 870 MB of file contents.
    git("fetch", "-q", "--depth=1", "--filter=blob:none", "--no-tags", "origin", base)
    out = os.fsdecode(git("diff", "-z", "--name-status", "--no-renames", base, "HEAD")).split("\0")
    pairs = list(zip(out[0::2], out[1::2]))
    if len(pairs) > MAX_FILES: raise RuntimeError("%d files to send: more than %d, stopped" % (len(pairs), MAX_FILES))
    with tempfile.NamedTemporaryFile("w", delete=False) as f:
        f.write(head + "\n")
    phases, n_put, n_gone = plan(pairs, f.name); began = time.time()
    print("sending %s..%s: %d files put, %d removed" % (base[:11], head[:11], n_put, n_gone))
    try:
        run(phases, known)
        print("sent in %d s" % (time.time() - began))
    finally:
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


def landed(path, got, expected):
    want = expected[path]
    return got == want or (want == 404 and isinstance(got, int) and 300 <= got < 400)


def files(base):
    # What the send changed: every deleted served file (up to GONE), LOOK of the others first to last, then the front
    # pages and the locked files.
    out = os.fsdecode(git("diff", "-z", "--name-status", "--no-renames", base, "HEAD")).split("\0")
    pairs = [(s, n) for s, n in zip(out[0::2], out[1::2]) if served(n)]
    gone = [n for s, n in pairs if s[0] == "D"][:GONE]
    moved = [n for s, n in pairs if s[0] != "D"]
    if not pairs:
        print("::warning::this send changed no file the run can compare: green only means the site still answers")
    picks = moved
    if len(moved) > LOOK:
        print("%d changed files, comparing %d from first to last" % (len(moved), LOOK))
        picks = [moved[i * (len(moved) - 1) // (LOOK - 1)] for i in range(LOOK)]
    picks = gone + picks
    return {**{p: committed(p) for p in picks + [p for p in FRONT if p not in picks]}, **{p: 404 for p in LOCKED}}


def main():
    try:
        if not (os.environ.get("OVH_SFTP_USER") and os.environ.get("SSHPASS")):
            raise RuntimeError("the OVH_SFTP_USER and OVH_SFTP_PASSWORD secrets are not set, so nothing was sent")
        with tempfile.NamedTemporaryFile("w", delete=False) as kh:
            kh.write(KNOWN_HOSTS)
        expected = files(send(kh.name))
    except (RuntimeError, ValueError, subprocess.CalledProcessError, OSError) as e:
        print("::error::" + str(e))
        sys.exit(1)
    sent = time.time()
    while True:
        last = {p: fetch(p) for p in expected}
        pending = [p for p in expected if not landed(p, last[p], expected)]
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


if __name__ == "__main__":
    main()
