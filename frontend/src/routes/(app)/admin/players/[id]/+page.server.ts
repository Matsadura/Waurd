import { error, fail, redirect, type Cookies } from '@sveltejs/kit';
import * as v from 'valibot';
import { profileSchema } from '#lib/schemas/profile.ts';
import { api, jsonPatch, jsonPost, CSRF_COOKIE } from '#lib/server/api.ts';
import {
	adminGet,
	adminRequest,
	requireGameMaster,
	toAdminUser,
	toAuditEntry,
	toLiveMatch,
	UUID_PATTERN,
	type AdminActionResponse,
	type AdminMatchResponse,
	type AdminUserDetailResponse
} from '#lib/server/admin.ts';
import { toProfileMatch, type MatchResponse } from '#lib/server/profile-matches.ts';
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

	const user: AdminUserDetailResponse = await userResponse.json();
	// A player who never finished a match has no stats row yet (404)
	const stats: StatsResponse | null = statsResponse.ok ? await statsResponse.json() : null;

	const [duels, active, audit] = await Promise.all([
		adminGet<{ items: MatchResponse[]; total: number }>(
			fetch,
			`/users/${params.id}/matches?status=FINISHED&size=5`,
			"this player's duels"
		),
		adminGet<{ matches: AdminMatchResponse[] }>(
			fetch,
			`/admin/matches?status=ACTIVE&user_id=${params.id}`,
			"this player's matches"
		),
		adminGet<{ actions: AdminActionResponse[]; total: number }>(
			fetch,
			`/admin/audit?target_id=${params.id}&limit=5`,
			'the audit log'
		)
	]);

	return {
		player: toAdminUser(user),
		isSelf: user.id === adminId,
		loginFailures: user.login_failures,
		loginLocked: user.login_locked,
		stats: stats && {
			elo: stats.rating_elo,
			games: stats.matches_played,
			wins: stats.wins,
			losses: stats.losses,
			bestWinStreak: stats.best_win_streak,
			bestWord: stats.highest_scoring_word
		},
		duels: duels.items.map((match) => toProfileMatch(match, user.id)),
		duelCount: duels.total,
		activeMatches: active.matches.map(toLiveMatch),
		history: audit.actions.map(toAuditEntry),
		historyCount: audit.total
	};
};

// Every action checks the role itself: layout loads don't run before actions.
function guard(locals: App.Locals, url: URL, cookies: Cookies): string | null {
	requireGameMaster(locals.user, url.pathname);

	return cookies.get(CSRF_COOKIE) ? null : 'CSRF token missing. Please log in again.';
}

// One request to the admin API whose result is a message in one section
async function act(
	event: { fetch: typeof globalThis.fetch; locals: App.Locals; url: URL; cookies: Cookies },
	section: string,
	path: string,
	init: RequestInit,
	fallback: string,
	message: string
) {
	const csrfError = guard(event.locals, event.url, event.cookies);

	if (csrfError) {
		return fail(403, { section, error: csrfError });
	}

	const outcome = await adminRequest(event.fetch, path, init, fallback);

	if (outcome.error) {
		return fail(outcome.status, { section, error: outcome.error });
	}

	return { section, error: null, message };
}

const DURATIONS = new Set(['1', '3', '7', '30', 'forever']);

export const actions = {
	updateProfile: async ({ request, fetch, cookies, locals, params, url }) => {
		const section = 'profile';
		const data = await request.formData();
		const values = {
			username: String(data.get('username') ?? ''),
			email: String(data.get('email') ?? '')
		};

		const csrfError = guard(locals, url, cookies);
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

	setRole: async (event) => {
		const role = String((await event.request.formData()).get('role') ?? '');

		if (role !== 'USER' && role !== 'GAME_MASTER') {
			return fail(400, { section: 'role', error: 'Invalid role.' });
		}

		return act(
			event,
			'role',
			`/admin/users/${event.params.id}`,
			jsonPatch({ role }),
			'Could not change the role. Please try again.',
			role === 'GAME_MASTER' ? 'Now a game master.' : 'Now a regular player.'
		);
	},

	removeAvatar: (event) =>
		act(
			event,
			'avatar',
			`/admin/users/${event.params.id}/avatar`,
			{ method: 'DELETE' },
			'Could not remove the avatar. Please try again.',
			'Avatar removed.'
		),

	suspend: async (event) => {
		const data = await event.request.formData();
		const reason = String(data.get('reason') ?? '').trim();
		const duration = String(data.get('duration') ?? '');

		if (!reason) {
			return fail(400, { section: 'suspension', error: 'Give a reason; the player sees it.' });
		}

		if (reason.length > 255) {
			return fail(400, { section: 'suspension', error: 'Keep the reason under 255 characters.' });
		}

		if (!DURATIONS.has(duration)) {
			return fail(400, { section: 'suspension', error: 'Choose how long.' });
		}

		return act(
			event,
			'suspension',
			`/admin/users/${event.params.id}/suspension`,
			jsonPost(duration === 'forever' ? { reason } : { reason, days: Number(duration) }),
			'Could not suspend this player. Please try again.',
			'Suspended and signed out.'
		);
	},

	liftSuspension: (event) =>
		act(
			event,
			'suspension',
			`/admin/users/${event.params.id}/suspension`,
			{ method: 'DELETE' },
			'Could not lift the suspension. Please try again.',
			'Suspension lifted. They can sign in again.'
		),

	signOut: (event) =>
		act(
			event,
			'support',
			`/admin/users/${event.params.id}/sign-out`,
			{ method: 'POST' },
			'Could not sign this player out. Please try again.',
			'Signed out of every session.'
		),

	clearLockout: (event) =>
		act(
			event,
			'support',
			`/admin/users/${event.params.id}/login-lockout`,
			{ method: 'DELETE' },
			'Could not clear the lockout. Please try again.',
			'Lockout cleared. They can sign in right away.'
		),

	passwordReset: (event) =>
		act(
			event,
			'support',
			`/admin/users/${event.params.id}/password-reset`,
			{ method: 'POST' },
			'Could not send the email. Please try again.',
			'Password reset email sent.'
		),

	disableTwoFactor: (event) =>
		act(
			event,
			'support',
			`/admin/users/${event.params.id}/two-factor`,
			{ method: 'DELETE' },
			'Could not turn off two-factor. Please try again.',
			'Two-factor turned off.'
		),

	endMatch: async (event) => {
		const matchId = String((await event.request.formData()).get('matchId') ?? '');

		if (!UUID_PATTERN.test(matchId)) {
			return fail(400, { section: 'matches', error: 'Invalid match.' });
		}

		return act(
			event,
			'matches',
			`/admin/matches/${matchId}/end`,
			{ method: 'POST' },
			'Could not end the match. Please try again.',
			'Match ended.'
		);
	},

	deleteUser: async ({ request, fetch, cookies, locals, params, url }) => {
		const section = 'delete';
		const csrfError = guard(locals, url, cookies);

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

		redirect(303, `/admin/players?deleted=${encodeURIComponent(username)}`);
	}
} satisfies Actions;
