import type { Handle, HandleFetch } from '@sveltejs/kit/hooks';
import { BACKEND_URL } from '$app/env/private';
import { PUBLIC_BACKEND_URL } from '$app/env/public';
import { CSRF_COOKIE, SESSION_COOKIE, api } from '#lib/server/api.ts';
import { error, redirect } from '@sveltejs/kit';
import { rememberReturnPath } from '#lib/server/return-path.ts';

const backendOrigin = new URL(BACKEND_URL).origin;
const safeMethods = ['GET', 'HEAD', 'OPTIONS', 'TRACE'];

export const handleFetch: HandleFetch = async ({ event, request, fetch }) => {
	if (request.url.startsWith(PUBLIC_BACKEND_URL)) {
		request = new Request(request.url.replace(PUBLIC_BACKEND_URL, BACKEND_URL), request);
	}

	const target = new URL(request.url);

	if (target.origin !== backendOrigin || !target.pathname.startsWith('/api/v1/')) {
		return fetch(request);
	}

	const browserCookies = event.request.headers.get('cookie');
	if (browserCookies) {
		request.headers.set('cookie', browserCookies);
	}

	if (!safeMethods.includes(request.method.toUpperCase())) {
		const csrfToken = event.cookies.get(CSRF_COOKIE);
		if (csrfToken) {
			request.headers.set('X-CSRF-Token', csrfToken);
		}
	}

	return fetch(request);
};

/** Hook to handle user auth */
export const handle: Handle = async ({ event, resolve }) => {
	event.locals.user = null;

	if (event.cookies.get(SESSION_COOKIE)) {
		let response: Response;

		try {
			response = await event.fetch(api('/users/me'), {
				signal: AbortSignal.timeout(5000)
			});
		} catch {
			error(503, 'The server is temporarily unavailable. Please try again.');
		}

		if (response.ok) {
			try {
				event.locals.user = await response.json();
			} catch {
				error(502, 'Invalid response from the server.');
			}
		} else if (response.status !== 401 && response.status !== 403) {
			error(503, 'Could not verify your session. Please try again.');
		}
	}

	const isProtected = event.route.id?.startsWith('/(protected)/');

	if (isProtected && !event.locals.user) {
		// bring them back here after they sign in
		if (event.request.method === 'GET') {
			rememberReturnPath(event.cookies, event.url);
		}
		redirect(303, '/login');
	}

	return resolve(event);
};
