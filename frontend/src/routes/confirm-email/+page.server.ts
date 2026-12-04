import { fail, redirect } from '@sveltejs/kit';
import { api, errorMessage, jsonPost, CSRF_COOKIE, SESSION_COOKIE } from '#lib/server/api.ts';
import type { Actions } from './$types';

export const actions = {
	// A button, not on page load: mail scanners open links and must not confirm them
	default: async ({ url, fetch, cookies }) => {
		const token = url.searchParams.get('token') ?? '';

		let response: Response;
		try {
			response = await fetch(api('/users/email/confirm'), jsonPost({ token }));
		} catch {
			return fail(502, { error: 'Cannot connect to the server. Please try again.' });
		}

		if (!response.ok) {
			return fail(response.status, {
				error: await errorMessage(response, 'Could not confirm your email. Please try again.')
			});
		}

		// the backend signed every session out; log in with the new address
		cookies.delete(SESSION_COOKIE, { path: '/' });
		cookies.delete(CSRF_COOKIE, { path: '/' });
		redirect(303, '/login?email_updated=1');
	}
} satisfies Actions;
