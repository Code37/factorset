============
Contributing
============

Contributions are welcome and greatly appreciated!

Report Bugs or Propose Factors
------------------------------

Open an issue at https://github.com/Code37/factorset/issues.

Local Development Setup
-----------------------

1. Fork and clone ``https://github.com/Code37/factorset.git``::

       git clone https://github.com/Code37/factorset.git
       cd factorset

2. Install in editable mode with dev and docs extras::

       pip install -e ".[dev,docs]"

3. Run the test suite and build docs::

       pytest
       ruff check factorset tests
       sphinx-build -W -b html docs/source docs/build/html

4. Open a pull request against ``master`` with tests and documentation updates.

Releasing to PyPI
-----------------

Update the version in ``pyproject.toml``, ``factorset/__init__.py``, ``factorset/providers/base.py``, and ``HISTORY.rst``, then push a version tag::

    git tag -a v0.2.1 -m "Release v0.2.1"
    git push origin master --tags

GitHub Actions (``.github/workflows/publish.yml``) will automatically build and publish to PyPI via Trusted Publishing.
