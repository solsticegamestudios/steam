Installation Details
====================

You need Python 3.8 or newer and `git <https://git-scm.com/downloads>`_.

``steam[client]`` includes everything for ``SteamClient`` and ``CDNClient``.
If you don't use those, install ``steam`` instead.

.. note::
    These steps use a virtual environment in order to keep your system packages untouched.
    See the `Python documentation <https://docs.python.org/3/library/venv.html>`_ for details.


Linux / macOS
-------------

.. code:: bash

    python3 -m venv env
    source env/bin/activate
    pip install "steam[client] @ git+https://github.com/solsticegamestudios/steam"

.. note::
    On macOS with Python 3.9-3.11, installing takes a few minutes because ``gevent`` has to be compiled.


Windows
-------

1. Download & install Python from https://www.python.org/downloads/windows/
2. Run this in PowerShell

.. code:: powershell

    py -m venv env
    env\Scripts\activate
    pip install "steam[client] @ git+https://github.com/solsticegamestudios/steam"
