# Upgrade playbooks

## .NET LTS major (e.g. 10 → 12)
1. Confirm the base image (UBI or Microsoft) and the Lambda runtime support the new version. **Don't start before.**
2. Branch `chore/dotnet-<n>`. Update `global.json`, `<TargetFramework>`, `Microsoft.*` packages, the Dockerfile base images and the Lambda runtime in Terraform.
3. Shared NuGet packages: consumers can't move before the packages they use target the new version (or `netstandard2.0`/multi-target). Upgrade package repos first.
4. Read the breaking-change docs (ASP.NET Core, EF Core if used, the IBM DB2 provider, Confluent.Kafka, AWS SDK); grep for affected APIs.
5. Build with warnings as errors; full tests; deploy to the test environment; soak; release.
6. Record an ADR superseding the version decision.

## .NET SDK and runtime patch (monthly)
Bump `global.json` and the `Microsoft.*` patch versions together; restore with lock files if the repo uses them; rebuild the container image on the new patched base.

## Angular major (one major at a time)
1. Branch `chore/angular-<n>`. Read the Angular update guide for `from → to`.
2. `ng update @angular/core@<n> @angular/cli@<n>`; then `ng update @ngrx/store@<n>` (NgRx majors track Angular); then Angular Material/CDK if used.
3. Shared npm packages: bump `peerDependencies` ranges in the package repos first and publish; then the apps.
4. Run migrations' diffs through review; `ng lint`, unit tests, e2e; check bundle budgets in `angular.json`.
5. Test environment soak; release.

## Terraform provider or module
Bump one provider at a time; `terraform init -upgrade`; `terraform plan` in every environment and attach the plans to the PR (expect no changes unless the release notes say otherwise). Apply through the gated pipeline.

## Container base image
Pin by digest; update the digest and the comment naming the tag; rebuild; scan; deploy to the test environment first.
