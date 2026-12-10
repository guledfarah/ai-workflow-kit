# Release checklist (copy into the release PR)

- [ ] CI green on main at `<sha>`; test/staging environment healthy at the same commit
- [ ] CHANGELOG `[X.Y.Z] - YYYY-MM-DD` written; release notes drafted
- [ ] Contract changes listed; consumers ready or compatibility window stated
- [ ] DB2 changes (DBA) confirmed in the target environment; DynamoDB/Terraform changes applied first
- [ ] Production stage approved by `<who>`; pipeline run `<run-id>` succeeded
- [ ] Package repos: tag `vX.Y.Z` pushed; feed shows the version
- [ ] Rollout complete; pods ready; health endpoint healthy; key routes 200
- [ ] Logs and Lambda metrics at baseline for 15 minutes
- [ ] Rollback not needed / performed (details)
