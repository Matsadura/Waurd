import { fail, redirect } from '@sveltejs/kit';
import { errorMessage, serverAPIFetch } from '#lib/server/api.ts';
import type { Actions, PageServerLoad } from './$types';

export const load: PageServerLoad = async ({ parent }) => {
	const { ticket } = await parent();

	if (ticket === null) {
		redirect(302, '/play');
	} else {
		return { ticket };
	}
};

export const actions: Actions = {
	default: async ({ request, fetch }) => {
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
	}
};
