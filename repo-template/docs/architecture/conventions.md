# Conventions

Only what this repo does differently from, or in addition to, the kit's rules. Delete a section that has nothing to add.

## Solution layout
<e.g. `src/MyApp.Domain`, `src/MyApp.Application`, `src/MyApp.Infrastructure`, `src/MyApp.Api`; `web/` for the Angular app; `tests/<Project>.Tests`.>

## Naming
<e.g. commands `PlaceOrder` + `PlaceOrderHandler`; Angular feature folders `web/src/app/<feature>/`; NgRx feature key = folder name.>

## Errors and results
<e.g. handlers return `Result<T>`; the API maps failures to ProblemDetails with field errors.>

## Logging
<e.g. structured Serilog, no PII in message templates, correlation ID from the gateway header.>

## Feature toggles
<Where toggles live and how they are named and removed.>
