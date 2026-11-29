import { error, redirect } from '@sveltejs/kit';
import { api } from '#lib/server/api.ts';
import { toProfileMatch, type MatchResponse } from '#lib/server/profile-matches.ts';
import type { PageServerLoad } from './$types';

const PAGE_SIZE = 8;

type MatchesResponse = {
	items: MatchResponse[];
	total: number;
	page: number;
	pages: number;
};

export const load: PageServerLoad = async ({ params, url, fetch, locals }) => {
	if (!locals.user) {
		redirect(303, '/login');
	}

	if (params.id === locals.user.id) {
		redirect(303, '/profile/history');
	}

	const requestedPage = Number(url.searchParams.get('page') ?? 1);
	const page = Number.isSafeInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;

	let response: Response;

	try {
		response = await fetch(
			api(`/players/${params.id}/matches?status=FINISHED&page=${page}&size=${PAGE_SIZE}`)
		);
	} catch {
		error(502, 'Cannot connect to the backend.');
	}

	if (response.status === 401) {
		redirect(303, '/login');
	}

	if (response.status === 404 || response.status === 422) {
		error(404, 'Player not found.');
	}

	if (!response.ok) {
		error(502, 'Could not retrieve player duels.');
	}

	const history: MatchesResponse = await response.json();
	const lastPage = Math.max(1, history.pages);

	if (page > lastPage) {
		redirect(302, `/players/${params.id}/history?page=${lastPage}`);
	}

	return {
		playerId: params.id,
		matches: history.items.map((match) => toProfileMatch(match, params.id)),
		pagination: {
			page: history.page,
			pages: history.pages,
			total: history.total
		}
	};
};
