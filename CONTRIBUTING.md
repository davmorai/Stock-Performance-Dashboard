# Contributing

This project follows a small, issue-driven workflow. Every change goes through an issue, a branch and a pull request with green CI.

## Development setup

```bash
git clone https://github.com/davmorai/Stock-Performance-Dashboard.git
cd Stock-Performance-Dashboard
uv sync                                  # installs Python 3.13 (.python-version) and all dependencies
uv run streamlit run dashboard.py
```

In VS Code, select the interpreter in `.venv` (*Python: Select Interpreter*). Files use **LF** line endings (enforced by `.gitattributes`).

## Workflow

```mermaid
flowchart LR
    issue["Issue"] --> branch["Branch<br/>type/short-name"] --> code["Code + tests"]
    code --> check["ruff + pytest<br/>locally"] --> pr["Pull request<br/>Closes #n"]
    pr --> ci{"CI green?"}
    ci -- yes --> merge["Merge,<br/>delete branch"]
    ci -- no --> code
```

1. **Issue first:** describe the problem, the proposal and acceptance criteria.
2. **Branch** from an up-to-date `main`: `feat/…`, `fix/…`, `perf/…`, `refactor/…`, `docs/…`, `test/…`, `chore/…`, `ci/…`
3. **Commits** follow [Conventional Commits](https://www.conventionalcommits.org): `feat: …`, `fix: …`, `docs: …`, `chore(deps): …`. Rename files in a separate commit (`git mv`) so history is kept.
4. **Before pushing:**

   ```bash
   uv run ruff check . --fix
   uv run ruff format .
   uv run pytest
   ```

5. **Pull request** using the template; `Closes #<issue>` closes the issue on merge.

## Pull requests

- CI must be green: `lint` (ruff) and `test` (pytest with coverage). The test protocol is on the run's summary page.
- New behaviour comes with tests; see [docs/testing.md](docs/testing.md#writing-new-tests).
- UI changes: check the page in a browser and add a screenshot to the pull request.
- Workflow changes: run the workflow once manually after merging.
- Update the docs when behaviour, settings or commands change (`README.md`, `docs/`).

## Dependencies

- Add or remove packages with `uv add <package>` / `uv remove <package>` (dev tools: `uv add --dev …`). Commit `pyproject.toml` and `uv.lock` together.
- **Dependabot** opens weekly pull requests: one grouped PR for minor/patch updates of Python packages, one for GitHub Actions, and separate PRs for major updates. Merge them when CI is green; major updates may need code changes.

## Releases

Versions follow [Semantic Versioning](https://semver.org): `MAJOR.MINOR.PATCH`.

1. Move the entries under **Unreleased** in [CHANGELOG.md](CHANGELOG.md) to a new version with today's date.
2. Update `version` in `pyproject.toml` and the version badge in `README.md`, then run `uv lock`.
3. Merge to `main`, then tag and publish the release:

   ```bash
   git checkout main && git pull
   git tag -a v1.1.0 -m "v1.1.0"
   git push origin v1.1.0
   gh release create v1.1.0 --title "v1.1.0" --notes-from-tag
   ```
