import { avatarSrc } from '#lib/server/format.ts';
import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = ({ locals, url }) => {
	// Revalidate the session when navigating between protected pages.
	void url.pathname;

	return {
		user: locals.user,
		// full link for the navbar avatar; undefined shows the default
		avatarUrl: avatarSrc(locals.user?.avatar_url ?? null) ?? undefined
	};
};
