"""The tool catalog: tools.db in the data folder.

One tool per line:

    tool_id|name|category|status|kit

status is ok, repair or retired. kit is the code of the workshop kit that the tool belongs
to, or empty.
"""

import os
from dataclasses import dataclass

from toolshed import config

STATUSES = ("ok", "repair", "retired")


@dataclass
class Tool:
    tool_id: str
    name: str
    category: str
    status: str = "ok"
    kit: str = ""

    @property
    def lendable(self):
        return self.status == "ok"


def _path():
    return config.data_path(config.TOOLS_FILE)


def _parse(line):
    parts = [p.strip() for p in line.split("|")]
    while len(parts) < 5:
        parts.append("")
    tool_id, name, category, status, kit = parts[:5]
    status = status or "ok"
    if status not in STATUSES:
        raise ValueError(f"tool {tool_id}: unknown status {status!r}")
    return Tool(tool_id, name, category, status, kit)


def list_tools(path=None):
    path = path or _path()
    if not os.path.exists(path):
        return []
    with open(path, encoding="utf-8") as fh:
        return [_parse(l.rstrip("\n")) for l in fh if l.strip() and not l.startswith("#")]


def get_tool(tool_id, path=None):
    for tool in list_tools(path):
        if tool.tool_id == tool_id:
            return tool
    raise KeyError(f"no tool {tool_id}")


def kit_tools(kit, path=None):
    return [t for t in list_tools(path) if t.kit == kit]


def set_status(tool_id, status, path=None):
    if status not in STATUSES:
        raise ValueError(f"unknown status {status!r}")
    path = path or _path()
    tools = list_tools(path)
    for tool in tools:
        if tool.tool_id == tool_id:
            tool.status = status
            break
    else:
        raise KeyError(f"no tool {tool_id}")
    tmp = f"{path}.tmp"
    with open(tmp, "w", encoding="utf-8") as fh:
        fh.write("# tool_id|name|category|status|kit\n")
        for t in tools:
            fh.write(f"{t.tool_id}|{t.name}|{t.category}|{t.status}|{t.kit}\n")
    os.replace(tmp, path)
    return tool
