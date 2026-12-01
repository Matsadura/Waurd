import { error, redirect } from '@sveltejs/kit';
import { errorMessage, serverAPIFetch } from '#lib/server/api.ts';
import { routeForTicket, type MatchmakingTicket } from '#lib/utils/matchmaking.ts';
import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = async ({ fetch, url }) => {
	const res = await serverAPIFetch(fetch, 'GET', '/matchmaking/status');
	let ticket: MatchmakingTicket | null = null;
	let statusError: string | null = null;

	if (res.ok) {
		ticket = (await res.json()) as MatchmakingTicket;
	} else if (res.status !== 404) {
		statusError = await errorMessage(
			res,
			`Could not check matchmaking status (HTTP ${res.status}).`
		);
	}

	if (statusError !== null && url.pathname !== '/play') {
		error(res.status, statusError);
	} else if (statusError === null) {
		const target = routeForTicket(ticket);
		if (url.pathname !== target) {
			redirect(302, target);
		}
	}

	return { ticket, statusError };
};
