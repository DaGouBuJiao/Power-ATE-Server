"""Explicit dependency injection for independently extracted business flows."""
import importlib
import ast
import inspect
import textwrap
from pathlib import Path


def patch_business_symbol(monkeypatch, name, value, **kwargs):
    """Replace a shared dependency where used, without touching real instruments.

    Flow tests deliberately share a virtual clock across collaborating modules.
    Unlike patching the old facade globals, this names the actual ownership.
    """
    import src.core.testing as package
    modules = ['src.core.test_engine']
    modules += ['src.core.testing.' + p.stem for p in Path(package.__file__).parent.glob('*.py')
                if p.stem != '__init__']
    found = False
    for module_name in modules:
        module = importlib.import_module(module_name)
        if hasattr(module, name):
            monkeypatch.setattr(module, name, value, **kwargs)
            found = True
    if not found:
        raise AttributeError('Business dependency does not exist: ' + name)


def engine_ast():
    """Inspect actual inherited methods, so structural guards survive file moves."""
    from src.core.test_engine import TestEngine
    body, seen = [], set()
    for base in TestEngine.__mro__:
        if base is object:
            continue
        node = ast.parse(textwrap.dedent(inspect.getsource(base))).body[0]
        for member in node.body:
            if isinstance(member, (ast.FunctionDef, ast.AsyncFunctionDef)):
                if member.name in seen:
                    continue
                seen.add(member.name)
                body.append(member)
    return ast.Module(body=[ast.ClassDef(name='TestEngine', bases=[], keywords=[], body=body,
                                       decorator_list=[])], type_ignores=[])


def engine_source():
    return ast.unparse(ast.fix_missing_locations(engine_ast()))


def wire_application_records(engine, app_state):
    """Explicit domain-event/application-repository adapter for integration fakes."""
    from src.domain.test_types import normalize_test_type, BY_ID
    callbacks = {BY_ID[normalize_test_type(key)].event: app_state._make_data_callback(reg)
                 for key, reg in app_state._TEST_REGISTRY.items()}
    previous = engine._emit
    def emit(key, *args):
        previous(key, *args)
        callback = callbacks.get(key)
        if callback is not None:
            callback(*args)
    engine._emit = emit
