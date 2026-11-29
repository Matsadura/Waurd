import { error, fail, redirect } from '@sveltejs/kit';
import * as v from 'valibot';
import { profileSchema } from '#lib/schemas/profile.ts';
import { api, jsonPatch, CSRF_COOKIE } from '#lib/server/api.ts';
import {
	adminRequest,
	requireGameMaster,
	toAdminUser,
	UUID_PATTERN,
	type AdminUserResponse
} from '#lib/server/admin.ts';
import type { Actions, PageServerLoad } from './$types';

type StatsResponse = {
	matches_played: number;
	wins: number;
	losses: number;
	rating_elo: number;
	best_win_streak: number;
	highest_scoring_word: string | null;
};

export const load: PageServerLoad = async ({ fetch, params, parent }) => {
	const { adminId } = await parent();

	if (!UUID_PATTERN.test(params.id)) {
		error(404, 'Player not found');
	}

	let userResponse: Response;
	let statsResponse: Response;

	try {
		[userResponse, statsResponse] = await Promise.all([
			fetch(api(`/admin/users/${params.id}`)),
			fetch(api(`/users/${params.id}/stats`))
		]);
	} catch {
		error(502, 'Cannot connect to the backend.');
	}

	if (userResponse.status === 401) {
		redirect(303, '/login');
	}

	if (userResponse.status === 403) {
		error(404, 'Not found');
	}

	if (userResponse.status === 404) {
		error(404, 'Player not found');
	}

	if (!userResponse.ok) {
		error(502, 'Could not retrieve this player.');
	}

	const user: AdminUserResponse = await userResponse.json();
	// A player who never finished a match has no stats row yet (404)
	const stats: StatsResponse | null = statsResponse.ok ? await statsResponse.json() : null;

	return {
		player: toAdminUser(user),
		isSelf: user.id === adminId,
		stats: stats && {
			elo: stats.rating_elo,
			games: stats.matches_played,
			wins: stats.wins,
			losses: stats.losses,
			bestWinStreak: stats.best_win_streak,
			bestWord: stats.highest_scoring_word
		}
	};
};

// Every action checks the role itself: layout loads don't run before actions.
function guard(
	locals: App.Locals,
	path: string,
	cookies: { get(name: string): string | undefined }
) {
	requireGameMaster(locals.user, path);

	return cookies.get(CSRF_COOKIE) ? null : 'CSRF token missing. Please log in again.';
}

export const actions = {
	updateProfile: async ({ request, fetch, cookies, locals, params, url }) => {
		const section = 'profile';
		const data = await request.formData();
		const values = {
			username: String(data.get('username') ?? ''),
			email: String(data.get('email') ?? '')
		};

		const csrfError = guard(locals, url.pathname, cookies);
		if (csrfError) {
			return fail(403, { section, error: csrfError, values });
		}

		const result = v.safeParse(profileSchema, values);

		if (!result.success) {
			return fail(400, { section, error: result.issues[0].message, values });
		}

		// Only send what changed
		const changes: { username?: string; email?: string } = {};

		if (result.output.username !== String(data.get('current-username') ?? '')) {
			changes.username = result.output.username;
		}

		if (result.output.email !== String(data.get('current-email') ?? '')) {
			changes.email = result.output.email;
		}

		if (!Object.keys(changes).length) {
			return fail(400, { section, error: 'There is nothing to save yet.', values });
		}

		const outcome = await adminRequest(
			fetch,
			`/admin/users/${params.id}`,
			jsonPatch(changes),
			'Could not update this player. Please try again.'
		);

		if (outcome.error) {
			return fail(outcome.status, { section, error: outcome.error, values });
		}

		return { section, error: null, message: 'Profile updated.' };
	},

	setRole: async ({ request, fetch, cookies, locals, params, url }) => {
		const section = 'role';
		const csrfError = guard(locals, url.pathname, cookies);

		if (csrfError) {
			return fail(403, { section, error: csrfError });
		}

		const role = String((await request.formData()).get('role') ?? '');

		if (role !== 'USER' && role !== 'GAME_MASTER') {
			return fail(400, { section, error: 'Invalid role.' });
		}

		const outcome = await adminRequest(
			fetch,
			`/admin/users/${params.id}`,
			jsonPatch({ role }),
			'Could not change the role. Please try again.'
		);

		if (outcome.error) {
			return fail(outcome.status, { section, error: outcome.error });
		}

		return {
			section,
			error: null,
			message: role === 'GAME_MASTER' ? 'Now a game master.' : 'Now a regular player.'
		};
	},

	removeAvatar: async ({ fetch, cookies, locals, params, url }) => {
		const section = 'avatar';
		const csrfError = guard(locals, url.pathname, cookies);

		if (csrfError) {
			return fail(403, { section, error: csrfError });
		}

		const outcome = await adminRequest(
			fetch,
			`/admin/users/${params.id}/avatar`,
			{ method: 'DELETE' },
			'Could not remove the avatar. Please try again.'
		);

		if (outcome.error) {
			return fail(outcome.status, { section, error: outcome.error });
		}

		return { section, error: null, message: 'Avatar removed.' };
	},

	deleteUser: async ({ request, fetch, cookies, locals, params, url }) => {
		const section = 'delete';
		const csrfError = guard(locals, url.pathname, cookies);

		if (csrfError) {
			return fail(403, { section, error: csrfError });
		}

		const data = await request.formData();
		const username = String(data.get('username') ?? '');

		// The player's name typed out, so nobody is deleted by a stray click
		if (String(data.get('confirm') ?? '').trim() !== username) {
			return fail(400, { section, error: `Type ${username} to confirm.` });
		}

		const outcome = await adminRequest(
			fetch,
			`/admin/users/${params.id}`,
			{ method: 'DELETE' },
			'Could not delete this player. Please try again.'
		);

		if (outcome.error) {
			return fail(outcome.status, { section, error: outcome.error });
		}

		redirect(303, `/admin?deleted=${encodeURIComponent(username)}`);
	}
} satisfies Actions;
