---
name: shared-packages
description: Use and maintain the team's shared NuGet and npm packages. In app repos - find and reuse shared code before writing it, never fork or patch a package locally, upgrade one package per PR. In package repos - SemVer, public API tracking (PublicApiAnalyzers, API reports), deprecation before removal, changelog, ng-packagr builds with peerDependencies, multi-targeting only when needed, publishing only through the pipeline, and feed authentication without credentials in nuget.config or .npmrc. Use when adding common code, changing a .csproj/package.json dependency, or working in a package repo.
---
# Shared packages (NuGet and npm)

Package repos and their feeds are listed in `docs/architecture/system-map.md` (Kind `nuget-lib` / `npm-lib`, the package ID, the feed).

## In an app repo
1. **Look before writing common code** (HTTP clients, auth helpers, logging and tracing setup (Serilog enrichers, OpenTelemetry for Splunk APM), Splunk RUM setup and error handler, ProblemDetails mapping, UI components, form controls, interceptors, pipes):
   - the restored packages' XML docs (`~/.nuget/packages/<id>/<ver>/lib/**.xml`) or `.d.ts` files in `node_modules/<scope>/<pkg>/`;
   - `system-map.md`, then the package repo's README and public API through `kit-sibling read <repo> <path>`.
2. **Use what exists.** If it almost fits, don't copy and tweak it: write up the change for the package repo as a per-repo task (`implement-card`) and use the current version meanwhile.
3. **Never patch a package locally** (no `patch-package`, no vendored copies, no reflection hacks).
4. **Upgrades:** one shared package per PR; read its CHANGELOG between the versions; run the full tests; note breaking changes in the PR. Angular libraries move with the app's Angular major.
5. Lock files (`packages.lock.json` if enabled, `package-lock.json`) are committed.

## In a package repo
- **SemVer:** patch = fixes, minor = additive, major = breaking. A breaking change is tier L (`implement-card`) and lists the consuming repos from `system-map.md`.
- **Public API is a contract:**
  - NuGet: `Microsoft.CodeAnalysis.PublicApiAnalyzers` with `PublicAPI.Shipped.txt` / `PublicAPI.Unshipped.txt`; XML docs on every public member; `internal` by default.
  - npm: everything exported from `public-api.ts` is public; an API report (API Extractor or the team's tool) reviewed in the PR.
- **Deprecate before removing:** `[Obsolete("Use X; removed in 3.0")]` / `/** @deprecated Use X; removed in 3.0 */` for at least one minor release.
- `CHANGELOG.md` (Keep a Changelog) updated in every PR.
- **NuGet:** target what consumers need (`net10.0`; multi-target only on request); `Directory.Build.props` for shared metadata; SourceLink and symbols; deterministic builds; dependencies with version ranges as loose as safely possible.
- **npm (Angular libraries):** built with `ng-packagr`; `peerDependencies` for `@angular/*`, `@ngrx/*`, `rxjs` pinned to the supported major range; no `dependencies` on Angular itself; secondary entry points for tree-shaking; `sideEffects: false` where true.
- Tests and a sample/consumer test (a tiny app or test project that consumes the packed package) in CI.

## Publishing and feeds
- **Only the pipeline publishes** (`azure-pipelines` package templates: pack on PR, publish from main or a tag). Agents never run `dotnet nuget push` or `npm publish`; `guard-platform` asks first.
- Feed auth: the Azure Artifacts Credential Provider locally, `NuGetAuthenticate@1` / `npmAuthenticate@0` in pipelines. **No credentials in `nuget.config` or `.npmrc`** (no `ClearTextPassword`, `_authToken`, `_password`); `scan-secrets` and `guard-paths` block them.
- Versions come from tags or GitVersion, not hand-edited numbers.
