# Accessibility test recipes

## axe scan per route (Playwright, TypeScript)
```ts
import { test, expect } from '@playwright/test';
import AxeBuilder from '@axe-core/playwright';

const routes = ['/', '/orders', '/orders/1001'];

for (const path of routes) {
  test(`a11y ${path} has no serious axe violations`, async ({ page }) => {
    await page.goto(path);
    const results = await new AxeBuilder({ page })
      .withTags(['wcag2a', 'wcag2aa', 'wcag21aa', 'wcag22aa'])
      .analyze();
    const serious = results.violations.filter(v => v.impact === 'serious' || v.impact === 'critical');
    expect(serious, serious.map(v => `${v.id}: ${v.help} (${v.nodes.length})`).join('\n')).toEqual([]);
  });
}
```

## Keyboard journey
```ts
test('AC-040-05 change address with the keyboard only', async ({ page }) => {
  await page.goto('/orders/1001');
  await page.keyboard.press('Tab');
  await expect(page.getByRole('link', { name: 'Skip to content' })).toBeFocused();
  // … Tab / Enter / Space / Escape only; assert focus targets and outcomes
  await expect(page.getByRole('status')).toHaveText(/address saved/i);
});
```

## Focus after a failed submit (component test)
```ts
it('AC-040-06 moves focus to the error summary on an invalid submit', async () => {
  const fixture = TestBed.createComponent(OrderAddressComponent);
  fixture.detectChanges();
  fixture.nativeElement.querySelector('button[type=submit]').click();
  fixture.detectChanges();
  const summary = fixture.nativeElement.querySelector('[data-testid=error-summary]');
  expect(document.activeElement).toBe(summary);
});
```
