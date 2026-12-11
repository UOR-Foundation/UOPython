"""BLAKE3 (default hash mode, 32-byte output), in pure Python, so the register needs nothing installed."""
IV = [0x6A09E667, 0xBB67AE85, 0x3C6EF372, 0xA54FF53A, 0x510E527F, 0x9B05688C, 0x1F83D9AB, 0x5BE0CD19]
PERM = [2, 6, 3, 10, 7, 0, 4, 13, 1, 11, 12, 5, 9, 14, 15, 8]
CHUNK_START, CHUNK_END, PARENT, ROOT = 1, 2, 4, 8
M = 0xFFFFFFFF


def _g(v, a, b, c, d, x, y):
    v[a] = (v[a] + v[b] + x) & M
    v[d] = ((v[d] ^ v[a]) >> 16 | (v[d] ^ v[a]) << 16) & M
    v[c] = (v[c] + v[d]) & M
    v[b] = ((v[b] ^ v[c]) >> 12 | (v[b] ^ v[c]) << 20) & M
    v[a] = (v[a] + v[b] + y) & M
    v[d] = ((v[d] ^ v[a]) >> 8 | (v[d] ^ v[a]) << 24) & M
    v[c] = (v[c] + v[d]) & M
    v[b] = ((v[b] ^ v[c]) >> 7 | (v[b] ^ v[c]) << 25) & M


def _compress(cv, block, counter, length, flags):
    m = [int.from_bytes(block[i:i + 4], "little") for i in range(0, 64, 4)]
    v = cv[:] + IV[:4] + [counter & M, counter >> 32 & M, length, flags]
    for r in range(7):
        _g(v, 0, 4, 8, 12, m[0], m[1]); _g(v, 1, 5, 9, 13, m[2], m[3])
        _g(v, 2, 6, 10, 14, m[4], m[5]); _g(v, 3, 7, 11, 15, m[6], m[7])
        _g(v, 0, 5, 10, 15, m[8], m[9]); _g(v, 1, 6, 11, 12, m[10], m[11])
        _g(v, 2, 7, 8, 13, m[12], m[13]); _g(v, 3, 4, 9, 14, m[14], m[15])
        if r < 6:
            m = [m[p] for p in PERM]
    return [v[i] ^ v[i + 8] for i in range(8)]


def _chunk(data, counter):
    """The chaining value and last-block arguments of one chunk (at most 1024 bytes), without ROOT."""
    blocks = [data[i:i + 64] for i in range(0, len(data), 64)] or [b""]
    cv = IV[:]
    for i, b in enumerate(blocks):
        flags = (CHUNK_START if i == 0 else 0) | (CHUNK_END if i == len(blocks) - 1 else 0)
        if i == len(blocks) - 1:
            return cv, b.ljust(64, b"\0"), counter, len(b), flags
        cv = _compress(cv, b, counter, 64, flags)


def _words(b):
    return b"".join(w.to_bytes(4, "little") for w in b)


def blake3_hex(data: bytes) -> str:
    chunks = [data[i:i + 1024] for i in range(0, len(data), 1024)] or [b""]
    if len(chunks) == 1:
        cv, block, counter, length, flags = _chunk(chunks[0], 0)
        return _words(_compress(cv, block, counter, length, flags | ROOT)).hex()
    nodes = []
    for i, c in enumerate(chunks):
        cv, block, counter, length, flags = _chunk(c, i)
        nodes.append(_compress(cv, block, counter, length, flags))
    # The left subtree holds the largest power of two of chunks, as the incremental hasher builds it.
    def cv_of(lo, hi):
        if hi - lo == 1:
            return nodes[lo]
        left = 1 << ((hi - lo - 1).bit_length() - 1)
        return _compress(IV[:], _words(cv_of(lo, lo + left)) + _words(cv_of(lo + left, hi)), 0, 64, PARENT)
    left = 1 << ((len(chunks) - 1).bit_length() - 1)
    block = _words(cv_of(0, left)) + _words(cv_of(left, len(chunks)))
    return _words(_compress(IV[:], block, 0, 64, PARENT | ROOT)).hex()
