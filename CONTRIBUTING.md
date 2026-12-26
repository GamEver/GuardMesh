# Contributing to GuardMesh

## Development

Use a POSIX environment with Python 3.11 or later. The workspace lock uses `fcntl`. The pinned dependencies in `requirements.txt` reproduce the Python 3.12 test setup.

```sh
python3.12 -m venv .venv
. .venv/bin/activate
python -m pip install -r requirements.txt -e .
python -m pip check
python -m unittest discover -s tests -v
python -m guardmesh.r9.selftest -v
python docs/check_results.py
python docs/check_core.py
python docs/check_transfer.py
```

The tests use synthetic inputs. The resume tests exercise a real subprocess and replay synthetic solver output without running native optimization. The ledger scripts check published measurements separately. No network access, real scan or native binary is required once the dependencies are installed. Changes to the editor should also be exercised with the [interactive example](README.md#quick-start).

## What to verify

- For selection changes, report the requested face, radius, protected vertices, removed vertices and affected faces. Check the boundary and shared corners.
- For persistence changes, reopen the workspace. Verify overlapping exclusions, release and restore independently.
- For native continuation, report the solver version and distinguish retained coordinates, exclusions, new growth and changes in coverage. Describe any native checks you could not run.
- Keep prior measurements separate from new experiments. A reproducible geometry result alone cannot establish anatomical correctness or time saved.

## What to include

Prefer a minimal synthetic example and a regression test. Include the expected result, observed result and Python version. Review staged changes with `git diff --cached`. The repository uses an allowlist in `.gitignore`. Extend it deliberately when adding new source directories.

Do not attach CT crops, operator logs, exported meshes, private paths, credentials or unreviewed screenshots. To report an issue with a real workspace, first try to reproduce it on a synthetic surface. Keep third-party data and redistribution permissions separate from the [project license](LICENSE).
