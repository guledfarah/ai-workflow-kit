# Angular slice template

Names are examples; follow the app's existing folders, naming and test runner.

```
src/app/orders/data/orders.api.ts                  HttpClient calls (or the generated OpenAPI client)
src/app/orders/state/orders.actions.ts             createActionGroup
src/app/orders/state/orders.feature.ts             createFeature: reducer + selectors
src/app/orders/state/orders.effects.ts             side effects; errors become failure actions
src/app/orders/order-address/order-address.component.ts     smart: store + form
src/app/orders/order-address/address-form.component.ts      presentational: input()/output()
src/app/orders/order-address/order-address.component.spec.ts  it('AC-040-03 …')
e2e/orders/change-address.spec.ts                  Playwright; it('AC-040-03 …')
```

## Smart component shape
```ts
@Component({
  selector: 'app-order-address',
  changeDetection: ChangeDetectionStrategy.OnPush,
  imports: [ReactiveFormsModule, AddressFormComponent],
  templateUrl: './order-address.component.html',
})
export class OrderAddressComponent {
  private readonly store = inject(Store);
  readonly order = this.store.selectSignal(ordersFeature.selectSelectedOrder);
  readonly saving = this.store.selectSignal(ordersFeature.selectSaving);
  readonly error = this.store.selectSignal(ordersFeature.selectError);

  readonly form = new FormGroup({
    line1: new FormControl('', { nonNullable: true, validators: [Validators.required, Validators.maxLength(100)] }),
    postcode: new FormControl('', { nonNullable: true, validators: [Validators.required] }),
  });

  save(): void {
    if (this.form.invalid) { this.form.markAllAsTouched(); return; }
    this.store.dispatch(OrdersActions.changeAddress({ id: this.order()!.id, address: this.form.getRawValue() }));
  }
}
```

## Effect shape
```ts
changeAddress$ = createEffect(() => inject(Actions).pipe(
  ofType(OrdersActions.changeAddress),
  concatMap(({ id, address }) => this.api.changeAddress(id, address).pipe(
    map(order => OrdersActions.changeAddressSuccess({ order })),
    catchError((e: HttpErrorResponse) => of(OrdersActions.changeAddressFailure({ problem: toProblem(e) }))),
  )),
));
```
`concatMap` for writes that must keep their order, `switchMap` for reads that a newer request replaces, `exhaustMap` for a submit that must not double-fire.

## States in the template
Render each one: loading (`saving()`), error (field errors from ProblemDetails + a summary with role=alert), success (a status message with role=status), empty, and no permission (the API's 403 or 404, shown as "not found").
