from __future__ import annotations

import sys

try:
    from ui_qt.app import main
except ModuleNotFoundError as exc:  # PySide6 ausente: rode dentro da venv do projeto
    missing = exc.name or ""
    if missing == "PySide6" or missing.startswith("PySide6"):
        print(
            "UKA Kitchen: o módulo PySide6 não foi encontrado neste Python.\n"
            "\n"
            "Crie o ambiente virtual do projeto uma única vez:\n"
            "  python3 -m venv .venv\n"
            "  .venv/bin/pip install -r requirements.txt\n"
            "\n"
            "Depois execute com a venv:\n"
            "  .venv/bin/python main.py\n"
            "  (ou: source .venv/bin/activate && python3 main.py)\n"
            "\n"
            "No Windows:  .venv\\Scripts\\pip install -r requirements.txt  "
            "e  .venv\\Scripts\\python main.py",
            file=sys.stderr,
        )
        raise SystemExit(1) from exc
    raise


if __name__ == "__main__":
    main()
