# Releasing OpenWebQuality

Releases publish to PyPI with **Trusted Publishing** (OIDC). No PyPI token is
stored in GitHub, and nothing is published by merging code alone: publication
happens only when a GitHub Release is published.

## One-time PyPI setup (account owner)

1. Create/verify the PyPI account and enable two-factor authentication.
2. Open <https://pypi.org/manage/account/publishing/> and add a **pending
   publisher** with exactly these values:
   - PyPI project name: `openwebquality`
   - Owner: `konnectb`
   - Repository name: `openwebquality`
   - Workflow name: `publish-pypi.yml`
   - Environment name: `pypi`
3. In GitHub, create an environment named `pypi`
   (Settings → Environments) so the publish job can use it. Optionally add a
   required reviewer.

The pending publisher becomes the project's publisher after the first
successful upload, which also creates the PyPI project.

## Cutting a release

1. Bump `version` in `pyproject.toml`, `src/openwebquality/__init__.py` and
   the user agent in `src/openwebquality/config.py`; move CHANGELOG entries
   under the new version. Merge via pull request.
2. Create a GitHub Release with tag `v<version>` (for example `v0.2.0`) from
   `main`. The workflow refuses to publish if the tag and `pyproject.toml`
   version differ.
3. `.github/workflows/publish-pypi.yml` builds the sdist and wheel, runs
   `twine check`, then publishes through Trusted Publishing.
4. Verify: `pip install openwebquality` in a clean virtual environment and
   `openwebquality --version`.
