# NgRx patterns

## Feature layout
```
src/app/orders/
  data-access/
    orders.actions.ts      createActionGroup: Orders Page, Orders API
    orders.feature.ts      createFeature({ name, reducer, extraSelectors })
    orders.effects.ts      functional effects (createEffect(() => …, { functional: true }))
    orders.service.ts      HttpClient → Observable<Dto>
  feature/
    orders-page.component.ts        smart: selectSignal + dispatch
  ui/
    order-list.component.ts         presentational: input()/output()
  orders.routes.ts         provideState(ordersFeature), provideEffects(ordersEffects)
```

## State shape with an entity adapter
```ts
export interface OrdersState extends EntityState<OrderSummaryDto> {
  status: 'idle' | 'loading' | 'loaded' | 'error';
  error: string | null;       // a message key or traceId, never a raw server body
  query: OrdersQuery;
}
const adapter = createEntityAdapter<OrderSummaryDto>({ selectId: o => o.orderNumber });

export const ordersFeature = createFeature({
  name: 'orders',
  reducer: createReducer(
    adapter.getInitialState({ status: 'idle', error: null, query: defaultQuery } as OrdersState),
    on(OrdersPageActions.opened, OrdersPageActions.queryChanged, (s, { query }) => ({ ...s, query: query ?? s.query, status: 'loading' })),
    on(OrdersApiActions.loadSucceeded, (s, { items }) => adapter.setAll(items, { ...s, status: 'loaded', error: null })),
    on(OrdersApiActions.loadFailed, (s, { error }) => ({ ...s, status: 'error', error })),
  ),
  extraSelectors: ({ selectOrdersState }) => ({ ...adapter.getSelectors(selectOrdersState) }),
});
```

## Effects
```ts
export const loadOrders = createEffect(
  (actions$ = inject(Actions), api = inject(OrdersService)) =>
    actions$.pipe(
      ofType(OrdersPageActions.opened, OrdersPageActions.queryChanged),
      switchMap(({ query }) =>
        api.list(query).pipe(
          map(page => OrdersApiActions.loadSucceeded({ items: page.items })),
          catchError((e: HttpErrorResponse) => of(OrdersApiActions.loadFailed({ error: toErrorKey(e) }))),
        )),
    ),
  { functional: true },
);
```
- Save effects use `concatMap`; submit-once effects use `exhaustMap`.
- Navigation, toasts and LiveAnnouncer calls after success: a separate effect with `{ dispatch: false }`.
- Never put `HttpErrorResponse` or other non-serialisable objects in state or actions (runtime checks on in development).

## Component
```ts
readonly orders = this.store.selectSignal(ordersFeature.selectAll);
readonly status = this.store.selectSignal(ordersFeature.selectStatus);
```

## Tests
- Reducer: `ordersFeature.reducer(initial, action)` → expected state.
- Selectors: `selectX.projector(...)`.
- Effects: `provideMockActions(() => actions$)`, a stub service returning `of(...)` / `throwError(...)`; assert emitted actions.
- Components: `provideMockStore({ selectors: [{ selector: ordersFeature.selectAll, value: [...] }] })`, then `store.refreshState()`.
