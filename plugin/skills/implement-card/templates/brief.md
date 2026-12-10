# Brief: <card id> <card title>

- **Card:** <AB#1234 or owner/repo#12> · <link>
- **Tier:** <S | M | L> because <one line>
- **Repo(s):** <this repo> (<kind>)<; siblings below>
- **Status:** Draft | Agreed (<who>, <YYYY-MM-DD>)

## Goal
<One sentence: who can do what, and why it matters.>

## Acceptance criteria
From the card:
- **<card>-01** Given <context>, when <action>, then <observable result>.
- **<card>-02** …

Inferred (*not on the card; confirm or strike*):
- **<card>-0n** *inferred* Given …, when …, then …

Security must-not-regress (only when relevant):
- **<card>-90** Given a user who doesn't own the order, when they change its address, then the API answers 404 and nothing changes.

## Assumptions
- <assumption, and what changes if it's wrong>

## Questions (blocking; at most 3)
1. <question>? Recommended default: <default>.

## UI states (from the mock-ups)
| State | What the user sees |
|---|---|
| Empty | |
| Loading | |
| Error | |
| Success | |
| No permission | |

## Plan
| Layer / area | Files | Skill / rule |
|---|---|---|
| Domain | | `domain-modeling` |
| Application | | `application-layer` |
| Infrastructure | | `db2-data-access` / `dynamodb` / `kafka-messaging` |
| API | | `dotnet-api` |
| Angular | | `angular-ui` |

Per-repo tasks (multi-repo cards, in dependency order):
1. <package repo>: <change>, publish <version>
2. <api repo>: <change>
3. <app repo>: <change>

DB2 schema changes needed (for the DBA, not for this work): <none | the request>

Observability: <none | new log events or fields, RUM custom events, a Splunk alert to ask for>; how to check it in Splunk after deploy: <search or dashboard>

## Test plan
| AC | Test (project / file) | Kind |
|---|---|---|
| <card>-01 | | unit / integration / component / e2e |

## Out of scope
- <item>
