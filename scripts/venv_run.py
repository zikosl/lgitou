"""Run a module with the project's .venv packages only, from any Python 3.12.

    python -S scripts/venv_run.py pytest -q
    python -S scripts/venv_run.py --require-db --test-db lguitou_search_test pytest -q api/tests
    python -S scripts/venv_run.py lguitou_api.db.migrate

    python -S scripts/venv_run.py --require-db --api-role pytest -q api/tests/test_auth.py

-S keeps the global site-packages out of the way. --require-db sets REQUIRE_DB=1
(a skipped database test becomes a failure). --test-db points the database tests
at another database of the local server, so two test runs never wipe each other.

Not for "pip": use "pip --python .venv/Scripts/python.exe install ..." instead.
"""

import os
import runpy
import site
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def venv_site_packages(root: Path) -> Path:
    if os.name == "nt":
        return root / ".venv" / "Lib" / "site-packages"
    version = f"python{sys.version_info.major}.{sys.version_info.minor}"
    return root / ".venv" / "lib" / version / "site-packages"


def use_test_database(name: str) -> None:
    from psycopg.conninfo import make_conninfo

    from lguitou_api import config  # noqa: F401  (loads .env)
    from lguitou_api.db.testing import TEST_SUFFIX, target_conninfo

    if not name.endswith(TEST_SUFFIX):
        raise SystemExit(f"venv_run: the database name must end with {TEST_SUFFIX}")
    base = target_conninfo(os.environ)
    if base is None:
        raise SystemExit("venv_run: no database settings (copy .env.example to .env)")
    os.environ["TEST_DATABASE_URL"] = make_conninfo(base, dbname=name)


def main(argv: list[str]) -> None:
    if not sys.flags.no_site:
        raise SystemExit("venv_run: run me with python -S")
    test_db = None
    while argv and argv[0].startswith("--"):
        option = argv.pop(0)
        if option == "--require-db":
            os.environ["REQUIRE_DB"] = "1"
        elif option == "--api-role":
            # API HTTP tests: the app runs with the rights of its database role.
            os.environ["TEST_API_ROLE"] = "1"
        elif option == "--test-db" and argv:
            test_db = argv.pop(0)
        else:
            raise SystemExit(f"venv_run: unknown option {option}")
    if not argv:
        raise SystemExit(__doc__)
    module = argv.pop(0)
    if module == "pip":
        raise SystemExit("venv_run: pip would install outside .venv; see the docstring")

    packages = venv_site_packages(ROOT)
    if not packages.is_dir():
        raise SystemExit(f"venv_run: {packages} not found, create the venv first")
    # The repository root replaces scripts/ at the head of the path.
    sys.path[0] = str(ROOT)
    site.addsitedir(str(packages))

    if test_db:
        use_test_database(test_db)
    sys.argv = [module, *argv]
    runpy.run_module(module, run_name="__main__", alter_sys=True)


if __name__ == "__main__":
    main(sys.argv[1:])
