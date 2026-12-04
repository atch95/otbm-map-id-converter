"""Legacy items.otb reader and node writer."""
import struct

START, END, ESC = 0xFE, 0xFF, 0xFD

class Node:
    def __init__(self, ntype, data=b"", children=None):
        self.type, self.data, self.children = ntype, bytearray(data), children or []


def parse(buf):
    assert buf[:4] == b"\0\0\0\0"
    pos = 4
    stack, root = [], None
    cur = None
    esc = False
    while pos < len(buf):
        b = buf[pos]
        if esc:
            cur.data.append(b); esc = False
        elif b == ESC:
            esc = True
        elif b == START:
            node = Node(buf[pos + 1])
            pos += 1
            if stack:
                stack[-1].children.append(node)
            else:
                root = node
            stack.append(node)
            cur = node
        elif b == END:
            stack.pop()
            cur = stack[-1] if stack else None
        else:
            cur.data.append(b)
        pos += 1
    return root


def _write(node, out):
    out.append(START); out.append(node.type)
    for b in node.data:
        if b in (START, END, ESC):
            out.append(ESC)
        out.append(b)
    for c in node.children:
        _write(c, out)
    out.append(END)


def serialize(root):
    out = bytearray(b"\0\0\0\0")
    _write(root, out)
    return bytes(out)


def attrs(node):
    d, p = {}, 4
    data = node.data
    while p + 3 <= len(data):
        t, ln = data[p], data[p + 1] | data[p + 2] << 8
        d[t] = bytes(data[p + 3:p + 3 + ln])
        p += 3 + ln
    return d


def index(root):
    """server id -> (node, client id)"""
    res = {}
    for n in root.children:
        a = attrs(n)
        if 0x10 in a and len(a[0x10]) == 2:
            res[struct.unpack("<H", a[0x10])[0]] = (n, struct.unpack("<H", a[0x11])[0] if len(a.get(0x11, b"")) == 2 else 0)
    return res
