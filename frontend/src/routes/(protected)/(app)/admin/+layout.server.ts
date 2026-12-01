import { requireGameMaster } from '#lib/server/admin.ts';
import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = ({ locals, url }) => {
	const me = requireGameMaster(locals.user, url.pathname);

	return { adminId: me.id };
};
