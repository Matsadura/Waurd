import { fail, redirect } from '@sveltejs/kit';
import { errorMessage, serverAPIFetch } from '#lib/server/api.ts';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ parent, fetch }) => {
	const { ticket } = await parent();

	if (ticket === null) {
		redirect(302, '/play');
	}

	// the usual wait in this mode; the page still works without it
	let typicalWait: number | null = null;
	const res = await serverAPIFetch(fetch, 'GET', '/matchmaking/overview').catch(() => null);
	if (res?.ok) {
		const overview: { typical_wait_seconds: Record<string, number | null> } = await res.json();
		typicalWait = overview.typical_wait_seconds[ticket.mode] ?? null;
	}

	return { ticket, typicalWait };
};

export const actions: Actions = {
	leave: async ({ request, fetch }) => {
		const formData = await request.formData();
		const seconds = Number(formData.get('time_control_seconds'));

		const res = await serverAPIFetch(fetch, 'DELETE', '/matchmaking/queue', {
			time_control_seconds: seconds
		});

		if (!res.ok && res.status !== 404) {
			return fail(res.status, {
				error: await errorMessage(res, `Could not leave queue (HTTP ${res.status}).`)
			});
		} else {
			redirect(303, '/play');
		}
	},

	accept: async ({ fetch }) => {
		const res = await serverAPIFetch(fetch, 'POST', '/matchmaking/ready/accept');

		if (res.status === 404) {
			// too late: the time ran out or the other player declined
			redirect(303, '/play?search=missed');
		} else if (!res.ok) {
			return fail(res.status, {
				error: await errorMessage(res, `Could not accept the match (HTTP ${res.status}).`)
			});
		}
	},

	decline: async ({ fetch }) => {
		const res = await serverAPIFetch(fetch, 'POST', '/matchmaking/ready/decline');

		if (!res.ok && res.status !== 404) {
			return fail(res.status, {
				error: await errorMessage(res, `Could not decline the match (HTTP ${res.status}).`)
			});
		}
		redirect(303, '/play?search=declined');
	}
};
