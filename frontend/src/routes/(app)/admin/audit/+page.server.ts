import { adminGet, pageParam, toAuditEntry, type AdminActionResponse } from '#lib/server/admin.ts';
import { redirect } from '@sveltejs/kit';
import type { PageServerLoad } from './$types';

const PAGE_SIZE = 25;

export const load: PageServerLoad = async ({ fetch, parent, url }) => {
	await parent();

	const page = pageParam(url);
	const result = await adminGet<{ actions: AdminActionResponse[]; total: number }>(
		fetch,
		`/admin/audit?limit=${PAGE_SIZE}&offset=${(page - 1) * PAGE_SIZE}`,
		'the audit log'
	);
	const pages = Math.max(1, Math.ceil(result.total / PAGE_SIZE));

	if (page > pages) {
		redirect(302, `/admin/audit?page=${pages}`);
	}

	return { entries: result.actions.map(toAuditEntry), total: result.total, page, pages };
};
