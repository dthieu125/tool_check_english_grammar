# Bundled runtime location

`scripts/bootstrap_runtime.ps1` creates:

- `resources/java/` — pinned Eclipse Temurin JRE 17
- `resources/languagetool/` — pinned LanguageTool standalone 6.6

These binary directories are intentionally excluded from source control. Include them, plus their upstream license/notice files, in the Windows standalone distribution.

