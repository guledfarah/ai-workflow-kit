---
paths:
  - "**/*.csproj"
  - "**/package.json"
  - "Directory.Packages.props"
  - "nuget.config"
  - ".npmrc"
  - "projects/*/src/public-api.ts"
---
# Shared package rules
- **App repos:** look for common code in the team's shared packages first (package XML docs or `.d.ts`, `system-map.md`, `kit-sibling` on the package repo). Use what exists; never copy or patch a package locally. A needed package change becomes a task for the package repo.
- Upgrade one shared package per PR, after reading its CHANGELOG; central package management (`Directory.Packages.props`) where the repo uses it.
- **Package repos:** SemVer; breaking changes only in a major; `[Obsolete]` or `@deprecated` for at least one minor before removal; public API tracked (`PublicApiAnalyzers` for NuGet, an API report for npm); `CHANGELOG.md` updated in the same PR.
- npm libraries build with ng-packagr and declare Angular and NgRx as `peerDependencies` pinned to the supported majors.
- Publishing happens only in the pipeline from `main` or a tag. Agents never run `dotnet nuget push` or `npm publish`.
- No credentials in `nuget.config` or `.npmrc` (`_authToken`, `_password`, `ClearTextPassword`); feeds authenticate through the credential provider or the pipeline tasks.
