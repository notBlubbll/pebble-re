"""One native-check definition file per native mod.

``_re/native_check.py`` imports every ``*.py`` here (except ``common.py``) and
merges its ``HOOKS`` dict, so a port agent only touches their own file.  See
``_re/native_check.py``'s docstring for the spec structure.

Server-owned native mods do not add files here: their check ships next to the
Rust module at ``<znw_pb-server>/mods/<name>/native/native_check*.py`` and is
discovered through the extra-mod roots.
"""
