"""
Appache file parsing examples:

.. code:: python

    >>> from steam.utils.appcache import parse_appinfo, parse_packageinfo

    >>> header, apps = parse_appinfo(open('/d/Steam/appcache/appinfo/appinfo_cd.vdf', 'rb'))
    >>> header
    {'magic': b"*DV\\x07", 'universe': 1}
    >>> next(apps)
    {'appid': 5,
     'size': 45,
     'info_state': 1,
     'last_updated': 1484735377,
     'access_token': 0,
     'sha1': b'\\x87\\xfaCg\\x85\\x80\\r\\xb4\\x90Im\\xdc}\\xb4\\x81\\xeeQ\\x8b\\x825',
     'change_number': 4603827,
     'data_sha1': b'\\x87\\xfaCg\\x85\\x80\\r\\xb4\\x90Im\\xdc}\\xb4\\x81\\xeeQ\\x8b\\x825',
     'data': {'appinfo': {'appid': 5, 'public_only': 1}}}

    >>> header, pkgs = parse_packageinfo(open('/d/Steam/appcache/packageinfo.vdf', 'rb'))
    >>> header
    {'magic': b"'UV\\x06", 'universe': 1}

    >>> next(pkgs)
    {'packageid': 7,
     'sha1': b's\\x8b\\xf7n\\t\\xe5 k#\\xb6-\\x82\\xd2 \\x14k@\\xfeDQ',
     'change_number': 7469765,
     'data': {'7': {'packageid': 7,
       'billingtype': 1,
       'licensetype': 1,
       'status': 0,
       'extended': {'requirespreapproval': 'WithRedFlag'},
       'appids': {'0': 10, '1': 80, '2': 100, '3': 254430},
       'depotids': {'0': 0, '1': 95, '2': 101, '3': 102, '4': 103, '5': 254431},
       'appitems': {}}}}

"""

import struct
from vdf import binary_load

uint32 = struct.Struct('<I')
uint64 = struct.Struct('<Q')
int64 = struct.Struct('<q')

def parse_appinfo(fp, mapper=dict):
    """Parse appinfo.vdf or an appinfo_XX.vdf shard from the Steam appcache folder

    .. note::
        Parse all of the shards to get every app

    :param fp: file-like object
    :param mapper: Python object class to return
    :raises: SyntaxError
    :rtype: (:class:`Generator` returning :class:`dict` by default or mapper class if set)
    :return: (header, apps iterator)
    """
# format:
#   uint32   - MAGIC: "'DV\x07" or "(DV\x07" or b")DV\x07"
#   uint32   - UNIVERSE: 1
#   int64    - OFFSET TO KEY TABLE (added in ")DV\x07")
#   ---- repeated app sections ----
#   uint32   - AppID
#   uint32   - size
#   uint32   - infoState
#   uint32   - lastUpdated
#   uint64   - accessToken
#   20bytes  - SHA1
#   uint32   - changeNumber
#   20bytes  - binary_vdf SHA1 (added in "(DV\x07")
#   variable - binary_vdf
#   ---- end of section ---------
#   uint32   - EOF: 0
#
#   ---- key table ----
#   uint32   - Count of keys
#   char[]   - Null-terminated strings corresponding to field names
#
# shard format:
#   uint32   - MAGIC: "*DV\x07"
#   uint32   - UNIVERSE: 1
#   uint32   - Shard index (the XX in appinfo_XX.vdf)
#   uint32   - Count of shards
#   uint32   - Count of apps
#   uint32   - Size of all index sections
#   uint32   - Count of keys
#   uint32   - Size of the key table
#   uint32   - Size of all data sections
#   uint32   - CRC32 of all index sections and the key table
#   uint32   - CRC32 of the header
#   ---- repeated index sections ----
#   uint32   - AppID
#   uint32   - Offset of the app's data section (from the end of the key table)
#   uint32   - Size of the app's data section
#   uint32   - Size of the rest of this section
#   uint32   - changeNumber
#   uint32   - lastUpdated
#   uint64   - accessToken
#   uint8    - prerelease (instead of infoState)
#   20bytes  - SHA1
#   variable - Values derived from binary_vdf (type, parent, ReleaseState, etc)
#   ---- end of section ---------
#
#   ---- key table ----
#   char[]   - Null-terminated strings corresponding to field names
#
#   ---- repeated data sections ----
#   20bytes  - binary_vdf SHA1
#   variable - binary_vdf
#   ---- end of section ---------
#
# See https://github.com/xPaw/SteamAppInfo#shard-files-version-42

    magic = fp.read(4)
    if magic[1:] != b"DV\x07":
        raise SyntaxError("Invalid magic, got %s" % repr(magic))

    appinfo_version = magic[0]
    if appinfo_version < 39 or appinfo_version > 42:
        raise SyntaxError("Invalid version, got %d" % appinfo_version)

    universe = uint32.unpack(fp.read(4))[0]
    key_table = None


    def read_key_table(key_count):
        key_table = []
        # Read all null-terminated strings into a list
        for _ in range(0, key_count):
            field_name = bytearray()
            while True:
                char = fp.read(1)

                if not char:
                    raise SyntaxError("Unterminated key table")

                field_name += char

                if field_name[-1] == 0:
                    field_name = field_name[0:-1]
                    field_name = field_name.decode("utf-8", "replace")

                    key_table.append(field_name)
                    break
        return key_table


    def app_shards_iter():
        _shard_index = uint32.unpack(fp.read(4))[0]
        _shard_count = uint32.unpack(fp.read(4))[0]
        app_count = uint32.unpack(fp.read(4))[0]
        index_size = uint32.unpack(fp.read(4))[0]
        key_count = uint32.unpack(fp.read(4))[0]
        key_table_size = uint32.unpack(fp.read(4))[0]
        _data_size = uint32.unpack(fp.read(4))[0]
        _checksum_index = uint32.unpack(fp.read(4))[0]
        _checksum_header = uint32.unpack(fp.read(4))[0]

        index_pos = fp.tell()
        key_pos = index_pos + index_size
        data_pos = key_pos + key_table_size

        fp.seek(key_pos)
        key_table = read_key_table(key_count)

        fp.seek(index_pos)
        for _ in range(0, app_count):
            appid = uint32.unpack(fp.read(4))[0]
            data_offset = uint32.unpack(fp.read(4))[0]
            data_size = uint32.unpack(fp.read(4))[0]
            summary_size = uint32.unpack(fp.read(4))[0]
            next_entry = fp.tell() + summary_size

            app = {
                'appid': appid,
                'size': data_size,
                'change_number': uint32.unpack(fp.read(4))[0],
                'last_updated': uint32.unpack(fp.read(4))[0],
                'access_token': uint64.unpack(fp.read(8))[0],
                'info_state': 1 if fp.read(1)[0] else 2,  # 1 = prerelease, 2 = normal
                'sha1': fp.read(20),
            }

            fp.seek(data_pos + data_offset)
            data_end = fp.tell() + data_size
            app['data_sha1'] = fp.read(20)
            app['data'] = binary_load(fp, key_table=key_table, mapper=mapper)

            if fp.tell() != data_end:
                raise SyntaxError("Invalid data size for app %d" % appid)

            fp.seek(next_entry)

            yield app


    def apps_iter():
        while True:
            appid = uint32.unpack(fp.read(4))[0]

            if appid == 0:
                break

            app = {
                'appid': appid,
                'size': uint32.unpack(fp.read(4))[0],
                'info_state': uint32.unpack(fp.read(4))[0],
                'last_updated': uint32.unpack(fp.read(4))[0],
                'access_token': uint64.unpack(fp.read(8))[0],
                'sha1': fp.read(20),
                'change_number': uint32.unpack(fp.read(4))[0],
            }

            if magic != b"'DV\x07":
                app['data_sha1'] = fp.read(20)

            # 'key_table' will be None for older 'appinfo.vdf' files which
            # use self-contained binary VDFs.
            app['data'] = binary_load(fp, key_table=key_table, mapper=mapper)

            yield app


    if appinfo_version >= 42:
        return ({
                'magic': magic,
                'universe': universe,
                },
                app_shards_iter()
                )

    if appinfo_version >= 41:  # b')'
        # appinfo.vdf V29 stores list of keys in separate table at the
        # end of the file to reduce size. Retrieve it and pass it to the VDF
        # parser later.
        key_table_offset = struct.unpack('q', fp.read(8))[0]
        offset = fp.tell()
        fp.seek(key_table_offset)
        key_count = uint32.unpack(fp.read(4))[0]

        key_table = read_key_table(key_count)

        # Rewind to the beginning of the file after the header:
        # we can now parse the rest of the file.
        fp.seek(offset)

    return ({
              'magic': magic,
              'universe': universe,
            },
            apps_iter()
            )

def parse_packageinfo(fp, mapper=dict):
    """Parse packageinfo.vdf from the Steam appcache folder

    :param fp: file-like object
    :param mapper: Python object class to return
    :raises: SyntaxError
    :rtype: (:class:`Generator` returning :class:`dict` by default or mapper class if set)
    :return: (header, packages iterator)
    """
# format:
#   uint32   - MAGIC: b"'UV\x06" or b"(UV\x06"
#   uint32   - UNIVERSE: 1
#   ---- repeated package sections ----
#   uint32   - PackageID
#   20bytes  - SHA1
#   uint32   - changeNumber
#   uint64   - token           (only on b"(UV\x06")
#   variable - binary_vdf
#   ---- end of section ---------
#   uint32   - EOF: 0xFFFFFFFF

    magic = fp.read(4)
    if magic not in (b"'UV\x06", b"(UV\x06"):
        raise SyntaxError("Invalid magic, got %s" % repr(magic))

    universe = uint32.unpack(fp.read(4))[0]

    def pkgs_iter():
        while True:
            packageid = uint32.unpack(fp.read(4))[0]

            if packageid == 0xFFFFFFFF:
                break

            pkg = {
                'packageid': packageid,
                'sha1': fp.read(20),
                'change_number': uint32.unpack(fp.read(4))[0],
            }

            if magic == b"(UV\x06":
                pkg['token'] = uint64.unpack(fp.read(8))[0]

            pkg['data'] = binary_load(fp, mapper=mapper)

            yield pkg


    return ({
              'magic': magic,
              'universe': universe,
            },
            pkgs_iter()
            )
