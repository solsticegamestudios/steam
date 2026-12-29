import unittest
from base64 import b64encode
from binascii import crc32
from struct import pack, unpack_from

from steam.core.crypto import symmetric_encrypt
from steam.core.manifest import DepotManifest

FILES = [
    ('bin', 0, 64, []),
    ('bin\\dxsupport.cfg', 1500, 0, [(b'A'*20, 11, 0, 1000, 144), (b'B'*20, 22, 1000, 500, 99)]),
    ('tf\\media\\startupvids.txt', 17, 0, [(b'D'*20, 33, 0, 17, 144)]),
]


def v4_manifest(version=4, filenames_encrypted=0, end_magic=0x16349781):
    mappings = b''

    for filename, size, flags, chunks in FILES:
        mappings += filename.encode('utf-8') + b'\x00'
        mappings += pack('<QI20s20sI', size, flags, b'C'*20, b'N'*20, len(chunks))
        mappings += b''.join(pack('<20sIQII', *chunk) for chunk in chunks)

    data = pack('<II', 0x16349781, version)
    data += pack('<IQII', 440, 1118032470228587934, 1366231164, filenames_encrypted)
    data += pack('<QQ', 825745, 43168)
    data += pack('<III', 3, len(FILES), len(mappings))
    data += pack('<III', 1195249848, 0, 42)

    return data + mappings + pack('<I', end_magic)


class TCDepotManifest(unittest.TestCase):
    def test_v4(self):
        manifest = DepotManifest(v4_manifest())

        self.assertEqual(manifest.version, 4)
        self.assertEqual(manifest.depot_id, 440)
        self.assertEqual(manifest.gid, 1118032470228587934)
        self.assertEqual(manifest.creation_time, 1366231164)
        self.assertEqual(manifest.size_original, 825745)
        self.assertEqual(manifest.size_compressed, 43168)
        self.assertFalse(manifest.filenames_encrypted)
        self.assertEqual(manifest.metadata.unique_chunks, 3)
        self.assertEqual(manifest.metadata.crc_encrypted, 1195249848)

        for file, (filename, size, flags, chunks) in zip(manifest, FILES):
            self.assertEqual(file.filename_raw, filename)
            self.assertEqual(file.size, size)
            self.assertEqual(file.flags, flags)
            self.assertEqual(file.sha_content, b'C'*20)
            self.assertEqual(file.sha_filename, b'N'*20)
            self.assertEqual([(c.sha, c.crc, c.offset, c.cb_original, c.cb_compressed) for c in file.chunks], chunks)

        self.assertEqual(len(manifest), len(FILES))
        self.assertTrue(DepotManifest(v4_manifest(filenames_encrypted=1)).filenames_encrypted)

    def test_v4_serialize(self):
        v4 = DepotManifest(v4_manifest())
        v5 = DepotManifest(v4.serialize())

        self.assertEqual(v5.version, 5)
        self.assertEqual(v5.payload, v4.payload)
        self.assertEqual(v5.metadata, v4.metadata)

    def test_v4_invalid(self):
        with self.assertRaisesRegex(Exception, "Expecting manifest version 4"):
            DepotManifest(v4_manifest(version=3))

        with self.assertRaisesRegex(Exception, "Expecting end of manifest"):
            DepotManifest(v4_manifest(end_magic=0))

    def test_decrypt_filenames(self):
        key = b'K'*32
        manifest = DepotManifest()
        manifest.metadata.filenames_encrypted = True
        manifest.payload.mappings.add(filename=b64encode(symmetric_encrypt(b'bin\\link\x00', key)),
                                      linktarget=b64encode(symmetric_encrypt(b'target\x00', key)))

        manifest.decrypt_filenames(key)
        data = manifest.serialize(compress=False)
        saved = DepotManifest(data)

        self.assertFalse(saved.filenames_encrypted)
        self.assertEqual(saved.payload.mappings[0].filename, 'bin\\link')
        self.assertEqual(saved.payload.mappings[0].linktarget, 'target')

        payload_length = unpack_from('<I', data, 4)[0]
        self.assertEqual(saved.metadata.crc_clear, crc32(data[4:8 + payload_length]))

    def test_iter_files(self):
        manifest = DepotManifest()

        for filename, *_ in FILES:
            manifest.payload.mappings.add(filename=filename)

        self.assertEqual(len(list(manifest.iter_files())), len(FILES))

        for pattern in ('bin/*.cfg', 'bin\\*.cfg', '**/dxsupport.cfg', '**\\dxsupport.cfg'):
            self.assertEqual([f.filename_raw for f in manifest.iter_files(pattern)], ['bin\\dxsupport.cfg'])
