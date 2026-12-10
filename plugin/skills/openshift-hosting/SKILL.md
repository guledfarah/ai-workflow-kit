---
name: openshift-hosting
description: Host .NET APIs and Angular apps on OpenShift. Covers manifests (Deployment, Service, Route) or Helm/Kustomize, container images (non-root, read-only filesystem, pinned base by digest), probes mapped to health endpoints, resources and HPA, ConfigMaps vs Secrets (external secrets), restricted SCC, graceful shutdown, serving Angular with runtime config, rollout and rollback, and read-only oc diagnostics. Changes to the cluster go through the pipeline or the user. Use for anything under deploy/, Dockerfiles, or OpenShift questions.
---
# OpenShift hosting

**Agents edit manifests and Dockerfiles and run read-only `oc get|describe|logs|rollout status|rollout history`. `oc apply|delete|scale|rollout restart|rollout undo` and any `kubectl` write ask the user (`guard-platform`); deleting a project or namespace is blocked.** Deployments normally go through the pipeline (`azure-pipelines`).

## Manifests (`deploy/`)
- Helm chart or Kustomize base + overlays per environment, matching the repo. Image tag/digest set by the pipeline, never `latest`.
- `Deployment`: `replicas ≥ 2` in production; `RollingUpdate` with `maxUnavailable: 0`; a `PodDisruptionBudget`.
- Probes: `livenessProbe` → `/health/live`, `readinessProbe` → `/health/ready`, `startupProbe` for slow starts; sensible `initialDelaySeconds`/`periodSeconds`/`failureThreshold`.
- Resources: requests and limits for CPU and memory; .NET respects container limits (set `DOTNET_GCHeapHardLimitPercent` only with a reason). HPA on CPU or a custom metric where load varies.
- `Service` + `Route` with edge or reencrypt TLS; HSTS annotation on the Route if the app doesn't send it.
- Config: non-secret settings in a `ConfigMap` (environment variables using `__` for nesting); secrets from the external-secrets operator or sealed secrets; **no secret values in the repo**.
- Security context: runs as the arbitrary non-root UID OpenShift assigns (restricted SCC), `allowPrivilegeEscalation: false`, `readOnlyRootFilesystem: true` with an `emptyDir` for `/tmp`, capabilities dropped. NetworkPolicies if the platform uses them.
- `terminationGracePeriodSeconds` longer than the app's shutdown timeout.

## Images
- .NET: multi-stage build, `mcr.microsoft.com/dotnet/aspnet:10.0` (or the team's approved base, pinned by digest), `USER` non-root, `ASPNETCORE_HTTP_PORTS=8080`. Chiseled images where the team allows.
- Angular: build in a node stage; serve static files with the team's nginx/httpd image on 8080 (non-root); SPA fallback to `index.html`; long cache for hashed files, no-cache for `index.html`; security headers and CSP (`app-security`). Environment-specific settings via a runtime `config.json` mounted from a ConfigMap, not a rebuild per environment.

## Diagnostics (read-only)
`oc get pods -n <ns> -l app=<app>` · `oc describe pod <pod>` (events, probe failures, OOMKilled) · `oc logs deploy/<app> --since=30m` · `oc get events --sort-by=.lastTimestamp` · `oc rollout status deploy/<app>` · `oc rollout history deploy/<app>`. See `operations` for the incident flow.

## Rollback
Redeploy the previous release through the pipeline (preferred), or `oc rollout undo deploy/<app>` with the user's go-ahead; journalled in `docs/ops/journal.md`.
