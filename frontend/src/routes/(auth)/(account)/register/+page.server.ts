import { fail, redirect } from '@sveltejs/kit';
import {
	api,
	jsonPost,
	errorMessage,
	forwardCookies,
	SESSION_COOKIE,
	CSRF_COOKIE
} from '#lib/server/api.ts';
import { takeReturnPath } from '#lib/server/return-path.ts';
import * as v from 'valibot';
import { registerSchema } from '#lib/schemas/register.ts';
import type { Actions } from './$types';

export const actions = {
	default: async ({ request, fetch, cookies }) => {
		const data = await request.formData();

		const username = String(data.get('username') ?? '');
		const email = String(data.get('email') ?? '');
		const password = String(data.get('password') ?? '');
		const confirmPassword = String(data.get('confirm-password') ?? '');
		const termsAccepted = data.get('terms') === 'on';

		const values = { username, email };

		const result = v.safeParse(registerSchema, {
			username,
			email,
			password,
			confirmPassword,
			termsAccepted
		});

		if (!result.success) {
			return fail(400, {
				error: result.issues[0].message,
				values
			});
		}

		let response: Response;
		try {
			response = await fetch(
				api('/auth/register'),
				jsonPost({
					username: result.output.username,
					email: result.output.email,
					password: result.output.password
				})
			);
		} catch {
			return fail(502, {
				error: 'Cannot connect to the server. Please try again.',
				values
			});
		}

		if (!response.ok) {
			return fail(response.status, {
				error: await errorMessage(response, 'Registration failed. Please try again.'),
				values
			});
		}

		// sign the new player in, so they don't type it all again
		const login = await fetch(
			api('/auth/login'),
			jsonPost({ email: result.output.email, password: result.output.password })
		).catch(() => null);

		if (login?.status === 200 && forwardCookies(login, cookies, [SESSION_COOKIE, CSRF_COOKIE])) {
			redirect(303, takeReturnPath(cookies));
		}

		// the account exists either way; the login page says so
		redirect(303, '/login?registered=1');
	}
} satisfies Actions;
