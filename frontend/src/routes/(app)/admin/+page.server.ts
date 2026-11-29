import { error, redirect } from '@sveltejs/kit';
import { api } from '#lib/server/api.ts';
import { toAdminUser, type AdminUserResponse } from '#lib/server/admin.ts';
import type { PageServerLoad } from './$types';

const PAGE_SIZE = 10;

export const load: PageServerLoad = async ({ fetch, parent, url }) => {
	await parent();

	const query = (url.searchParams.get('q') ?? '').trim();

	if (query.length > 255) {
		error(400, 'Search must be at most 255 characters.');
	}

	const requestedPage = Number(url.searchParams.get('page') ?? 1);
	const page = Number.isSafeInteger(requestedPage) && requestedPage > 0 ? requestedPage : 1;

	const params = new URLSearchParams({
		limit: String(PAGE_SIZE),
		offset: String((page - 1) * PAGE_SIZE)
	});

	if (query) {
		params.set('q', query);
	}

	let response: Response;

	try {
		response = await fetch(api(`/admin/users?${params.toString()}`));
	} catch {
		error(502, 'Cannot connect to the backend.');
	}

	if (response.status === 401) {
		redirect(303, '/login');
	}

	if (response.status === 403) {
		error(404, 'Not found');
	}

	if (!response.ok) {
		error(502, 'Could not retrieve the users.');
	}

	const result: { users: AdminUserResponse[]; total: number } = await response.json();
	const pages = Math.max(1, Math.ceil(result.total / PAGE_SIZE));

	// redirects to the last valid page
	if (page > pages) {
		const redirectParams = new URLSearchParams({ page: String(pages) });

		if (query) {
			redirectParams.set('q', query);
		}

		redirect(302, `/admin?${redirectParams.toString()}`);
	}

	return {
		users: result.users.map(toAdminUser),
		total: result.total,
		page,
		pages,
		query,
		deleted: url.searchParams.get('deleted')
	};
};
