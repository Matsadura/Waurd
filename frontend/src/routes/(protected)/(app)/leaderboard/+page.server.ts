import { redirect } from '@sveltejs/kit';
import { PUBLIC_BACKEND_URL } from '$app/env/public';
import { api, errorMessage, SESSION_COOKIE } from '#lib/server/api.ts';
import type { PageServerLoad } from './$types';

const LEADERBOARD_FILTERS = ['elo', 'level', 'damage', 'words', 'win_streak', 'heal'] as const;
export type LeaderboardFilter = (typeof LEADERBOARD_FILTERS)[number];

export type PlayerLeaderboardEntry = {
	rank: number;
	user_id: string;
	username: string;
	avatarUrl: string | null;
	value: number;
	matches_played: number;
};

export type WordLeaderboardEntry = {
	rank: number;
	word: string;
	score: number;
	user_id: string;
	username: string;
	match_id: string;
	playedAt: string;
};

type BackendPlayerEntry = {
	rank: number;
	user_id: string;
	username: string;
	avatar_url: string | null;
	value: number;
	matches_played: number;
};

type BackendWordEntry = {
	rank: number;
	word: string;
	score: number;
	user_id: string;
	username: string;
	match_id: string;
	played_at: string;
};

type BackendLeaderboardResponse = {
	filter_by: LeaderboardFilter;
	items: BackendPlayerEntry[] | BackendWordEntry[];
	total: number;
	limit: number;
	offset: number;
};

const PAGE_SIZE = 20;

function parseFilter(raw: string | null): LeaderboardFilter {
	if (raw && (LEADERBOARD_FILTERS as readonly string[]).includes(raw)) {
		return raw as LeaderboardFilter;
	}
	return 'elo';
}

function parsePage(raw: string | null): number {
	const parsed = Number.parseInt(raw ?? '1', 10);
	return Number.isFinite(parsed) && parsed >= 1 ? parsed : 1;
}

function resolveAvatarUrl(avatarUrl: string | null): string | null {
	if (!avatarUrl) return null;
	return avatarUrl.startsWith('/') ? `${PUBLIC_BACKEND_URL}${avatarUrl}` : avatarUrl;
}

function formatPlayedAt(isoDate: string): string {
	const date = new Date(isoDate);
	if (Number.isNaN(date.getTime())) return '';
	return date.toLocaleDateString('en-US', {
		month: 'short',
		day: 'numeric',
		year: 'numeric'
	});
}

export const load: PageServerLoad = async ({ cookies, fetch, locals, url }) => {
	if (!cookies.get(SESSION_COOKIE) || !locals.user) {
		redirect(303, `/login?redirectTo=${encodeURIComponent(url.pathname + url.search)}`);
	}

	const filterBy = parseFilter(url.searchParams.get('filter_by'));
	const currentPage = parsePage(url.searchParams.get('page'));
	const offset = (currentPage - 1) * PAGE_SIZE;

	const params = new URLSearchParams({
		filter_by: filterBy,
		limit: String(PAGE_SIZE),
		offset: String(offset)
	});

	let response: Response;

	try {
		response = await fetch(`${api('/leaderboards')}?${params.toString()}`);
	} catch {
		return {
			filterBy,
			currentPage,
			limit: PAGE_SIZE,
			offset,
			total: 0,
			playerItems: [] as PlayerLeaderboardEntry[],
			wordItems: [] as WordLeaderboardEntry[],
			currentUserId: locals.user.id,
			error: 'Cannot connect to the server. Please try again.'
		};
	}

	if (response.status === 401) {
		redirect(303, `/login?redirectTo=${encodeURIComponent(url.pathname + url.search)}`);
	}

	if (!response.ok) {
		return {
			filterBy,
			currentPage,
			limit: PAGE_SIZE,
			offset,
			total: 0,
			playerItems: [] as PlayerLeaderboardEntry[],
			wordItems: [] as WordLeaderboardEntry[],
			currentUserId: locals.user.id,
			error: await errorMessage(response, 'Could not load the leaderboard.')
		};
	}

	const payload: BackendLeaderboardResponse = await response.json();

	if (payload.filter_by === 'words') {
		const wordItems: WordLeaderboardEntry[] = (payload.items as BackendWordEntry[]).map((item) => ({
			rank: item.rank,
			word: item.word,
			score: item.score,
			user_id: item.user_id,
			username: item.username,
			match_id: item.match_id,
			playedAt: formatPlayedAt(item.played_at)
		}));

		return {
			filterBy: payload.filter_by,
			currentPage,
			limit: payload.limit,
			offset: payload.offset,
			total: payload.total,
			playerItems: [] as PlayerLeaderboardEntry[],
			wordItems,
			currentUserId: locals.user.id,
			error: null as string | null
		};
	}

	const playerItems: PlayerLeaderboardEntry[] = (payload.items as BackendPlayerEntry[]).map(
		(item) => ({
			rank: item.rank,
			user_id: item.user_id,
			username: item.username,
			avatarUrl: resolveAvatarUrl(item.avatar_url),
			value: item.value,
			matches_played: item.matches_played
		})
	);

	return {
		filterBy: payload.filter_by,
		currentPage,
		limit: payload.limit,
		offset: payload.offset,
		total: payload.total,
		playerItems,
		wordItems: [] as WordLeaderboardEntry[],
		currentUserId: locals.user.id,
		error: null as string | null
	};
};
