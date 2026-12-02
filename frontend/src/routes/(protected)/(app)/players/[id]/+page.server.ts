import { error, redirect } from '@sveltejs/kit';
import { api } from '#lib/server/api.ts';
import { toProfileMatch, type MatchResponse } from '#lib/server/profile-matches.ts';
import type { PageServerLoad } from './$types';

type MatchesResponse = {
	items: MatchResponse[];
};

export const load: PageServerLoad = async ({ fetch, parent }) => {
	const { player } = await parent();

	let response: Response;

	try {
		response = await fetch(api(`/players/${player.id}/matches?status=FINISHED&page=1&size=4`));
	} catch {
		error(502, 'Cannot connect to the backend.');
	}

	if (response.status === 401) {
		redirect(303, '/login');
	}

	if (response.status === 404) {
		error(404, 'Player not found.');
	}

	if (!response.ok) {
		error(502, 'Could not retrieve recent duels.');
	}

	const matches: MatchesResponse = await response.json();

	return {
		recentMatches: matches.items.map((match) => toProfileMatch(match, player.id))
	};
};
