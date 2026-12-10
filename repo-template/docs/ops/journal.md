# Platform journal

The `guard_platform` hook appends one line for each platform change an agent ran (`oc`, `kubectl`, `terraform apply`, AWS writes, pipeline runs). It records the program and verbs only, never arguments that could hold values. People add a line for changes they make by hand.

| When (UTC) | Who | Command |
|---|---|---|
