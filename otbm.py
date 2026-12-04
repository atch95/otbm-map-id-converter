"""Legacy OTBM tree and tile-attribute helpers."""
import struct

START, END, ESC = 0xFE, 0xFF, 0xFD

def parse_nodes(buf, start=4):
    """Node tree as [type, props bytearray, children] (unescaped props)."""
    stack, root = [], None
    i, n = start, len(buf)
    while i < n:
        b = buf[i]
        if b == START:
            node = [buf[i + 1], bytearray(), []]
            i += 2
            if stack:
                stack[-1][2].append(node)
            else:
                root = node
            stack.append(node)
            continue
        if b == END:
            stack.pop()
            i += 1
            continue
        if b == ESC:
            i += 1
            b = buf[i]
        stack[-1][1].append(b)
        i += 1
    return root


def split_attrs(props, off):
    """-> list of (key, value bytes) from props[off:]. Unknown key stops the parse (returned as ('rest', bytes))."""
    out, p, L = [], off, len(props)
    while p < L:
        k = props[p]
        if k in (1, 2, 6, 7, 11, 13, 19):
            ln = struct.unpack_from("<H", props, p + 1)[0]
            size = 2 + ln
        elif k in (3, 16, 18, 20, 21):
            size = 4
        elif k in (4, 5, 10, 22, 9):
            size = 2
        elif k == 8:
            size = 5
        elif k in (12, 14, 15, 17):
            size = 1
        else:
            out.append(("rest", bytes(props[p:])))
            break
        out.append((k, bytes(props[p + 1:p + 1 + size])))
        p += 1 + size
    return out


def esc(data):
    out = bytearray()
    for b in data:
        if b in (START, END, ESC):
            out.append(ESC)
        out.append(b)
    return bytes(out)


def node(ntype, props, children=b""):
    return bytes([START, ntype]) + esc(props) + children + bytes([END])
