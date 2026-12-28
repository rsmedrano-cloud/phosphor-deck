"""Files for the web face's file browser (yazi's place, #162): list a folder,
preview a file, hand one out, take one in, and change one like yazi does
(#170): trash, rename, move, edit a text. Nothing is ever overwritten.

A browser names a root only as one the face already shows (a pane's place
in the profile) and a path under it. The path has no `..` nor absolute
part, and must resolve inside the root, or inside a disk the profile itself
links under it (the brain's own `[[hosts]] mounts`, as gen links them into
mount_root/<brain>/). A link that leads anywhere else is listed, marked, and
never followed."""

import os
import stat

import deckconf

PROGS = ("yazi", "ranger", "lf", "nnn")   # file managers the face draws as files
LIST_MAX = 2000          # entries a folder lists; the rest are counted
TEXT_MAX = 32 * 1024     # bytes a text preview reads
IMAGE_MAX = 20 * 1024 * 1024
UPLOAD_MAX = 500 * 1024 * 1024    # receive's own limit
CHUNK = 64 * 1024


class Refused(Exception):
    """A path the face won't touch: 403 (outside) or 404 (not there)."""
    def __init__(self, code, why):
        super().__init__(why)
        self.code, self.why = code, why


def tilde(p):
    home = os.path.expanduser("~")
    return "~" + p[len(home):] if p == home or p.startswith(home + "/") else p


def root_of(spec, prof):
    """Where a file manager's pane starts, as the profile says: its path
    argument (@mount_root is the profile's), else its cwd, else mount_root.
    In ~ form: what the face shows and the browser names back."""
    mr = deckconf.mount_root(prof)
    argv = str(spec.get("cmd") or "").split()[1:] + [str(a) for a in spec.get("args") or []]
    arg = next((a for a in argv if not a.startswith("-")), None)
    cwd = os.path.expanduser(str(spec.get("cwd") or "")) or None
    if arg and arg.startswith("@mount_root"):
        p = mr + arg[len("@mount_root"):]
    elif arg and not arg.startswith("@"):
        p = os.path.join(cwd or os.path.expanduser("~"), os.path.expanduser(arg))
    else:
        p = cwd or mr
    return tilde(os.path.normpath(p))


def bases(root, prof):
    """The real folders a root reaches: itself, and each disk of the brain's
    that gen links under it (mount_root/<brain>/home -> ~, root -> /)."""
    r = os.path.abspath(os.path.expanduser(root))
    out = [os.path.realpath(r)]
    mr = os.path.abspath(deckconf.mount_root(prof))
    for prefix, host, real in deckconf.fleet_map(prof):
        h = next((x for x in deckconf.hosts(prof) if x.get("name") == host), {})
        link = os.path.join(mr, prefix)
        if h.get("local") and (link == r or link.startswith(r.rstrip("/") + "/")):
            out.append(os.path.realpath(real))
    return out


def inside(real, bs):
    return any(real == b or real.startswith(b.rstrip("/") + "/") for b in bs)


def parts(rel):
    ps = [p for p in str(rel or "").split("/") if p]
    if any(p in (".", "..") or "\0" in p for p in ps):
        raise Refused(403, "no way up")
    return ps


def resolve(root, rel, prof):
    """(path, its parts) of rel under root, or Refused."""
    ps = parts(rel)
    p = os.path.join(os.path.expanduser(root), *ps)
    if not inside(os.path.realpath(p), bases(root, prof)):
        raise Refused(403, "outside what this tab shows")
    if not os.path.lexists(p):
        raise Refused(404, "not there")
    return p, ps


def entry(d, bs):
    e = {"name": d.name, "dir": False, "size": None, "mtime": None, "link": False, "out": False}
    try:
        e["link"] = d.is_symlink()
        if e["link"] and not inside(os.path.realpath(d.path), bs):
            e["out"] = True                     # listed, never followed: not even a stat
            return e
        st = d.stat()
        e["dir"] = stat.S_ISDIR(st.st_mode)
        e["size"] = None if e["dir"] else st.st_size
        e["mtime"] = int(st.st_mtime)
    except OSError:
        e["broken"] = True
    return e


def listing(root, rel, prof):
    p, ps = resolve(root, rel, prof)
    if not os.path.isdir(p):
        raise Refused(400, "not a folder")
    bs = bases(root, prof)
    try:
        with os.scandir(p) as it:
            es = [entry(d, bs) for d in it]
    except OSError as e:
        raise Refused(503, e.strerror or "can't read it")
    es.sort(key=lambda e: (not e["dir"], e["name"].casefold(), e["name"]))
    return {"path": "/".join(ps), "entries": es[:LIST_MAX], "more": max(0, len(es) - LIST_MAX)}


def image_type(head):
    if head.startswith(b"\x89PNG\r\n\x1a\n"):
        return "image/png"
    if head.startswith(b"\xff\xd8\xff"):
        return "image/jpeg"
    if head[:6] in (b"GIF87a", b"GIF89a"):
        return "image/gif"
    if head[:4] == b"RIFF" and head[8:12] == b"WEBP":
        return "image/webp"
    return None


def preview(root, rel, prof):
    """What the third column shows: a folder's listing, a text's first
    TEXT_MAX bytes, an image (its bytes come from /file?inline), or what
    it is."""
    p, ps = resolve(root, rel, prof)
    if os.path.isdir(p):
        return dict(listing(root, rel, prof), kind="dir")
    if not os.path.isfile(p):
        # a FIFO, a socket, a device: open() on a FIFO waits for a writer
        # forever, a thread of the face's gone with it (#203)
        if os.path.lexists(p) and not os.path.exists(p):
            raise Refused(404, "a link to nothing")
        return {"path": "/".join(ps), "size": 0, "kind": "binary"}
    try:
        size = os.path.getsize(p)
        with open(p, "rb") as f:
            head = f.read(TEXT_MAX)
    except OSError as e:
        raise Refused(503, e.strerror or "can't read it")
    out = {"path": "/".join(ps), "size": size}
    img = image_type(head)
    if img and size <= IMAGE_MAX:
        return dict(out, kind="image", type=img)
    if b"\0" in head:
        return dict(out, kind="binary")
    text = head.decode("utf-8", "replace")
    if len(head) == TEXT_MAX and size > TEXT_MAX and text.endswith("�"):
        text = text.rstrip("�")           # a glyph cut in half at the edge
    return dict(out, kind="text", text=text, more=size > len(head))


def opened(root, rel, prof):
    """(file object, size, name, image type or None) to hand out."""
    p, ps = resolve(root, rel, prof)
    if not os.path.isfile(p):
        raise Refused(400, "not a file")
    try:
        f = open(p, "rb")
        size = os.fstat(f.fileno()).st_size
        img = image_type(f.read(16))
        f.seek(0)
    except OSError as e:
        raise Refused(503, e.strerror or "can't read it")
    return f, size, ps[-1], img


def clean_name(name):
    n = os.path.basename(str(name or "").replace("\\", "/"))
    n = "".join(c for c in n if ord(c) >= 32 and c != "\x7f").strip()
    return n if n and n not in (".", "..") else "upload"


def save(root, rel, prof, name, stream, length):
    """An upload into the folder rel: under its own name, name-2, name-3...
    if that's taken, never over a file that's there. A short body leaves
    nothing behind. Returns the name it got."""
    if length < 0 or length > UPLOAD_MAX:
        raise Refused(413, "up to %d MB" % (UPLOAD_MAX // (1024 * 1024)))
    d, _ = resolve(root, rel, prof)
    if not os.path.isdir(d):
        raise Refused(400, "not a folder")
    return write_into(d, name, stream, length)


def write_into(d, name, stream, length):
    """length bytes of stream into the folder d, as save() names them
    (an agent's inbox too, #183). Returns the name it got."""
    if length < 0 or length > UPLOAD_MAX:
        raise Refused(413, "up to %d MB" % (UPLOAD_MAX // (1024 * 1024)))
    base, ext = os.path.splitext(clean_name(name))
    for i in range(1, 1000):
        n = base + ext if i == 1 else "%s-%d%s" % (base, i, ext)
        try:
            fd = os.open(os.path.join(d, n), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o644)
            break
        except FileExistsError:
            continue
        except OSError as e:
            raise Refused(503, e.strerror or "can't write there")
    else:
        raise Refused(409, "too many of that name")
    path, left = os.path.join(d, n), length
    try:
        with os.fdopen(fd, "wb") as f:
            while left:
                b = stream.read(min(CHUNK, left))
                if not b:
                    raise Refused(400, "the upload stopped halfway")
                f.write(b)
                left -= len(b)
    except BaseException:
        try:
            os.unlink(path)
        except OSError:
            pass
        raise
    return n


# ── changing files (#170): trash, rename, move, edit ───────────
# Like yazi's d, r, x/p and its editor. Nothing is ever overwritten; a
# link is acted on as a link, never where it points; a disk's mount point
# (a fleet host's top) and the tab's own folder are never moved.
EDIT_MAX = 1024 * 1024   # bytes of text the editor opens and saves


def entry_path(root, rel, prof):
    """(path, its parts) of an entry to change. Its folder must be inside
    the root; the entry itself may be a link out, changed as the link."""
    ps = parts(rel)
    if not ps:
        raise Refused(403, "not the tab's own folder")
    d, _ = resolve(root, "/".join(ps[:-1]), prof)
    if not os.path.isdir(d):
        raise Refused(400, "not a folder")
    p = os.path.join(os.path.realpath(d), ps[-1])
    if not os.path.lexists(p):
        raise Refused(404, "not there")
    if os.path.ismount(p):
        raise Refused(409, "a disk's mount point: it stays where it is")
    return p, ps


def new_name(name):
    n = str(name or "")
    if (not n.strip() or n in (".", "..") or "/" in n
            or any(ord(c) < 32 or c == "\x7f" for c in n)):
        raise Refused(400, "not a name: no /, not only spaces, no control characters")
    if len(n.encode()) > 255:
        raise Refused(400, "too long a name")
    return n


def free(d, name):
    """name, else name-2, name-3...: the first not taken in d."""
    base, ext = os.path.splitext(name)
    for i in range(1, 1000):
        n = name if i == 1 else "%s-%d%s" % (base, i, ext)
        if not os.path.lexists(os.path.join(d, n)):
            return n
    raise Refused(409, "too many of that name")


def _dev(p):
    while True:
        try:
            return os.stat(p).st_dev
        except FileNotFoundError:
            p = os.path.dirname(p)


def trash_dir(p):
    """Where yazi's d puts p (the freedesktop trash): the home trash when p
    is on its disk, else $topdir/.Trash/$uid (when an admin made it, sticky
    and no link) or $topdir/.Trash-$uid at the top of p's own disk."""
    dev = os.lstat(p).st_dev
    home = os.path.join(os.environ.get("XDG_DATA_HOME") or os.path.expanduser("~/.local/share"), "Trash")
    if _dev(home) == dev:
        return home
    top = os.path.dirname(p)
    while top != "/" and os.stat(os.path.dirname(top)).st_dev == dev:
        top = os.path.dirname(top)
    uid = os.getuid()
    admin = os.path.join(top, ".Trash")
    try:
        st = os.lstat(admin)
        if stat.S_ISDIR(st.st_mode) and st.st_mode & stat.S_ISVTX:
            return os.path.join(admin, str(uid))
    except OSError:
        pass
    return os.path.join(top, ".Trash-%d" % uid)


def trash(root, rel, prof, now=None):
    """yazi's d: into the trash, with a .trashinfo saying where it was, so
    any desktop's trash (or trash-restore) brings it back. A disk with no
    trash to write refuses, and nothing is deleted."""
    import time
    import urllib.parse
    p, ps = entry_path(root, rel, prof)
    t = trash_dir(p)
    files, info = os.path.join(t, "files"), os.path.join(t, "info")
    try:
        for d in (t, files, info):
            os.makedirs(d, 0o700, exist_ok=True)
        if os.path.islink(t) or os.lstat(t).st_uid != os.getuid():
            raise OSError(0, "not mine")
    except OSError:
        raise Refused(409, "no trash I can write on that disk: nothing was deleted")
    base, ext = os.path.splitext(ps[-1])
    for i in range(1, 1000):
        n = ps[-1] if i == 1 else "%s-%d%s" % (base, i, ext)
        if os.path.lexists(os.path.join(files, n)):
            continue
        try:
            fd = os.open(os.path.join(info, n + ".trashinfo"), os.O_WRONLY | os.O_CREAT | os.O_EXCL, 0o600)
            break
        except FileExistsError:
            continue
        except OSError:
            raise Refused(409, "no trash I can write on that disk: nothing was deleted")
    else:
        raise Refused(409, "too many of that name in the trash")
    with os.fdopen(fd, "w") as f:
        f.write("[Trash Info]\nPath=%s\nDeletionDate=%s\n"
                % (urllib.parse.quote(p), time.strftime("%Y-%m-%dT%H:%M:%S", time.localtime(now))))
    try:
        os.rename(p, os.path.join(files, n))
    except OSError as e:
        os.unlink(os.path.join(info, n + ".trashinfo"))
        raise Refused(409, (e.strerror or "it wouldn't go") + ": nothing was deleted")
    return {"name": ps[-1], "trash": tilde(t)}


def rename(root, rel, prof, name):
    """yazi's r: a new name in the same folder, never one that's taken."""
    p, ps = entry_path(root, rel, prof)
    n = new_name(name)
    if n == ps[-1]:
        return n
    q = os.path.join(os.path.dirname(p), n)
    if os.path.lexists(q) and not os.path.samestat(os.lstat(q), os.lstat(p)):   # a case-only rename is fine
        raise Refused(409, "%s is taken: nothing renamed" % n)
    try:
        os.rename(p, q)
    except OSError as e:
        raise Refused(409, e.strerror or "it wouldn't rename")
    return n


def move(root, rels, prof, dest):
    """yazi's x then p: entries into the folder dest, under the root. A
    name that's taken there gets -2, -3...; a folder never goes inside
    itself; another disk refuses before anything moves."""
    d, _ = resolve(root, dest, prof)
    if not os.path.isdir(d):
        raise Refused(400, "not a folder")
    dreal = os.path.realpath(d)
    if not isinstance(rels, list) or not rels or len(rels) > LIST_MAX or not all(isinstance(r, str) for r in rels):
        raise Refused(400, "nothing to move")
    todo = []
    for rel in rels:
        p, ps = entry_path(root, rel, prof)
        rp = p if os.path.islink(p) else os.path.realpath(p)
        if dreal == rp or dreal.startswith(rp.rstrip("/") + "/"):
            raise Refused(409, "%s can't go inside itself: nothing moved" % ps[-1])
        if os.lstat(p).st_dev != os.stat(dreal).st_dev:
            raise Refused(409, "%s is on another disk: download it and upload it there; nothing moved" % ps[-1])
        todo.append((rel, p, ps[-1]))
    out = []
    for rel, p, name in todo:
        if os.path.dirname(p) == dreal:
            out.append({"from": rel, "to": name})
            continue
        n = free(dreal, name)
        try:
            os.rename(p, os.path.join(dreal, n))
        except OSError as e:
            raise Refused(409, "%s: %s; %d moved before it" % (name, e.strerror or "it wouldn't move", len(out)))
        out.append({"from": rel, "to": n})
    return out


def _sha(b):
    import hashlib
    return hashlib.sha256(b).hexdigest()


def text_of(root, rel, prof):
    """A text file whole, for the editor, and what it was (its hash), so a
    save can tell it changed meanwhile."""
    p, ps = resolve(root, rel, prof)
    if not os.path.isfile(p):
        raise Refused(400, "not a file")
    try:
        with open(p, "rb") as f:
            b = f.read(EDIT_MAX + 1)
    except OSError as e:
        raise Refused(503, e.strerror or "can't read it")
    if len(b) > EDIT_MAX:
        raise Refused(413, "over %d MB: download it to edit it" % (EDIT_MAX // (1024 * 1024)))
    if b"\0" in b:
        raise Refused(415, "not text")
    try:
        t = b.decode("utf-8")
    except UnicodeDecodeError:
        raise Refused(415, "not UTF-8 text")
    return {"path": "/".join(ps), "text": t, "was": _sha(b)}


def save_text(root, rel, prof, text, was):
    """The editor's save: refused if the file changed since it was opened.
    Written beside it and moved over (its mode kept), or in place where
    that can't be done (a folder it can't write in, a file someone else
    owns). A file with Windows line ends keeps them."""
    p, ps = resolve(root, rel, prof)
    real = os.path.realpath(p)
    if not os.path.isfile(real) or not isinstance(text, str):
        raise Refused(400, "not a file")
    try:
        with open(real, "rb") as f:
            cur = f.read(EDIT_MAX + 1)
        st = os.stat(real)
    except OSError as e:
        raise Refused(503, e.strerror or "can't read it")
    if _sha(cur) != was:
        raise Refused(409, "it changed since you opened it: nothing saved")
    if b"\r\n" in cur and "\r" not in text:
        text = text.replace("\n", "\r\n")
    b = text.encode("utf-8", "surrogatepass")
    if len(b) > EDIT_MAX:
        raise Refused(413, "over %d MB" % (EDIT_MAX // (1024 * 1024)))
    import tempfile
    tmp = None
    if st.st_uid == os.getuid() and st.st_nlink == 1:
        try:
            fd, tmp = tempfile.mkstemp(dir=os.path.dirname(real), prefix="." + os.path.basename(real)[:200] + ".", suffix=".phosphor")
            with os.fdopen(fd, "wb") as f:
                f.write(b)
                f.flush()
                os.fchmod(f.fileno(), stat.S_IMODE(st.st_mode))
                os.fsync(f.fileno())
            os.replace(tmp, real)
            return {"path": "/".join(ps), "was": _sha(b)}
        except OSError:
            if tmp:
                try:
                    os.unlink(tmp)
                except OSError:
                    pass
    try:
        with open(real, "r+b") as f:
            f.write(b)
            f.truncate()
    except OSError as e:
        raise Refused(503, e.strerror or "can't write it")
    return {"path": "/".join(ps), "was": _sha(b)}


# ── finding a file by name, for Ctrl+K (#187) ──────────────────
FIND_MAX = 40            # matches it answers
FIND_SCAN = 20000        # entries it looks at, in all
FIND_SECS = 1.0          # and for how long
SKIP = {".git", "node_modules", "__pycache__", ".cache", ".venv", "venv", "target", ".npm", ".cargo", ".rustup"}


def mountpoints(text=None):
    """Every mount's path: a find never goes into one (another disk, an
    sftp mount of a fleet host that may hang), and never stats it either."""
    if text is None:
        try:
            text = open("/proc/self/mounts").read()
        except OSError:
            text = ""
    out = set()
    for line in text.splitlines():
        f = line.split()
        if len(f) > 1:
            out.add(f[1].replace("\\040", " ").replace("\\011", "\t").replace("\\134", "\\"))
    return out


def find(roots, q, mounts=None, clock=None):
    """Files and folders whose name has every word of q, under the roots the
    face shows: [{root, path, name, dir}], breadth first, a bounded walk
    (FIND_SCAN entries, FIND_SECS seconds). Links aren't followed, hidden
    folders and SKIP aren't entered, a mount isn't entered (the root itself
    may be one)."""
    import time
    clock = clock or time.monotonic
    words = str(q or "").lower().split()
    if not words:
        return {"found": [], "more": False}
    mounts = mountpoints() if mounts is None else mounts
    end = clock() + FIND_SECS
    found, seen = [], 0
    queue = []
    for root in roots:
        top = os.path.expanduser(root)
        if os.path.isdir(top):
            queue.append((root, top, ""))
    while queue:
        root, d, rel = queue.pop(0)
        try:
            with os.scandir(d) as it:
                es = sorted(it, key=lambda e: e.name)
        except OSError:
            continue
        for e in es:
            seen += 1
            if seen > FIND_SCAN or clock() > end:
                return {"found": found, "more": True}
            try:
                isdir = e.is_dir(follow_symlinks=False)
            except OSError:
                continue
            r = rel + "/" + e.name if rel else e.name
            name = e.name.lower()
            if all(w in name for w in words):
                found.append({"root": root, "path": r, "name": e.name, "dir": isdir})
                if len(found) >= FIND_MAX:
                    return {"found": found, "more": True}
            if isdir and not e.name.startswith(".") and e.name not in SKIP and e.path not in mounts:
                queue.append((root, e.path, r))
    return {"found": found, "more": False}
