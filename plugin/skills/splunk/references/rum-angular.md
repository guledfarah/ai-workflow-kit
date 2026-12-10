# Splunk RUM in Angular

Use the team's shared RUM package or provider if there is one (`/ai-kit:shared-packages`). The code below shows what such a package does. Don't copy it into an app that already has the package.

## Install
- `@splunk/otel-web` (the browser agent). `@opentelemetry/api` only for custom spans, and **at the same major version the agent depends on** (check with `npm ls @opentelemetry/api`). A second copy at another version silently drops your spans.
- `@splunk/otel-web-session-recorder` only if the team has approved session replay (see Privacy).

## Initialise before bootstrap (`main.ts`)
```ts
import { SplunkRum } from '@splunk/otel-web';
import { bootstrapApplication } from '@angular/platform-browser';
import { appConfig } from './app/app.config';
import { AppComponent } from './app/app.component';
import { environment } from './environments/environment';

if (environment.rum.enabled) {
  SplunkRum.init({
    realm: environment.rum.realm,
    rumAccessToken: environment.rum.token,        // public by design; never the org access token
    applicationName: '<app-name>',
    deploymentEnvironment: environment.name,
    version: environment.version,                 // the build's version; matches the source-map upload
    ignoreUrls: [/\/health\//, /<third-party-host>/],
    user: { trackingMode: 'anonymousTracking' },  // or 'noTracking' if the privacy notice says so
    exporter: { onAttributesSerializing: scrubAttributes },
  });
}

bootstrapApplication(AppComponent, appConfig).catch((err) => console.error(err));
```
Put the realm, token and switch in the environment files or have the pipeline write them. Turn RUM off in local development and unit tests.

## Scrub before export
```ts
const ID_IN_PATH = /\/(\d+|[0-9a-f]{8}-[0-9a-f-]{27})(?=\/|$|\?)/gi;
const EMAIL = /[^\s@/?&=]+@[^\s@/?&=]+/g;

function scrubAttributes(attributes: Record<string, unknown>): Record<string, unknown> {
  for (const [key, value] of Object.entries(attributes)) {
    if (typeof value === 'string' && (key.includes('url') || key === 'location.href' || key === 'http.url')) {
      attributes[key] = value.split('?')[0].replace(ID_IN_PATH, '/{id}').replace(EMAIL, '{email}');
    }
  }
  return attributes;
}
```
Write a unit test for it with a URL that contains an ID, an email and a query string.

## Errors
```ts
import { ErrorHandler, Injectable } from '@angular/core';
import { SplunkRum } from '@splunk/otel-web';

@Injectable()
export class RumErrorHandler implements ErrorHandler {
  handleError(error: unknown): void {
    SplunkRum.reportError(error as Error);  // older agents: SplunkRum.error(error)
    console.error(error);                   // keep Angular's default behaviour
  }
}
// app.config.ts: providers: [{ provide: ErrorHandler, useClass: RumErrorHandler }]
```
Use the method your agent version exports. Its typings will tell you which. HTTP failures are already captured by the `fetch` and `xhr` instrumentations; don't report them twice from the error interceptor.

## Route names
RUM names a route change after the URL. Make sure the URL holds no personal data: put IDs in path segments that `scrubAttributes` masks, and keep search terms and emails out of query strings (send them in a POST body or keep them in state). If the team wants route **templates** in RUM, set them from the router:
```ts
// in a root-level service, once
router.events.pipe(filter((e) => e instanceof NavigationEnd)).subscribe(() => {
  SplunkRum.setGlobalAttributes({ 'app.route': routeTemplate(router.routerState.snapshot.root) });
});
```
Here `routeTemplate` joins `routeConfig.path` along the active route, which gives `customers/:id/orders`.

## Custom spans (sparingly)
```ts
import { trace } from '@opentelemetry/api';
const tracer = trace.getTracer('<app-name>');
const span = tracer.startSpan('checkout.submit', { attributes: { 'cart.items': count } });
try { /* … */ } finally { span.end(); }
```
Attributes hold counts, flags and IDs that aren't personal data, never form values.

## RUM to APM
The browser can link a request to its backend trace only if the API returns the `Server-Timing` header with `traceparent` **and** CORS exposes it to a cross-origin app. See `apm-logs-dotnet.md`. Without CORS exposing the header, the link fails silently.

## Privacy
- `privacy.maskAllText` and `privacy.sensitivityRules` control what text the agent and session replay capture. Default to masking all text. Unmask only static, non-personal regions, and only with the team's agreement.
- Session replay (`@splunk/otel-web-session-recorder`) needs the product owner's and the privacy contact's approval, a mention in the privacy notice, and masking of every input.
- `dataAttributesToCapture` lists only `data-*` attributes that can't hold personal data.

## Source maps (production builds)
Production stack traces are minified. To get readable ones:
1. Turn on `"sourceMap": true` in the production configuration of `angular.json`. Keep the `.map` files **off** the web server: the pipeline uploads them, then deletes them before publishing, or the server is set not to serve `*.map`.
2. In the pipeline, after `ng build` (the `splunk-rum` CLI, from `@splunk/rum-cli`; check the package name and flags against its README):
   - `splunk-rum sourcemaps inject --path dist/<project>/browser`
   - `splunk-rum sourcemaps upload --path dist/<project>/browser --app-name <app-name> --app-version <version>`, with the realm and an **org access token** from a secret pipeline variable. The RUM token can't upload.
3. `--app-version` must equal the `version` passed to `SplunkRum.init`.
