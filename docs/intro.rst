.. include:: global.rst

Intro - steam |version|
=======================

|today|

|license|

A python module for interacting with various parts of Steam_.

Supports Python ``3.8-3.15`` and PyPy ``3.11-3.12``.

Features
========

* :doc:`SteamClient <api/steam.client>` - communication with the steam network based on ``gevent``
* :doc:`CDNClient <api/steam.client.cdn>` - access to Steam content depots
* :doc:`WebAuth <api/steam.webauth>` - authentication for access to ``store.steampowered.com`` and ``steamcommunity.com``
* :doc:`WebAPI <api/steam.webapi>` - simple API for Steam's Web API with automatic population of interfaces
* :doc:`SteamAuthenticator <api/steam.guard>` - enable/disable/manage two factor authentication for Steam accounts
* :doc:`SteamID <api/steam.steamid>` - convert between the various ID representations with ease
* :doc:`Master Server Query Protocol <api/steam.game_servers>` - query masters servers directly or via ``SteamClient``

Checkout the :doc:`user_guide` for examples, or the :doc:`api/steam` for details.

For questions, issues, or general curiosity, visit the repo at `https://github.com/solsticegamestudios/steam <https://github.com/solsticegamestudios/steam>`_.

Like using the command line? Try `steamctl <https://github.com/ValvePython/steamctl>`_ tool

Quick install
=============

For system specific details, see :doc:`install`.

.. warning::
    Only ValvePython's (out of date) version is on PyPI.

Install directly from the ``github`` repository::

    # cutting edge from master
    pip install "steam[client] @ git+https://github.com/solsticegamestudios/steam"

    # specific version tag (e.g. v2.0.0-alpha1)
    pip install "steam[client] @ git+https://github.com/solsticegamestudios/steam@v2.0.0-alpha1"
    # without SteamClient extras (only when using parts that do not rely on gevent and protobufs)
    pip install "steam @ git+https://github.com/solsticegamestudios/steam@v2.0.0-alpha1"
