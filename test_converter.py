from pathlib import Path
import struct
import subprocess
import sys
from tempfile import TemporaryDirectory
import unittest

import otb
import otbm
from convert_map_ids import serialize


def header(version, item_minor):
    return bytearray(struct.pack('<IHHII', version, 512, 512, 3, item_minor))


def catalog(*pairs):
    items = [otb.Node(0, struct.pack('<IBHHBHH', 0, 0x10, 2, sid, 0x11, 2, cid)) for sid, cid in pairs]
    return otb.serialize(otb.Node(0, children=items))


class ConverterTests(unittest.TestCase):
    def test_cli_converts_inline_and_nested_items_and_preserves_existing_output(self):
        item = [6, bytearray(struct.pack('<H', 20)), []]
        container = [6, bytearray(struct.pack('<H', 10)), [item]]
        removed = [6, bytearray(struct.pack('<H', 30)), []]
        tile = [5, bytearray(b'\x01\x02\x09' + struct.pack('<H', 10)), [container, removed]]
        source = [0, header(3, 22), [[2, bytearray(), [[4, bytearray(5), [tile]]]]]]
        reference = [0, header(2, 11), [[2, bytearray(), []]]]
        with TemporaryDirectory() as directory:
            directory = Path(directory)
            source_map, target_map, source_otb, target_otb, output = [directory / name for name in ('source.otbm', 'target.otbm', 'source.otb', 'target.otb', 'output.otbm')]
            source_map.write_bytes(bytes(4) + serialize(source))
            target_map.write_bytes(bytes(4) + serialize(reference))
            source_otb.write_bytes(catalog((10, 123), (20, 124), (30, 125)))
            target_otb.write_bytes(catalog((101, 123), (100, 123), (200, 124)))
            command = [sys.executable, str(Path(__file__).with_name('convert_map_ids.py')), '--map', str(source_map), '--dst-map', str(target_map), '--src-otb', str(source_otb), '--dst-otb', str(target_otb), '--out', str(output)]
            result = subprocess.run(command, capture_output=True, text=True, check=True)
            self.assertIn('Dropped 1', result.stdout)
            payload = output.read_bytes()
            converted = otbm.parse_nodes(payload)
            self.assertEqual(converted[1], reference[1])
            converted_tile = converted[2][0][2][0][2][0]
            self.assertEqual(struct.unpack_from('<H', converted_tile[1], 3)[0], 100)
            self.assertEqual(len(converted_tile[2]), 1)
            self.assertEqual(struct.unpack('<H', converted_tile[2][0][1])[0], 100)
            self.assertEqual(struct.unpack('<H', converted_tile[2][0][2][0][1])[0], 200)
            self.assertNotEqual(subprocess.run(command, capture_output=True).returncode, 0)
            self.assertEqual(output.read_bytes(), payload)
