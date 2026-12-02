import { fail, redirect } from '@sveltejs/kit';
import { errorMessage, serverAPIFetch } from '#lib/server/api.ts';
import {
	routeForLobbyMatch,
	routeForTicket,
	type MatchmakingTicket,
	type MatchStatus
} from '#lib/utils/matchmaking.ts';
import type { Actions } from './$types';

export const actions: Actions = {
	queue: async ({ request, fetch }) => {
		const formData = await request.formData();
		const seconds = Number(formData.get('time_control_seconds') ?? 300);

		const res = await serverAPIFetch(fetch, 'POST', '/matchmaking/queue', {
			time_control_seconds: seconds
		});

		if (!res.ok) {
			return fail(res.status, {
				error: await errorMessage(res, `Could not join queue (HTTP ${res.status}).`)
			});
		} else {
			const ticket = (await res.json()) as MatchmakingTicket;
			redirect(303, routeForTicket(ticket));
		}
	},

	private: async ({ request, fetch }) => {
		const formData = await request.formData();
		const seconds = Number(formData.get('time_control_seconds') ?? 300);

		const res = await serverAPIFetch(fetch, 'POST', '/matchmaking/matches/custom', {
			time_control_seconds: seconds
		});

		if (!res.ok) {
			return fail(res.status, {
				error: await errorMessage(res, `Could not create private game (HTTP ${res.status}).`)
			});
		} else {
			redirect(303, '/play/friend');
		}
	},

	join: async ({ request, fetch }) => {
		const formData = await request.formData();
		const code = String(formData.get('invite_code') ?? '')
			.trim()
			.toUpperCase();

		const res = await serverAPIFetch(fetch, 'POST', '/matchmaking/matches/join', {
			invite_code: code
		});

		if (!res.ok) {
			return fail(res.status, {
				error: 'Join code: ' + (await errorMessage(res, `Could not join game (HTTP ${res.status}).`))
			});
		} else {
			const match = (await res.json()) as { id: string; status: MatchStatus };
			redirect(303, routeForLobbyMatch(match));
		}
	}
};
