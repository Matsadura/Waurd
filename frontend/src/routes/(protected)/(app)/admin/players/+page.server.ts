import { error, redirect } from '@sveltejs/kit';
import { adminGet, pageParam, toAdminUser, type AdminUserResponse } from '#lib/server/admin.ts';
import type { PageServerLoad } from './$types';

const PAGE_SIZE = 10;

// Each filter's allowed values, as the backend takes them
const FILTERS = {
	role: ['USER', 'GAME_MASTER'],
	provider: ['LOCAL', 'GOOGLE'],
	online: ['true'],
	suspended: ['true', 'false'],
	sort: ['newest', 'oldest', 'username', 'last_seen']
} as const;

type FilterName = keyof typeof FILTERS;

export const load: PageServerLoad = async ({ fetch, parent, url }) => {
	await parent();

	const query = (url.searchParams.get('q') ?? '').trim();

	if (query.length > 255) {
		error(400, 'Search must be at most 255 characters.');
	}

	// Unknown values are dropped, so a hand-edited URL can't reach the backend
	const filters: Partial<Record<FilterName, string>> = {};
	for (const name of Object.keys(FILTERS) as FilterName[]) {
		const value = url.searchParams.get(name);
		if (value && (FILTERS[name] as readonly string[]).includes(value)) {
			filters[name] = value;
		}
	}

	const page = pageParam(url);
	const params = new URLSearchParams({
		...filters,
		limit: String(PAGE_SIZE),
		offset: String((page - 1) * PAGE_SIZE)
	});

	if (query) {
		params.set('q', query);
	}

	const result = await adminGet<{ users: AdminUserResponse[]; total: number }>(
		fetch,
		`/admin/users?${params.toString()}`,
		'the players'
	);
	const pages = Math.max(1, Math.ceil(result.total / PAGE_SIZE));

	// redirects to the last valid page
	if (page > pages) {
		const redirectParams = new URLSearchParams(url.searchParams);
		redirectParams.set('page', String(pages));
		redirect(302, `/admin/players?${redirectParams.toString()}`);
	}

	return {
		users: result.users.map(toAdminUser),
		total: result.total,
		page,
		pages,
		query,
		filters,
		deleted: url.searchParams.get('deleted')
	};
};
