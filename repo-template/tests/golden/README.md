# Golden-master tests

Characterisation tests that pin what the legacy C++ system does, so the .NET code can be shown to match before a capability is cut over (`docs/legacy/parity-matrix.md`). See `/ai-kit:cpp-migration`.

## Layout
```
tests/golden/<capability>/
  cases/<case-id>.input.json      the input (request, message or record), synthetic or masked
  cases/<case-id>.expected.json   the legacy output for that input
  README.md                       how the cases were captured, from which legacy version, and known accepted differences
```

## Rules
- **Synthetic or masked data only.** Never production records, personal data or secrets.
- Capture expected outputs from the legacy system (a person runs it; agents don't connect to legacy environments), and record the legacy version and date.
- A difference the team accepts (a fixed `DEF-##`, rounding, ordering) is listed in the capability's README with its ID and normalised in the comparer, never by editing the expected file silently.
- Tests are tagged with the BR IDs they cover (`[Trait("BR","BR-001")]`).
