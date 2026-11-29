import { PUBLIC_BACKEND_URL } from '$app/env/public';
import { error, redirect } from '@sveltejs/kit';
import { api } from '#lib/server/api.ts';
import type { LayoutServerLoad } from './$types';
import type { FriendshipStatus } from '#lib/types/profile.ts';

type PublicPlayerResponse = {
	id: string;
	username: string;
	avatar_url: string | null;
	created_at: string;
	level: number;
	xp_into_level: number;
	xp_for_next_level: number;
	is_online: boolean | null;
	friendship: {
		status: FriendshipStatus;
		request_id: number | null;
	} | null;
	stats: {
		rating_elo: number;
		matches_played: number;
		wins: number;
		losses: number;
		win_streak: number;
		best_win_streak: number;
	} | null;
	achievements: {
		achievement_id: string;
		name: string;
		description: string;
		xp_reward: number;
		unlocked_at: string;
	}[];
};

export const load: LayoutServerLoad = async ({ params, locals, fetch }) => {
	if (!locals.user) {
		redirect(303, '/login');
	}

	if (params.id === locals.user.id) {
		redirect(303, '/profile');
	}

	let response: Response;

	try {
		response = await fetch(api(`/players/${params.id}`));
	} catch {
		error(502, 'Cannot connect to the backend.');
	}

	if (response.status === 401) {
		redirect(303, '/login');
	}

	if (response.status === 404 || response.status === 422) {
		error(404, 'Player not found.');
	}

	if (!response.ok) {
		error(502, 'Could not retrieve player profile.');
	}

	const player: PublicPlayerResponse = await response.json();

	return {
		player: {
			id: player.id,
			username: player.username,
			level: player.level,
			online: player.is_online,
			friendship: player.friendship
				? {
						status: player.friendship.status,
						requestId: player.friendship.request_id
					}
				: null,
			avatarUrl: player.avatar_url?.startsWith('/')
				? `${PUBLIC_BACKEND_URL}${player.avatar_url}`
				: player.avatar_url,
			xpIntoLevel: player.xp_into_level,
			xpForNextLevel: player.xp_for_next_level,
			joined: new Date(player.created_at).toLocaleDateString('en-US', {
				month: 'short',
				day: 'numeric',
				year: 'numeric'
			}),
			stats: player.stats
				? {
						elo: player.stats.rating_elo,
						games: player.stats.matches_played,
						wins: player.stats.wins,
						losses: player.stats.losses,
						winStreak: player.stats.win_streak,
						bestWinStreak: player.stats.best_win_streak
					}
				: null,
			achievements: player.achievements.map((achievement) => ({
				id: achievement.achievement_id,
				name: achievement.name,
				description: achievement.description,
				xpReward: achievement.xp_reward,
				unlockedAt: new Date(achievement.unlocked_at).toLocaleDateString('en-US', {
					month: 'short',
					day: 'numeric',
					year: 'numeric'
				})
			}))
		}
	};
};
