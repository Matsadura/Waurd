import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = ({ locals, url }) => {
	// Revalidate the session when navigating between protected pages.
	void url.pathname;

	return {
		user: locals.user
	};
};
