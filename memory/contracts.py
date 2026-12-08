"""Storage boundaries for application code. Existing repositories own synchronization."""
from typing import Protocol


class MemoryReader(Protocol):
    def snapshot(self) -> dict: ...


class LocalMemory:
    def snapshot(self):
        from memory.memory_manager import load_memory

        return load_memory()
