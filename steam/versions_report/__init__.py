import sys

def versions_report():
    """Print a report of al dependacy versions, and environment"""

    from steam import __version__
    print(f"steam: {__version__}")

    # dependecy versions
    print("\nDependencies:")

    from importlib.metadata import PackageNotFoundError, version

    for dep in [
                "vdf",
                "protobuf",
                "requests",
                "cachetools",
                "gevent",
                "gevent-eventemitter",
                "pycryptodomex",
                "wsproto",
                "zstandard",
                ]:
        try:
            dep_version = version(dep)
        except PackageNotFoundError:
            dep_version = "Not Installed"

        print(f"{dep:>20}: {dep_version}")

    # python runtime
    print("\nPython runtime:")
    print("          executable: %s" % sys.executable)
    print("             version: %s" % sys.version.replace('\n', ''))
    print("            platform: %s" % sys.platform)

    # system info
    import platform

    print("\nSystem info:")
    print("              system: %s" % platform.system())
    print("             machine: %s" % platform.machine())
    print("             release: %s" % platform.release())
    print("             version: %s" % platform.version())
