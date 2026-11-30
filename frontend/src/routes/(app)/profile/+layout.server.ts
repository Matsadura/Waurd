import { redirect } from '@sveltejs/kit';
import { avatarSrc, formatDate } from '#lib/server/format.ts';
import type { LayoutServerLoad } from './$types';

export const load: LayoutServerLoad = ({ locals }) => {
	if (!locals.user) {
		redirect(303, '/login');
	}

	const me = locals.user;

	return {
		profile: {
			id: me.id,
			username: me.username,
			level: me.level,
			avatarUrl: avatarSrc(me.avatar_url),
			xpIntoLevel: me.xp_into_level,
			xpForNextLevel: me.xp_for_next_level,
			joined: formatDate(me.created_at)
		}
	};
};
