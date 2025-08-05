# tools/__init__.py

from .dummy_tools import register_tools as _reg_dummy
from .metro_tools import register_tools as _reg_metro
# from .rag_tools import register_tools as _reg_rag

# Collector class that mimics the mcp.tool decorator to gather tool definitions
class _Collector:
    def __init__(self):
        self.tools = []

    def tool(self, name=None, description=None, parameters=None):
        def decorator(fn):
            self.tools.append({
                'name': name or fn.__name__,
                'description': description or fn.__doc__ or '',
                'parameters': parameters or {},
                'func': fn
            })
            return fn
        return decorator

# Instantiate collector and register all tools
_collector = _Collector()
# for _reg in (_reg_dummy, _reg_metro, _reg_rag):
for _reg in (_reg_dummy, _reg_metro):
    _reg(_collector)

# Export the complete list of tool metadata
ALL_TOOLS = _collector.tools

__all__ = ['ALL_TOOLS']
