"""Remap legacy OTBM item IDs using the source and destination item catalogs."""

import argparse
from collections import Counter
from pathlib import Path
import struct

import otb
import otbm


def serialize(tree):
    kind, properties, children = tree
    return otbm.node(kind, properties, b"".join(serialize(child) for child in children))


def convert(tree, source_ids, destination_ids, target_header, fallback_same_id=False):
    """Update the map in place and return kept and discarded item counts."""
    client_to_destination = {}
    for server_id, (_, client_id) in sorted(destination_ids.items()):
        if client_id:
            client_to_destination.setdefault(client_id, server_id)
    mapped = {
        source_id: client_to_destination.get(client_id)
        for source_id, (_, client_id) in source_ids.items()
    }
    stats, dropped = Counter(), Counter()

    def remap(source_id):
        destination = mapped.get(source_id)
        if destination is None and fallback_same_id and source_id in destination_ids:
            destination = source_id
        if destination is None:
            dropped[source_id] += 1
        else:
            stats["same" if destination == source_id else "changed"] += 1
        return destination

    def keep_item(item):
        if item[0] != 6:
            return True
        destination = remap(struct.unpack_from("<H", item[1])[0])
        if destination is None:
            return False
        struct.pack_into("<H", item[1], 0, destination)
        item[2][:] = [child for child in item[2] if keep_item(child)]
        return True

    map_data = next((child for child in tree[2] if child[0] == 2), None)
    if map_data is None or len(tree[1]) < 16 or len(target_header) < 16:
        raise ValueError("Expected legacy OTBM map data and 16-byte root headers")
    for area in map_data[2]:
        if area[0] != 4:
            continue
        for kind, properties, children in area[2]:
            if kind not in (5, 14):
                continue
            offset = 2 if kind == 5 else 6
            updated = bytearray(properties[:offset])
            for key, value in otbm.split_attrs(properties, offset):
                if key == "rest":
                    stats["unparsed_tile_tails"] += 1
                    updated.extend(value)
                elif key == 9:
                    destination = remap(struct.unpack("<H", value)[0])
                    if destination is not None:
                        updated.extend(bytes([key]) + struct.pack("<H", destination))
                else:
                    updated.extend(bytes([key]) + value)
            properties[:] = updated
            children[:] = [child for child in children if keep_item(child)]
    version = struct.unpack_from("<I", tree[1])[0]
    struct.pack_into("<I", tree[1], 0, min(version, 2))
    tree[1][8:16] = target_header[8:16]
    return stats, dropped


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--map", required=True, type=Path, help="Source .otbm map")
    parser.add_argument("--src-otb", required=True, type=Path, help="Source server's items.otb")
    parser.add_argument("--dst-otb", required=True, type=Path, help="Destination server's items.otb")
    parser.add_argument("--dst-map", required=True, type=Path, help="Known-good legacy map for the destination header")
    parser.add_argument("--out", required=True, type=Path, help="New output map file")
    parser.add_argument("--fallback-same-id", action="store_true", help="Keep an unmapped numeric ID if it exists in the destination catalog")
    args = parser.parse_args()
    try:
        if args.out.exists():
            raise ValueError("Choose a new output file. Existing files are preserved.")
        source_ids = otb.index(otb.parse(args.src_otb.read_bytes()))
        destination_ids = otb.index(otb.parse(args.dst_otb.read_bytes()))
        if not source_ids or not destination_ids:
            raise ValueError("Both catalogs must contain legacy item IDs")
        tree = otbm.parse_nodes(args.map.read_bytes())
        destination = otbm.parse_nodes(args.dst_map.read_bytes())
        if tree is None or destination is None:
            raise ValueError("Both maps must contain an OTBM tree")
        stats, dropped = convert(tree, source_ids, destination_ids, destination[1], args.fallback_same_id)
        payload = b"\x00" * 4 + serialize(tree)
        with args.out.open("xb") as stream:
            stream.write(payload)
    except (OSError, ValueError, AssertionError, IndexError, AttributeError, struct.error) as error:
        parser.exit(1, f"Conversion failed: {error or 'Unsupported or invalid legacy file'}\n")
    kept = stats['changed'] + stats['same']
    print(f"Kept {kept} item references, including {stats['changed']} remapped. Dropped {sum(dropped.values())}.")
    if dropped:
        print("Most common dropped source IDs:", dropped.most_common(12))
    if stats['unparsed_tile_tails']:
        print(f"Copied unrecognized attribute tails on {stats['unparsed_tile_tails']} tiles without remapping their contents.")


if __name__ == "__main__":
    main()
