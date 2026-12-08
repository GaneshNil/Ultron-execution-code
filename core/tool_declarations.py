from core.policy import OPERATIONS

TOOL_DECLARATIONS = [
    {"name": name, "description": op.description, "parameters": {
        "type": "OBJECT", "properties": {k: {"type": "STRING"} for k in op.fields},
        "required": list(op.fields)}}
    for name, op in OPERATIONS.items()
]
