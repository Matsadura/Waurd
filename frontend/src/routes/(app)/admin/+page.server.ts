import { fail } from '@sveltejs/kit';
import { CSRF_COOKIE } from '#lib/server/api.ts';
import {
	adminGet,
	adminRequest,
	requireGameMaster,
	toAuditEntry,
	toLiveMatch,
	UUID_PATTERN,
	type AdminActionResponse,
	type AdminMatchResponse
} from '#lib/server/admin.ts';
import type { Actions, PageServerLoad } from './$types';

type StatsResponse = {
	players: number;
	online: number;
	game_masters: number;
	suspended: number;
	live_matches: number;
	matches_today: number;
	new_players_week: number;
};

export const load: PageServerLoad = async ({ fetch, parent }) => {
	await parent();

	const [stats, matches, audit] = await Promise.all([
		adminGet<StatsResponse>(fetch, '/admin/stats', 'the overview'),
		adminGet<{ matches: AdminMatchResponse[]; total: number }>(
			fetch,
			'/admin/matches?status=ACTIVE&limit=20',
			'the live matches'
		),
		adminGet<{ actions: AdminActionResponse[] }>(fetch, '/admin/audit?limit=5', 'the audit log')
	]);

	return {
		stats,
		matches: matches.matches.map(toLiveMatch),
		moreMatches: matches.total - matches.matches.length,
		recent: audit.actions.map(toAuditEntry)
	};
};

export const actions = {
	endMatch: async ({ request, fetch, cookies, locals, url }) => {
		requireGameMaster(locals.user, url.pathname);
		const section = 'matches';

		if (!cookies.get(CSRF_COOKIE)) {
			return fail(403, { section, error: 'CSRF token missing. Please log in again.' });
		}

		const matchId = String((await request.formData()).get('matchId') ?? '');

		if (!UUID_PATTERN.test(matchId)) {
			return fail(400, { section, error: 'Invalid match.' });
		}

		const outcome = await adminRequest(
			fetch,
			`/admin/matches/${matchId}/end`,
			{ method: 'POST' },
			'Could not end the match. Please try again.'
		);

		if (outcome.error) {
			return fail(outcome.status, { section, error: outcome.error });
		}

		return { section, error: null, message: 'Match ended. Both players can queue again.' };
	}
} satisfies Actions;
