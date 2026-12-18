"""La función principal no debe volver a importar dentro un módulo que ya importa arriba.

Si lo hace, Python lo trata como variable local de TODA la función y los demás subcomandos (incluido `run`, el
arranque del laboratorio) fallan con UnboundLocalError. Pasó el 18-12-2026 y tuvo el laboratorio caído una hora.
"""
import types

import edge_lab.__main__ as m


def test_main_does_not_shadow_module_imports():
    modules = {k for k, v in vars(m).items() if isinstance(v, types.ModuleType)}
    shadowed = modules & set(m.main.__code__.co_varnames)
    assert not shadowed, f"main() vuelve a importar dentro: {shadowed}"
