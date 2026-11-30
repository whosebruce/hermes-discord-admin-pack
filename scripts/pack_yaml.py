"""YAML for the pack's helper scripts, on whichever library the Python at hand has.

Hermes dropped PyYAML for ruamel.yaml in September 2026, so the Hermes venv has only ruamel.
With ruamel, edit() keeps a config file's comments and layout; with PyYAML it cannot.
"""
from __future__ import annotations

import io
from typing import Any

try:  # the Hermes venv
    from ruamel.yaml import YAML as _RuamelYAML
except ImportError:  # a plain Python with PyYAML
    _RuamelYAML = None
    import yaml as _pyyaml


def _ruamel(typ: str):
    parser = _RuamelYAML(typ=typ)
    parser.default_flow_style = False
    parser.allow_unicode = True
    parser.width = 4096  # never re-wrap a long line the operator wrote
    if typ == "rt":
        parser.preserve_quotes = True
    else:
        parser.sort_base_mapping_type_on_output = False
    return parser


def _dump(parser, data: Any) -> str:
    stream = io.StringIO()
    parser.dump(data, stream)
    return stream.getvalue()


def load(text: str) -> Any:
    """Parse into plain dicts and lists."""
    if _RuamelYAML is None:
        return _pyyaml.safe_load(text)
    return _ruamel("safe").load(text)


def dump(data: Any) -> str:
    """Render plain data, keys in the order given."""
    if _RuamelYAML is None:
        return _pyyaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    return _dump(_ruamel("safe"), data)


def load_for_edit(text: str) -> Any:
    """Parse a file that will be changed and written back with dump_edited()."""
    if _RuamelYAML is None:
        return _pyyaml.safe_load(text)
    return _ruamel("rt").load(text)


def dump_edited(data: Any) -> str:
    """Render what load_for_edit() returned; comments survive when ruamel is in use."""
    if _RuamelYAML is None:
        return _pyyaml.safe_dump(data, sort_keys=False, allow_unicode=True)
    return _dump(_ruamel("rt"), data)
