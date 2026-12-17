from edge_lab.help_text import HELP


def test_help_lists_every_cli_command_and_fits_telegram():
    import re
    src = open("edge_lab/__main__.py").read()
    cmds = set(re.findall(r'add_parser\("([a-z-]+)"', src)) - {"run", "trend-preview", "liquidations"}
    missing = [c for c in cmds if c not in HELP]
    assert not missing, missing
    for t in ("/ayuda", "/estado", "/parar", "/reanudar", "/deshacer"):
        assert t in HELP
    assert len(HELP) < 4096  # límite de un mensaje de Telegram
