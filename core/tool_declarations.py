from core.tools import OPERATIONS


def declarations(registry=OPERATIONS):
    return [{"name": name, "description": op.description, "parameters": op.input_schema}
            for name, op in registry.items() if "desktop_model" in op.sources]


TOOL_DECLARATIONS = declarations()
