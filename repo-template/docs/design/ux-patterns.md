# UX patterns

The patterns specs and briefs pick from, so screens behave the same across the Angular apps. Components come from the shared UI package where one exists. Accessibility target: WCAG 2.2 AA.

| Pattern | Use for | Key behaviour |
|---|---|---|
| List with filters | Browsing records | Filters in the URL query; paging or "load more"; empty state with a next step |
| Detail page | One record | Title, key facts, actions grouped; no-permission state hides actions, not the page |
| Form | Create and edit | Typed Reactive Form; labels above fields; server errors (ProblemDetails) shown per field and in a summary that receives focus |
| Confirm destructive action | Delete, cancel | Dialog naming the item; focus returns to the trigger |
| Status message | Success and errors after an action | `role="status"` or `alert`; doesn't steal focus except for blocking errors |
| Loading | Any wait over ~300 ms | Skeleton or spinner with a text label; no layout shift |

## States every screen covers
Empty · loading · error (with retry) · success · no permission · pending (work submitted, not yet visible).
