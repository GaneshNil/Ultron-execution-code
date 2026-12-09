"""The static, reviewed tool catalogue. No tool discovery at runtime."""
from collections.abc import Callable
from dataclasses import dataclass
from hashlib import sha256
from types import MappingProxyType

from core.errors import Denied

_OUTPUT_FIELDS = {
    "untrusted_document": {"untrusted_document": str},
    "metrics": {
        "cpu_percent": (int, float), "ram_percent": (int, float),
        "ram_used_gb": (int, float), "ram_total_gb": (int, float),
        "uptime": str, "process_count": int, "gpu_percent": (int, float, type(None)),
        "cpu_temp_c": (int, float, type(None)),
    },
}
_JSON_TYPES = {str: "string", int: "integer", float: "number", type(None): "null"}


def _json_field(expected):
    if isinstance(expected, tuple):
        return {"type": [_JSON_TYPES[kind] for kind in expected]}
    return {"type": _JSON_TYPES[expected]}


@dataclass(frozen=True)
class Operation:
    risk: int
    fields: tuple[str, ...]
    description: str
    handler: Callable
    dependency: str
    output: str = "text"
    native_capability: str | None = None
    resource_owner: str | None = None
    timeout: float = 3
    sources: tuple[str, ...] = ("desktop_model",)
    cancellation: str = "before the effect begins"
    audit: str = "redacted decision and outcome"
    mutates: bool = False
    optional: tuple[str, ...] = ()

    @property
    def input_schema(self):
        return {"type": "OBJECT", "properties": {field: {"type": "INTEGER" if field == "max_results" else "STRING"} for field in self.fields + self.optional},
                "required": list(self.fields)}

    @property
    def output_schema(self):
        if self.output == "records":
            return {"type": "array", "items": {"type": "object"}}
        if self.output == "text":
            return {"type": "string"}
        fields = _OUTPUT_FIELDS[self.output]
        return {"type": "object", "required": list(fields), "additionalProperties": False,
                "properties": {key: _json_field(kind) for key, kind in fields.items()}}

    def accepts_result(self, result):
        if self.output == "records":
            return isinstance(result, list) and len(result) <= 128 and all(isinstance(item, dict) for item in result)
        if self.output == "text":
            return isinstance(result, str)
        fields = _OUTPUT_FIELDS[self.output]
        return (isinstance(result, dict) and result.keys() == fields.keys()
                and all(isinstance(result[key], kind) for key, kind in fields.items()))


def _save_note(workspace, request, args, native, before_effect):
    workspace.save_note(args["name"], args["content"].encode(), request.resource, before_write=before_effect)
    return "Saved for future desktop conversations."


def _write_draft(workspace, request, args, native, before_effect):
    workspace.add("desktop", args["name"], args["content"].encode(), before_write=before_effect)
    return "Created in local ULTRON workspace."


def _read_draft(workspace, request, args, native, before_effect):
    data = workspace.read("desktop", args["name"])
    if sha256(data).hexdigest() != request.resource:
        raise Denied("File changed after review.")
    return {"untrusted_document": data.decode()}


def _status(workspace, request, args, native, before_effect):
    from actions.system_monitor import get_system_status

    return get_system_status()


def _discover(workspace, request, args, native, before_effect):
    from core.app_catalog import describe_apps
    return describe_apps(args.get("query", ""))


def _native(workspace, request, args, native, before_effect):
    return native()


def _windows(risk, fields, description, capability):
    return Operation(risk, fields, description, _native, "windows", native_capability=capability, mutates=True)


_DRAFT = ("name", "content")
OPERATIONS = MappingProxyType({
    "system_status": Operation(0, (), "Read aggregate CPU, RAM, uptime and process count.",
                               _status, "psutil", output="metrics"),
    "list_directory": Operation(0, (), "List bounded names, types and references under Documents (default), Desktop, Downloads or the locally selected project. Use relative subpath.",
                                _native, "host", output="records", optional=("location", "subpath", "max_results"), timeout=12),
    "search_files": Operation(0, ("query",), "Search a Known Folder by partial filename or wildcard. Returns relative names and session references only.",
                              _native, "host", output="records", optional=("location", "subpath", "max_results"), timeout=12),
    "find_projects": Operation(0, (), "Find Git or manifest projects under Documents (default), Desktop, Downloads or project. Use the returned reference for opening or coding.",
                               _native, "host", output="records", optional=("location", "subpath", "query", "max_results"), timeout=12),
    "open_in_ide": Operation(2, ("reference",), "Open a discovered reference in Visual Studio Code or Antigravity IDE after native review.",
                             _native, "host", optional=("application",), mutates=True, timeout=18),
    "open_path": Operation(2, ("reference",), "Open a discovered folder in File Explorer or file in a supported editor after native review.",
                           _native, "host", optional=("application",), mutates=True, timeout=18),
    "read_authorized_file": Operation(3, ("reference",), "Preview a discovered small UTF-8 file locally and share the exact reviewed text with Gemini.",
                                      _native, "host", output="untrusted_document"),
    "discover_apps": Operation(0, (), "Find installed Windows applications by optional query. Returns safe IDs, names, categories and launch eligibility.",
                               _discover, "windows", output="records", optional=("query",), timeout=12),
    "open_app": Operation(2, ("app_name",), "Open one installed Windows app using its exact name, alias or discovered ID. Requires local approval unless a basic launch is enabled.",
                          _native, "windows", native_capability="app_launch", mutates=True, timeout=15),
    "desktop_control": _windows(1, ("action",), "Adjust Windows audio by one volume_up, volume_down or volume_mute step.", "volume"),
    "web_search": _windows(3, ("query",), "Open a Google search in the default browser after local approval.", "approved_link"),
    "weather_report": _windows(3, ("city",), "Open a Google weather search after local approval.", "approved_link"),
    "browser_control": _windows(3, ("site",), "Open the Google, YouTube or Wikipedia homepage in your default browser.", "approved_link"),
    "youtube_video": _windows(3, ("query",), "Search YouTube in the default browser.", "approved_link"),
    "flight_finder": _windows(3, ("query",), "Open a Google Flights search. Booking requires manual interaction.", "approved_link"),
    "send_message": _windows(3, ("phone", "message"), "Open a WhatsApp draft for this international number. Review and send manually.", "approved_link"),
    "save_memory": Operation(2, _DRAFT, "Save or update a personal note for future desktop Gemini conversations.",
                             _save_note, "workspace", resource_owner="memory", mutates=True),
    "code_helper": Operation(2, _DRAFT, "Save a generated code draft for local review.", _write_draft, "workspace", mutates=True),
    "dev_agent": Operation(2, _DRAFT, "Save generated source as an inert draft in the ULTRON workspace. Never execute it.", _write_draft, "workspace", mutates=True),
    "file_controller": Operation(2, _DRAFT, "Create a new UTF-8 text file in the ULTRON workspace.", _write_draft, "workspace", mutates=True),
    "file_processor": Operation(3, ("name",), "Share a local workspace UTF-8 file with Gemini for text analysis.",
                                _read_draft, "workspace", output="untrusted_document", resource_owner="desktop"),
    "read_draft": Operation(3, ("name",), "Share a local workspace text draft with this Gemini conversation for review.",
                            _read_draft, "workspace", output="untrusted_document", resource_owner="desktop"),
})
