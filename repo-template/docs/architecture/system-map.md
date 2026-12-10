# System map

The same file in every repo of the system: keep one master copy (in the team's docs or infra repo) and copy it out when it changes. Agents use it to answer "who else uses this contract?" before changing an API, topic, table or package, and `kit-sibling` reads only repos listed here.

**Host** is `azdo` or `github`. **Location** is `<org>/<project>/<repo>` for Azure Repos, `<owner>/<repo>` for GitHub.

| Repo | Kind | Host | Location | Default branch | Owner | Contracts |
|---|---|---|---|---|---|---|
| orders-api | api | azdo | `<org>/<project>/orders-api` | main | <team> | OpenAPI `docs/contracts/openapi.json`; produces `orders.order-events.v1`; DB2 reads `ORD.ORDERS`, `ORD.ORDER_LINES`, writes `ORD.ORDER_NOTES` |
| orders-web | angular-app | azdo | `<org>/<project>/orders-web` | main | <team> | consumes orders-api; npm `@<org>/ui` |
| shared-dotnet | nuget-lib | azdo | `<org>/<project>/shared-dotnet` | main | <team> | NuGet `MyApp.Shared.*` on feed `<feed>` |
| shared-web | npm-lib | github | `<owner>/shared-web` | main | <team> | npm `@<org>/ui` on feed `<feed>` |
| orders-lambdas | lambda | azdo | `<org>/<project>/orders-lambdas` | main | <team> | consumes `orders.order-events.v1`; DynamoDB `orders-projections` |
| platform-infra | infra | azdo | `<org>/<project>/platform-infra` | main | <team> | Terraform for MSK topics, DynamoDB tables, Lambdas |
| legacy-app | legacy (C++) | azdo | `<org>/<project>/legacy-app` | master | <team> | writes `ORD.ORDERS`; read-only for agents |

Replace the example rows. One row per repo; keep the contracts column to what other repos depend on.
