---
paths:
  - "src/*.Domain/**"
  - "tests/*.Domain.Tests/**"
---
# Domain layer rules
- No references to other projects or to EF Core, DB2 providers, ASP.NET, AWS SDK, Kafka, logging or HTTP. Only the BCL.
- Entities protect invariants: private setters, factory methods (`Order.Create(...)`) returning `Result<T>`, intention-revealing methods (`ChangeAddress(address, now)`, `Cancel(reason, by, now)`), never public property bags.
- **Status enums** with explicit, tested transitions instead of boolean flags. Legacy codes (`'A'`, `'X'`, `9`) are mapped in Infrastructure, never leaked into the domain.
- Value objects for validated primitives (`OrderNumber`, `Money` with currency and scale, `PostalAddress`, `EmailAddress`).
- Time comes from the caller (`DateTimeOffset now` or `TimeProvider`); no `DateTime.Now`.
- Raise domain events (`OrderAddressChanged`) for side effects; they become integration events through the outbox. Never send email or publish messages from the domain.
- Cite the business rule in a short XML doc comment when it isn't obvious: `/// BR-021: address changes close at dispatch.`
