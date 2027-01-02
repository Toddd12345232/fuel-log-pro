"""Reads one table of an Esri file geodatabase (.gdb), as much of the format as Hong Kong's road network file needs.
tables(folder) → {name: file}; rows(file) → dicts. A shape becomes "geom": (x, y), its middle, in the file's own grid (HK1980); hk80(x, y) → (lat, lng)."""
import struct, math, os

def _var(b, p):
    v = s = 0
    while True:
        c = b[p]; p += 1; v |= (c & 127) << s; s += 7
        if c < 128: return v, p

def rows(path):
    b = open(path, "rb").read(); x = open(path[:-1] + "x", "rb").read()
    q = struct.unpack_from("<q", b, 32)[0]; flags = struct.unpack_from("<I", b, q+8)[0]; n = struct.unpack_from("<h", b, q+12)[0]; p = q+14; F = []
    for _ in range(n):
        k = b[p]; name = b[p+1:p+1+2*k].decode("utf-16le"); p += 1+2*k; k = b[p]; p += 1+2*k; t = b[p]; p += 1; f = {"n": name, "t": t}
        if t in (0, 1, 2, 3, 5, 13): f["null"] = b[p+1] & 1; ldf = b[p+2]; p += 3+ldf
        elif t == 4:
            f["null"] = b[p+4] & 1; fl = b[p+4]; ldf, p = _var(b, p+5)
            if fl & 4: p += ldf
        elif t == 6: f["null"] = 0; p += 2
        elif t in (8, 10, 11, 12): f["null"] = b[p+1] & 1; p += 2
        elif t == 7:
            f["null"] = b[p+1] & 1; k = struct.unpack_from("<h", b, p+2)[0]; p += 4+k; m = b[p]; p += 1; M, Z = bool(m & 2), bool(m & 4)
            f["x0"], f["y0"], f["sc"] = struct.unpack_from("<3d", b, p); p += 24+16*M+16*Z+8+8*M+8*Z+32
            if flags >> 31 & 1: p += 16
            if flags >> 30 & 1: p += 16
            k = struct.unpack_from("<i", b, p+1)[0]; p += 5+8*k
        else: raise ValueError(f"field type {t}")
        F.append(f)
    size = struct.unpack_from("<i", x, 12)[0]; total = 1024*struct.unpack_from("<i", x, 4)[0]; nulls = [f for f in F if f["null"]]
    for i in range(total):
        o = int.from_bytes(x[16+i*size:16+i*size+size], "little")
        if not o: continue
        p = o+4; bits = b[p:p+(len(nulls)+7)//8]; p += len(bits); r = {}; k = 0
        for f in F:
            t = f["t"]
            if f["null"]:
                k += 1
                if bits[(k-1)//8] >> ((k-1) % 8) & 1: r[f["n"]] = None; continue
            if t == 6: r[f["n"]] = i+1   # not the real number when the file leaves out empty blocks
            elif t in (0, 1, 2, 3, 5, 13): c, w = {0: ("h", 2), 1: ("i", 4), 2: ("f", 4), 3: ("d", 8), 5: ("d", 8), 13: ("q", 8)}[t]; r[f["n"]] = struct.unpack_from("<"+c, b, p)[0]; p += w
            elif t in (10, 11): p += 16
            else:
                k2, p = _var(b, p); d = b[p:p+k2]; p += k2
                if t in (4, 12): r[f["n"]] = d.decode("utf-8", "replace")
                elif t == 7 and d:
                    g, j = _var(d, 0)
                    if g & 255 in (1, 9, 11, 21, 52): u, j = _var(d, j); v, j = _var(d, j); r["geom"] = ((u-1)/f["sc"]+f["x0"], (v-1)/f["sc"]+f["y0"])
                    else:
                        _, j = _var(d, j); _, j = _var(d, j)
                        if g & 0x20000000: _, j = _var(d, j)
                        a = []
                        for _ in range(4): u, j = _var(d, j); a.append(u)
                        r["geom"] = ((a[0]+a[2]/2)/f["sc"]+f["x0"], (a[1]+a[3]/2)/f["sc"]+f["y0"])
        yield r

def tables(folder):
    return {r["Name"]: f"{folder}/a{r['ID']:08x}.gdbtable" for r in rows(f"{folder}/a00000001.gdbtable") if os.path.exists(f"{folder}/a{r['ID']:08x}.gdbtable")}

def hk80(E, N):
    "HK1980 grid → WGS84 (Lands Department's formulas and its simple shift, good to a few metres)"
    a, f, r = 6378388.0, 1/297, math.pi/180; e2 = 2*f-f*f; M0 = 2468395.723; p0, l0 = 22.312133333*r, 114.178555556*r
    A0, A2, A4 = 1-e2/4-3*e2*e2/64, 3/8*(e2+e2*e2/4), 15/256*e2*e2; M = N-819069.80+M0; p = p0
    for _ in range(8): p -= (a*(A0*p-A2*math.sin(2*p)+A4*math.sin(4*p))-M)/(a*A0)
    s = 1-e2*math.sin(p)**2; nu = a/s**.5; rho = a*(1-e2)/s**1.5; psi = nu/rho; t = math.tan(p); d = E-836694.05
    return round((p-t/rho*d*d/2/nu)/r-5.5/3600, 6), round((l0+d/nu/math.cos(p)-d**3/6/nu**3/math.cos(p)*(psi+2*t*t))/r+8.8/3600, 6)
