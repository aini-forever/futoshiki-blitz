#!/usr/bin/env python3
"""Fast Futoshiki solver.

Bitmask domains, queue-driven propagation (singleton elimination +
inequality bound trimming), hidden singles in dirty rows/columns, and
MRV branching. Reads the batch from /input/<id>.in when run by the
grader, or from stdin when run by hand; writes solved grids to
/output/<id>.out or stdout respectively.
"""
import os
import sys

# Lookup tables for domain masks (bits 1..8).
_MINV = [0] * 512
_MAXV = [0] * 512
_POP = [0] * 512
for _m in range(1, 512):
    _MINV[_m] = (_m & -_m).bit_length() - 1
    _MAXV[_m] = _m.bit_length() - 1
    _POP[_m] = _m.bit_count()

# Per-N caches: peers, units (rows then cols), cell -> (row unit, col unit)
_PEERS = {}
_UNITS = {}
_CELL_UNITS = {}


def _setup(n):
    peers = _PEERS.get(n)
    if peers is None:
        peers = []
        for r in range(n):
            for c in range(n):
                p = [r * n + cc for cc in range(n) if cc != c]
                p += [rr * n + c for rr in range(n) if rr != r]
                peers.append(tuple(p))
        _PEERS[n] = peers
        units = [tuple(r * n + c for c in range(n)) for r in range(n)]
        units += [tuple(r * n + c for r in range(n)) for c in range(n)]
        _UNITS[n] = units
        _CELL_UNITS[n] = [(i // n, n + i % n) for i in range(n * n)]
    return peers, _UNITS[n], _CELL_UNITS[n]


def solve_one(n, grid, ineqs):
    """grid: list of N*N ints (0=empty). ineqs: list of (a, b) meaning a<b.
    Returns list of N*N ints, the unique solution."""
    nn = n * n
    peers, units, cell_units = _setup(n)
    full = (1 << (n + 1)) - 2  # bits 1..n
    # masks: lt[v] = bits < v ; gt[v] = bits > v
    lt = [((1 << v) - 2) & full if v > 1 else 0 for v in range(n + 2)]
    gt = [full ^ ((1 << (v + 1)) - 2) if v < n else 0 for v in range(n + 2)]
    minv = _MINV
    maxv = _MAXV
    pop = _POP

    # inequality adjacency: up[a] = cells that must be > a; dn[b] = cells < b
    up = [[] for _ in range(nn)]
    dn = [[] for _ in range(nn)]
    for a, b in ineqs:
        up[a].append(b)
        dn[b].append(a)

    dom0 = [full] * nn
    for i, v in enumerate(grid):
        if v:
            dom0[i] = 1 << v

    # Chain-length bounds: a cell with a chain of k cells below it is >= k+1,
    # with a chain of k above it is <= n-k (longest paths in the DAG).
    if ineqs:
        lo = [1] * nn
        hi = [n] * nn
        for _ in range(nn):
            changed = False
            for a, b in ineqs:
                if lo[b] < lo[a] + 1:
                    lo[b] = lo[a] + 1
                    changed = True
                if hi[a] > hi[b] - 1:
                    hi[a] = hi[b] - 1
                    changed = True
            if not changed:
                break
        for i in range(nn):
            if lo[i] > 1 or hi[i] < n:
                dom0[i] &= gt[lo[i] - 1] & lt[hi[i] + 1]

    def propagate(dom, queue, dirty_units):
        """Queue-driven propagation. queue holds cells whose domain just
        shrank; dirty_units lists units needing a hidden-single scan.
        Returns False on contradiction."""
        dirty = bytearray(2 * n)
        for u in dirty_units:
            dirty[u] = 1
        inq = bytearray(nn)
        for i in queue:
            inq[i] = 1
        head = 0
        while True:
            while head < len(queue):
                i = queue[head]
                head += 1
                inq[i] = 0
                d = dom[i]
                if d == 0:
                    return False
                if d & (d - 1) == 0:
                    # singleton: remove value from peers
                    nd_mask = ~d
                    for p in peers[i]:
                        pd = dom[p]
                        if pd & d:
                            pd &= nd_mask
                            if pd == 0:
                                return False
                            dom[p] = pd
                            dirty[cell_units[p][0]] = 1
                            dirty[cell_units[p][1]] = 1
                            if not inq[p]:
                                inq[p] = 1
                                queue.append(p)
                # inequality bounds: i < b  =>  b > min(i); a < i => a < max(i)
                g = gt[minv[d]]
                for b in up[i]:
                    bd = dom[b]
                    nb = bd & g
                    if nb != bd:
                        if nb == 0:
                            return False
                        dom[b] = nb
                        dirty[cell_units[b][0]] = 1
                        dirty[cell_units[b][1]] = 1
                        if not inq[b]:
                            inq[b] = 1
                            queue.append(b)
                l = lt[maxv[d]]
                for a in dn[i]:
                    ad = dom[a]
                    na = ad & l
                    if na != ad:
                        if na == 0:
                            return False
                        dom[a] = na
                        dirty[cell_units[a][0]] = 1
                        dirty[cell_units[a][1]] = 1
                        if not inq[a]:
                            inq[a] = 1
                            queue.append(a)
            if not any(dirty):
                return True
            # hidden singles in dirty units only
            scan = [u for u in range(2 * n) if dirty[u]]
            dirty = bytearray(2 * n)
            for u in scan:
                cnt = [0] * (n + 1)
                last = [0] * (n + 1)
                for i in units[u]:
                    d = dom[i]
                    while d:
                        bit = d & -d
                        v = maxv[bit]
                        cnt[v] += 1
                        last[v] = i
                        d ^= bit
                for v in range(1, n + 1):
                    cv = cnt[v]
                    if cv == 0:
                        return False
                    if cv == 1:
                        i = last[v]
                        bit = 1 << v
                        if dom[i] != bit:
                            dom[i] = bit
                            dirty[cell_units[i][0]] = 1
                            dirty[cell_units[i][1]] = 1
                            if not inq[i]:
                                inq[i] = 1
                                queue.append(i)
            if head >= len(queue) and not any(dirty):
                return True

    def search(dom):
        # pick MRV cell
        best = -1
        best_cnt = n + 1
        for i in range(nn):
            c = pop[dom[i]]
            if 1 < c < best_cnt:
                best_cnt = c
                best = i
                if c == 2:
                    break
        if best < 0:
            return dom
        d = dom[best]
        while d:
            bit = d & -d
            d ^= bit
            nd = dom[:]
            nd[best] = bit
            if propagate(nd, [best], cell_units[best]):
                r = search(nd)
                if r is not None:
                    return r
        return None

    start = [i for i in range(nn) if dom0[i] != full]
    if not propagate(dom0, start, range(2 * n)):
        return None
    sol = search(dom0)
    return [maxv[d] for d in sol]


def main():
    # Grader mode: single file in /input, write to /output/<id>.out.
    data = None
    out_path = None
    try:
        names = os.listdir('/input')
    except OSError:
        names = []
    for name in names:
        if name.endswith('.in'):
            with open(os.path.join('/input', name), 'rb') as f:
                data = f.read()
            out_path = os.path.join('/output', name[:-3] + '.out')
            break
    if data is None:
        data = sys.stdin.buffer.read()

    nums = list(map(int, data.split()))
    pos = 1
    t = nums[0]
    out_lines = []
    for _ in range(t):
        n = nums[pos]
        k = nums[pos + 1]
        pos += 2
        nn = n * n
        grid = nums[pos:pos + nn]
        pos += nn
        ineqs = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos:pos + 4]
            pos += 4
            ineqs.append((r1 * n + c1, r2 * n + c2))
        sol = solve_one(n, grid, ineqs)
        for r in range(n):
            out_lines.append(' '.join(map(str, sol[r * n:(r + 1) * n])))
    out = '\n'.join(out_lines) + '\n'
    if out_path is not None:
        os.makedirs('/output', exist_ok=True)
        with open(out_path, 'w') as f:
            f.write(out)
    else:
        sys.stdout.write(out)


if __name__ == '__main__':
    main()
