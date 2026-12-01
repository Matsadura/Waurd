import { error, fail, redirect } from '@sveltejs/kit';
import { errorMessage, serverAPIFetch } from '#lib/server/api.ts';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ fetch, parent }) => {
	const { ticket } = await parent();

	if (ticket === null) {
		redirect(302, '/play');
	} else {
		const matchId = ticket.matched_match_id ?? ticket.ticket_id;
		const matchRes = await serverAPIFetch(fetch, 'GET', `/matchmaking/matches/${matchId}`);

		if (matchRes.status === 404) {
			redirect(302, '/play');
		} else if (!matchRes.ok) {
			error(
				matchRes.status,
				await errorMessage(matchRes, `Could not load private game (HTTP ${matchRes.status}).`)
			);
		} else {
			return { match: await matchRes.json() };
		}
	}
};

export const actions: Actions = {
	cancel: async ({ request, fetch }) => {
		const formData = await request.formData();
		const matchId = String(formData.get('match_id') ?? '');

		const res = await serverAPIFetch(fetch, 'DELETE', `/matchmaking/matches/${matchId}`);

		if (!res.ok && res.status !== 404) {
			return fail(res.status, {
				error: await errorMessage(res, `Could not cancel game (HTTP ${res.status}).`)
			});
		} else {
			redirect(303, '/play');
		}
	}
};
