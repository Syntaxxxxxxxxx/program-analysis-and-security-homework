import os, struct, subprocess, sys

HCMAGIC = 0x48435052
HC_HELLO = 0x0001
HC_OPEN = 0x0015
LCF_STRING = 0x0300
LCF_INT32 = 0x0100
LC_HELLOSTR = 0x0001 | LCF_STRING
LC_PATH1 = 0x0010 | LCF_STRING
LC_OFLAGS = 0x0012 | LCF_INT32
LC_MODE = 0x0013 | LCF_INT32

def align8(n):
    return (n + 7) & ~7

def leaf_str(lid, s):
    b = s.encode() + b"\x00"
    hdr = struct.pack("<HHi", lid, 0, 8 + len(b))
    pad = b"\x00" * (align8(8 + len(b)) - (8 + len(b)))
    return hdr + b + pad

def leaf_i32(lid, v):
    return struct.pack("<HHii", lid, 0, 12, v) + b"\x00" * 4

def pkt(cmd, txid, leaves):
    body = b"".join(leaves)
    return struct.pack("<iiHHi", HCMAGIC, 16 + len(body), cmd, txid, 0) + body

def run(inject):
    env = os.environ.copy()
    if inject:
        env["LD_PRELOAD"] = "/tmp/poc/p295/fail_malloc4.so"
        env["FAIL_MALLOC4"] = "1"
    p = subprocess.Popen(
        ["/tmp/w/cpdup/cpdup", "-S"],
        stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.PIPE, env=env
    )
    # 1. HC_HELLO
    p.stdin.write(pkt(HC_HELLO, 1, [leaf_str(LC_HELLOSTR, "cpdup-poc")]))
    p.stdin.flush()
    rh = p.stdout.read(16)
    if len(rh) < 16:
        rc = p.wait()
        return rc, f"no hello reply (rc={rc}), stderr={p.stderr.read().decode()}"
    magic, nbytes, cmd, txid, err = struct.unpack("<iiHHi", rh)
    if nbytes > 16:
        p.stdout.read(nbytes - 16)
    # 2. HC_OPEN /etc/hostname O_RDONLY
    p.stdin.write(pkt(HC_OPEN, 2, [
        leaf_str(LC_PATH1, "/etc/hostname"),
        leaf_i32(LC_OFLAGS, 0),
        leaf_i32(LC_MODE, 0),
    ]))
    p.stdin.flush()
    ro = p.stdout.read(16)
    if len(ro) < 16:
        rc = p.wait(timeout=3)
        return rc, f"CRASHED / connection dropped on HC_OPEN (exit={rc}, signal={-rc if rc < 0 else 'none'})"
    magic, nbytes, cmd, txid, err = struct.unpack("<iiHHi", ro)
    if nbytes > 16:
        p.stdout.read(nbytes - 16)
    p.stdin.close()
    rc = p.wait(timeout=3)
    return rc, f"normal HC_OPEN reply: cmd=0x{cmd:x}, err={err}, bytes={nbytes}, exit={rc}"

print("CONTROL (normal malloc):", run(False))
print("TEST (LD_PRELOAD malloc(4)==NULL):", run(True))
