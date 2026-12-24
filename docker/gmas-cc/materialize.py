"""Copy a Cygwin install tree, replacing Cygwin symlinks with real files.

Cygwin 1.7 stores a symlink as an ordinary file holding "!<symlink>" followed by
the UTF-16 target path. Only cygwin1.dll understands them; ld and every native
tool sees a 40-byte file, so they must be dereferenced before the sysroot can be
used outside Cygwin. Directories reached through a symlink are treated the same
way. Symlinks whose target is missing are dropped; cycles are an error.

Runs under Debian 8's Python 3.4.
"""
import os
import shutil
import sys

MAGIC = b"!<symlink>"


def link_target(path):
    if os.path.getsize(path) > 4096:
        return None
    with open(path, "rb") as f:
        data = f.read()
    if not data.startswith(MAGIC):
        return None
    raw = data[len(MAGIC):]
    if raw.startswith(b"\xff\xfe"):
        txt = raw[2:].decode("utf-16-le")
    else:
        txt = raw.decode("utf-8")
    return txt.rstrip("\x00")


def resolve(path, depth=0):
    if depth > 20:
        raise RuntimeError("symlink loop at %s" % path)
    if not os.path.isfile(path):
        return path
    tgt = link_target(path)
    if tgt is None:
        return path
    if tgt.startswith("/"):
        raise RuntimeError("absolute symlink %s -> %s" % (path, tgt))
    return resolve(os.path.normpath(os.path.join(os.path.dirname(path), tgt)), depth + 1)


def copy_tree(src, dst, counts, parents=()):
    key = os.path.realpath(src)
    if key in parents:
        raise RuntimeError("directory cycle at %s" % src)
    if not os.path.isdir(dst):
        os.makedirs(dst)
    for name in sorted(os.listdir(src)):
        s = os.path.join(src, name)
        d = os.path.join(dst, name)
        real = resolve(s)
        if real != s:
            counts["links"] += 1
            if not os.path.exists(real):
                counts["dropped"] += 1
                print("dropping dangling symlink %s" % s)
                continue
        if os.path.isdir(real):
            copy_tree(real, d, counts, parents + (key,))
        else:
            shutil.copy2(real, d)


def main(src, dst):
    counts = {"links": 0, "dropped": 0}
    copy_tree(os.path.normpath(src), dst, counts)
    print("dereferenced %(links)d Cygwin symlinks, dropped %(dropped)d dangling" % counts)


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2])
