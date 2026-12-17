import os
import sys

sys.setrecursionlimit(10000)

_GEOMETRY = {}


def _geometry(n):
    """Row/column peers and units for size n, shared across the batch."""
    geo = _GEOMETRY.get(n)
    if geo is None:
        peers = []
        for r in range(n):
            for c in range(n):
                ps = [r * n + cc for cc in range(n) if cc != c]
                ps += [rr * n + c for rr in range(n) if rr != r]
                peers.append(tuple(ps))
        units = [tuple(r * n + c for c in range(n)) for r in range(n)]
        units += [tuple(r * n + c for r in range(n)) for c in range(n)]
        geo = (peers, units)
        _GEOMETRY[n] = geo
    return geo


def solve_puzzle(n, givens, ineqs):
    """Solve one Futoshiki puzzle.

    Domains are bitmasks (bit v-1 set means value v is still possible).
    Propagation is queue-driven: a singleton removes its value from its
    row/column peers, and every inequality a < b trims a below b's largest
    remaining value and b above a's smallest remaining value.  When the
    queue drains, hidden singles in each row/column are assigned.  Search
    branches on the cell with the fewest remaining values (MRV), breaking
    ties toward the most inequality-constrained cell.
    """
    cells = n * n
    full = (1 << n) - 1
    dom = [full] * cells
    for i, g in enumerate(givens):
        if g:
            dom[i] = 1 << (g - 1)

    peers, units = _geometry(n)

    # greater[i]: cells that must exceed i; smaller[i]: cells below i.
    greater = [[] for _ in range(cells)]
    smaller = [[] for _ in range(cells)]
    for a, b in ineqs:
        greater[a].append(b)
        smaller[b].append(a)
    greater = [tuple(x) for x in greater]
    smaller = [tuple(x) for x in smaller]
    degree = [len(greater[i]) + len(smaller[i]) for i in range(cells)]

    def propagate(dom, seed):
        # The parent state was already fully propagated, so a child only
        # needs the queue seeded with the one cell that changed.
        stack = list(seed)
        in_stack = [False] * cells
        for i in stack:
            in_stack[i] = True
        while True:
            while stack:
                i = stack.pop()
                in_stack[i] = False
                d = dom[i]
                if d == 0:
                    return False
                if d & (d - 1) == 0:
                    for p in peers[i]:
                        pd = dom[p]
                        if pd & d:
                            pd &= ~d
                            if pd == 0:
                                return False
                            dom[p] = pd
                            if not in_stack[p]:
                                in_stack[p] = True
                                stack.append(p)
                # i < g  =>  i <= max(g) - 1
                for g in greater[i]:
                    limit = (1 << (dom[g].bit_length() - 1)) - 1
                    nd = dom[i] & limit
                    if nd != dom[i]:
                        if nd == 0:
                            return False
                        dom[i] = nd
                        d = nd
                        if not in_stack[i]:
                            in_stack[i] = True
                            stack.append(i)
                # s < i  =>  i >= min(s) + 1
                lo = (d & -d).bit_length()
                for s in smaller[i]:
                    sd = dom[s]
                    smin = (sd & -sd).bit_length()
                    limit = full ^ ((1 << smin) - 1)
                    nd = dom[i] & limit
                    if nd != dom[i]:
                        if nd == 0:
                            return False
                        dom[i] = nd
                        d = nd
                        if not in_stack[i]:
                            in_stack[i] = True
                            stack.append(i)
                # Re-trim the smaller neighbours against i's new maximum,
                # and the greater neighbours against i's new minimum.
                imax = d.bit_length()
                limit = (1 << (imax - 1)) - 1
                for s in smaller[i]:
                    nd = dom[s] & limit
                    if nd != dom[s]:
                        if nd == 0:
                            return False
                        dom[s] = nd
                        if not in_stack[s]:
                            in_stack[s] = True
                            stack.append(s)
                imin = (d & -d).bit_length()
                limit = full ^ ((1 << imin) - 1)
                for g in greater[i]:
                    nd = dom[g] & limit
                    if nd != dom[g]:
                        if nd == 0:
                            return False
                        dom[g] = nd
                        if not in_stack[g]:
                            in_stack[g] = True
                            stack.append(g)
            # Hidden singles: a value that fits in only one cell of a unit
            # must go there; a value that fits nowhere is a contradiction.
            changed = False
            for unit in units:
                seen = 0
                twice = 0
                for i in unit:
                    d = dom[i]
                    twice |= seen & d
                    seen |= d
                if seen != full:
                    return False
                singles = seen & ~twice
                if singles:
                    for i in unit:
                        d = dom[i]
                        hit = d & singles
                        if hit and hit != d:
                            dom[i] = hit
                            changed = True
                            if not in_stack[i]:
                                in_stack[i] = True
                                stack.append(i)
            if not changed:
                return True

    def search(dom, seed):
        if not propagate(dom, seed):
            return None
        best = -1
        best_count = n + 1
        best_degree = -1
        for i in range(cells):
            d = dom[i]
            if d & (d - 1):
                cnt = d.bit_count()
                if cnt < best_count or (cnt == best_count and degree[i] > best_degree):
                    best = i
                    best_count = cnt
                    best_degree = degree[i]
                    if cnt == 2 and degree[i] >= 4:
                        break
        if best < 0:
            return dom
        d = dom[best]
        while d:
            bit = d & -d
            d ^= bit
            child = dom[:]
            child[best] = bit
            result = search(child, (best,))
            if result is not None:
                return result
        return None

    solved = search(dom, range(cells))
    return [d.bit_length() for d in solved]


def solve_batch(data):
    nums = list(map(int, data.split()))
    pos = 0
    t = nums[pos]
    pos += 1
    out_lines = []
    for _ in range(t):
        n = nums[pos]
        k = nums[pos + 1]
        pos += 2
        givens = nums[pos:pos + n * n]
        pos += n * n
        ineqs = []
        for _ in range(k):
            r1, c1, r2, c2 = nums[pos:pos + 4]
            pos += 4
            ineqs.append((r1 * n + c1, r2 * n + c2))
        grid = solve_puzzle(n, givens, ineqs)
        for r in range(n):
            out_lines.append(" ".join(map(str, grid[r * n:(r + 1) * n])))
    return "\n".join(out_lines) + "\n"


def main():
    try:
        names = [name for name in os.listdir("/input") if name.endswith(".in")]
    except OSError:
        names = []
    if names:
        names.sort()
        name = names[0]
        with open("/input/" + name, "rb") as fh:
            data = fh.read()
        result = solve_batch(data)
        try:
            for old in os.listdir("/output"):
                try:
                    os.remove("/output/" + old)
                except OSError:
                    pass
        except OSError:
            pass
        with open("/output/" + name[:-3] + ".out", "w") as fh:
            fh.write(result)
    else:
        data = sys.stdin.buffer.read()
        if data.split():
            sys.stdout.write(solve_batch(data))


if __name__ == "__main__":
    main()
