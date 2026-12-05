import { redirect } from '@sveltejs/kit';
import { api, errorMessage } from '#lib/server/api.ts';
import { avatarSrc } from '#lib/server/format.ts';
import type { PageServerLoad } from './$types';

export type PlayerResult = {
	id: string;
	username: string;
	avatarUrl: string | null;
	level: number;
	elo: number | null; // null before the first duel
};

type BackendSearchResponse = {
	items: {
		id: string;
		username: string;
		avatar_url: string | null;
		level: number;
		rating_elo: number | null;
	}[];
	total: number;
	page: number;
	pages: number;
};

const PAGE_SIZE = 20;

export const load: PageServerLoad = async ({ fetch, url }) => {
	const query = (url.searchParams.get('q') ?? '').trim().slice(0, 32);
	const page = Math.max(1, Number.parseInt(url.searchParams.get('page') ?? '1', 10) || 1);
	const empty = { query, page, pages: 0, total: 0, players: [] as PlayerResult[] };

	if (!query) {
		return { ...empty, error: null as string | null };
	}

	const params = new URLSearchParams({ q: query, page: String(page), size: String(PAGE_SIZE) });

	let response: Response;
	try {
		response = await fetch(`${api('/players')}?${params}`);
	} catch {
		return { ...empty, error: 'Cannot connect to the server. Please try again.' };
	}

	if (response.status === 401) {
		redirect(303, '/login');
	}

	if (!response.ok) {
		return { ...empty, error: await errorMessage(response, 'Could not search players.') };
	}

	const payload: BackendSearchResponse = await response.json();

	return {
		query,
		page: payload.page,
		pages: payload.pages,
		total: payload.total,
		players: payload.items.map((item) => ({
			id: item.id,
			username: item.username,
			avatarUrl: avatarSrc(item.avatar_url),
			level: item.level,
			elo: item.rating_elo
		})),
		error: null as string | null
	};
};
