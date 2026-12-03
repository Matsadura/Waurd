# AGENT.md

Rules for working on Waurd, a small real-time word game.
Read this before writing any code.

## Stack

- Frontend: SvelteKit (Svelte 5 runes), TypeScript.
- Backend: FastAPI, Redis sessions, WebSockets. The backend code is readable, so read its routers to learn how an endpoint works instead of guessing.
- Everything runs in Docker Compose. Inside a container `localhost` means that container, so containers reach each other by service name (`http://backend:8000`). The browser, outside Docker, uses `localhost:5173`.

## How to write code

The goal is code that is stupidly simple and short. Get there by choosing the simplest design, never with clever language tricks.

- **Always use braces.** Never write a one-line `if (x) doSomething();`.
- **No early returns.** Use `if / else if / else` so every path is visible in one place. An early `return` hides logic and creates paths that break in ways nobody expects.
- **Do not swallow errors.** An empty `catch`, or one that only logs, is a bug. Show the error to the user or let it reach SvelteKit's error page.
- **A function needs a clear purpose.** Do not create a function just to make the code shorter. Repeating three obvious lines is better than hiding them behind a name. Extract only when the function has a job you can state in one sentence (for example: "send a request with the CSRF header").
- **No wrapper patterns** that hide the flow, such as a method that runs an action, handles the error and refreshes the state all at once.
- **Do not copy backend state into new variables.** Store what the backend returned and let the template read it. A `phase` variable that mirrors `ticket.status` is a second source of truth that has to be kept in sync.
- **Do not add guards against rare races** (request counters, generation ids, busy flags) unless a real bug needs them. A one-second flicker that fixes itself on the next poll is fine.
- **Prefer a simple HTML `<form>`** over JavaScript click handlers and fetch calls wherever possible.
- **Prefer several small routes** over one big page. Splitting the code across routes keeps each file short.

```ts
// Don't
if (!ticket) return;
if (res.ok) this.ticket = await res.json();

// Do
if (ticket === null) {
	this.error = 'No ticket to cancel.';
} else if (res.ok) {
	this.ticket = await res.json();
} else {
	this.error = await errorText(res);
}
```

## UI components

`src/lib/components/ui` is the shared component library and it is very important.

1. Look there first and use what already exists.
2. If you need new behavior, first try to make resuable component and then use it, do not make compoennets that we'll only be used once or twice, reusable components are components that can be used much times.

Never build one-off UI inline in a route when it could be a reusable component.

## Where the logic lives

- Use **`+page.server.ts`** for loading data, redirects and form actions. It runs only on the server, so it is the right place for redirect rules.
- Do **not** use `+page.ts` for backend calls. It also runs in the browser, where server-only code does not work.
- Inside `+page.server.ts` use `fetch` directly. A fetch handler is already set up for it. Do not add `document.cookie`, `credentials: 'include'` or a CSRF header there, because those are browser-only.
Check the backend api schemas at `./api/backend/src/schemas`

Layout:

- `src/routes/+page.svelte` page markup, `+page.server.ts` server load and form actions
- `src/routes/+layout.svelte` and `+layout.server.ts` shared shell and session
- `src/routes/api/<name>/+server.ts` JSON endpoints
- `src/lib/` shared code, imported through the `$lib` alias
- `src/lib/server/` server only modules, never importable from a component
- `src/lib/components/` presentational components
- `src/hooks.server.ts` session handling and route guards
- `src/app.d.ts` App.Locals and App.PageData types

Entry points: `src/hooks.server.ts`, `src/routes/+layout.server.ts`, `svelte.config.js`.
If `./$types` imports fail to resolve, run `docker compose exec frontend npm exec svelte-kit sync` before assuming a real type error.
Run `docker compose exec frontend npm check` and `docker compose exec frontend npm run build` before returning work.

## Code style

- Svelte 5 runes only: `$state`, `$derived`, `$props`, `$effect`. No `export let`, no `$:` reactive statements, no legacy stores in new code.
- `$effect` is a last resort. Derive values with `$derived` instead of syncing them in an effect.
- Data comes from a `load` function, never from a fetch inside `onMount` for content that should be server rendered.
- Mutations use form actions with progressive enhancement via `use:enhance`. Do not hand roll a fetch POST for a form.
- `load` returns serializable data. Never return a class instance or a database client.
- Import secrets from `$env/static/private` or `$env/dynamic/private`, only inside `src/lib/server/` or a `.server.ts` file.
- Validate every form action payload and every endpoint body with a schema before use.
- Tailwind utilities in markup. Use `<style>` blocks only for something utilities cannot express.
- Components take props and emit callbacks. No component reaches into a global store for data its parent already has.
- Use `#lib` imports, not relative paths that climb directories.

## Boundaries

Do not touch without explicit instruction:

- `.svelte-kit/` and any `./$types` file, both are generated.
- `svelte.config.js` adapter configuration and `vite.config.ts`.
- `pnpm-lock.yaml`. Add dependencies with `pnpm add`.
- `.env`. New variables are documented in `.env.example`.
- Database migration files that have already been applied.
- `.github/workflows/` and hosting configuration.

## Testing

- `docker compose exec frontend pnpm test` runs Vitest, `docker compose exec frontend npm test <path>` runs one file.
- Required tests: every exported function in `src/lib/`, every form action, and every `+server.ts` endpoint.
- `load` functions are tested by calling them with a stubbed event object.
- Component tests only for components with real logic. Do not test markup structure.
- Playwright covers sign in and the primary conversion flow. Keep the e2e suite small.
- A bug fix ships with a test that fails without it.