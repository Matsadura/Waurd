import { fail, redirect } from '@sveltejs/kit';
import { errorMessage, serverAPIFetch } from '#lib/server/api.ts';
import { avatarSrc } from '#lib/server/format.ts';
import { toFriend, type FriendResponse } from '#lib/server/profile-friends.ts';
import { toProfileMatch, type MatchResponse } from '#lib/server/profile-matches.ts';
import {
	MATCH_MODES,
	routeForLobbyMatch,
	routeForTicket,
	type MatchMode,
	type MatchmakingTicket,
	type MatchStatus
} from '#lib/utils/matchmaking.ts';
import type { Actions, PageServerLoad } from './$types';

type StatsResponse = {
	matches_played: number;
	wins: number;
	rating_elo: number;
	win_streak: number;
};

type LoadoutResponse = {
	max_slots: number;
	equipped_perks: { id: string; name: string; description: string; rarity: string }[];
};

type PendingRequestResponse = FriendResponse & { request_id: number };

type FriendListResponse = FriendResponse & { in_match?: boolean; match_turn?: number | null };

type OverviewResponse = {
	players_online: number;
	typical_wait_seconds: Record<MatchMode, number | null>;
};

type NotificationResponse = {
	id: number;
	kind: 'FRIEND_REQUEST' | 'FRIEND_ACCEPTED' | 'MATCH_CHALLENGE' | 'CHALLENGE_DECLINED';
	user: FriendResponse;
	is_read: boolean;
	challenge: {
		match_id: string;
		invite_code: string;
		time_control_seconds: number;
		mode: MatchMode;
	} | null;
};

function readMode(formData: FormData): MatchMode {
	const mode = String(formData.get('mode') ?? '') as MatchMode;
	return MATCH_MODES.includes(mode) ? mode : 'RANKED';
}

// The side panels are extras: if one can't load, the page still lets you play.
async function readJson<T>(res: Response): Promise<T | null> {
	let body: T | null = null;
	if (res.ok) {
		body = (await res.json()) as T;
	}
	return body;
}

export const load: PageServerLoad = async ({ fetch, locals }) => {
	const me = locals.user!;

	const [statsRes, loadoutRes, friendsRes, requestsRes, matchesRes, overviewRes, notificationsRes] =
		await Promise.all([
			serverAPIFetch(fetch, 'GET', `/users/${me.id}/stats`),
			serverAPIFetch(fetch, 'GET', '/users/me/loadout'),
			serverAPIFetch(fetch, 'GET', '/friends?page=1&size=5'),
			serverAPIFetch(fetch, 'GET', '/friends/requests?direction=incoming&page=1&size=3'),
			serverAPIFetch(fetch, 'GET', `/users/${me.id}/matches?status=FINISHED&page=1&size=4`),
			serverAPIFetch(fetch, 'GET', '/matchmaking/overview'),
			serverAPIFetch(fetch, 'GET', '/notifications?page=1&size=20')
		]);

	const stats = await readJson<StatsResponse>(statsRes);
	const loadout = await readJson<LoadoutResponse>(loadoutRes);
	const friends = await readJson<{ items: FriendListResponse[] }>(friendsRes);
	const requests = await readJson<{ items: PendingRequestResponse[]; total: number }>(requestsRes);
	const matches = await readJson<{ items: MatchResponse[] }>(matchesRes);
	const overview = await readJson<OverviewResponse>(overviewRes);
	const notifications = await readJson<{ items: NotificationResponse[] }>(notificationsRes);

	return {
		me: {
			username: me.username,
			avatarUrl: avatarSrc(me.avatar_url) ?? undefined,
			level: me.level,
			xpIntoLevel: me.xp_into_level,
			xpForNextLevel: me.xp_for_next_level
		},
		stats:
			stats === null
				? null
				: {
						elo: stats.rating_elo,
						streak: stats.win_streak,
						winRate:
							stats.matches_played > 0
								? Math.round((stats.wins / stats.matches_played) * 100)
								: null
					},
		loadout:
			loadout === null
				? null
				: {
						slots: loadout.max_slots,
						perks: loadout.equipped_perks.map((perk) => ({
							id: perk.id,
							name: perk.name,
							description: perk.description,
							rarity: perk.rarity.toLowerCase()
						}))
					},
		// online friends come first in /friends
		friends:
			friends === null
				? null
				: friends.items.map((friend) => ({
						...toFriend(friend),
						inMatch: friend.in_match ?? false,
						matchTurn: friend.match_turn ?? null
					})),
		requests:
			requests === null
				? null
				: {
						total: requests.total,
						items: requests.items.map((item) => ({
							...toFriend(item),
							requestId: item.request_id
						}))
					},
		lastDuels:
			matches === null
				? null
				: matches.items.map((m) => ({
						...toProfileMatch(m, me.id),
						seconds: m.time_control_seconds,
						bestWord: m.best_word ?? null,
						bestWordScore: m.best_word_score ?? null
					})),
		overview,
		// challenges still waiting for you; the lobby is joined with its code
		challenges:
			notifications === null
				? []
				: notifications.items
						.filter((n) => n.kind === 'MATCH_CHALLENGE' && !n.is_read && n.challenge !== null)
						.map((n) => ({
							notificationId: n.id,
							from: n.user.username,
							fromId: n.user.id,
							matchId: n.challenge!.match_id,
							inviteCode: n.challenge!.invite_code,
							seconds: n.challenge!.time_control_seconds,
							mode: n.challenge!.mode
						})),
		// your challenges that were turned down, until you dismiss them
		declined:
			notifications === null
				? []
				: notifications.items
						.filter((n) => n.kind === 'CHALLENGE_DECLINED' && !n.is_read)
						.map((n) => ({ notificationId: n.id, by: n.user.username }))
	};
};

export const actions: Actions = {
	queue: async ({ request, fetch }) => {
		const formData = await request.formData();
		const seconds = Number(formData.get('time_control_seconds') ?? 300);

		const res = await serverAPIFetch(fetch, 'POST', '/matchmaking/queue', {
			time_control_seconds: seconds,
			mode: readMode(formData)
		});

		if (!res.ok) {
			return fail(res.status, {
				error: await errorMessage(res, `Could not join queue (HTTP ${res.status}).`)
			});
		} else {
			const ticket = (await res.json()) as MatchmakingTicket;
			redirect(303, routeForTicket(ticket));
		}
	},

	private: async ({ request, fetch }) => {
		const formData = await request.formData();
		const seconds = Number(formData.get('time_control_seconds') ?? 300);

		// private duels never change Elo: with or without perks only
		const withPerks = formData.get('perks') !== null;

		const res = await serverAPIFetch(fetch, 'POST', '/matchmaking/matches/custom', {
			time_control_seconds: seconds,
			mode: withPerks ? 'CASUAL' : 'CASUAL_NO_PERKS'
		});

		if (!res.ok) {
			return fail(res.status, {
				error: await errorMessage(res, `Could not create private game (HTTP ${res.status}).`)
			});
		} else {
			redirect(303, '/play/friend');
		}
	},

	join: async ({ request, fetch }) => {
		const formData = await request.formData();
		const code = String(formData.get('invite_code') ?? '')
			.trim()
			.toUpperCase();

		const res = await serverAPIFetch(fetch, 'POST', '/matchmaking/matches/join', {
			invite_code: code
		});

		if (!res.ok) {
			return fail(res.status, {
				error:
					'Join code: ' + (await errorMessage(res, `Could not join game (HTTP ${res.status}).`))
			});
		} else {
			const match = (await res.json()) as { id: string; status: MatchStatus };
			redirect(303, routeForLobbyMatch(match));
		}
	},

	// also a rematch: private duels are casual, so a ranked mode becomes CASUAL
	challenge: async ({ request, fetch }) => {
		const formData = await request.formData();
		const mode = readMode(formData);

		const res = await serverAPIFetch(fetch, 'POST', '/matchmaking/challenges', {
			user_id: String(formData.get('user_id') ?? ''),
			time_control_seconds: Number(formData.get('time_control_seconds') ?? 300),
			mode: mode === 'RANKED' ? 'CASUAL' : mode
		});

		if (!res.ok) {
			return fail(res.status, {
				error: await errorMessage(res, `Could not send the challenge (HTTP ${res.status}).`)
			});
		} else {
			redirect(303, '/play/friend');
		}
	},

	// closes the challenger's lobby and tells them
	declineChallenge: async ({ request, fetch }) => {
		const formData = await request.formData();
		const matchId = String(formData.get('match_id') ?? '');

		const res = await serverAPIFetch(fetch, 'POST', `/matchmaking/challenges/${matchId}/decline`);

		if (!res.ok) {
			return fail(res.status, {
				error: await errorMessage(res, `Could not decline (HTTP ${res.status}).`)
			});
		} else {
			return { declined: true };
		}
	},

	dismissNotice: async ({ request, fetch }) => {
		const formData = await request.formData();
		const notificationId = Number(formData.get('notification_id'));

		if (!Number.isSafeInteger(notificationId) || notificationId <= 0) {
			return fail(400, { error: 'Invalid notice.' });
		} else {
			const res = await serverAPIFetch(fetch, 'POST', '/notifications/read', {
				up_to: notificationId
			});

			if (!res.ok) {
				return fail(res.status, {
					error: await errorMessage(res, `Could not dismiss (HTTP ${res.status}).`)
				});
			} else {
				return { dismissed: true };
			}
		}
	},

	acceptRequest: async ({ request, fetch }) => {
		const formData = await request.formData();
		const requestId = Number(formData.get('request_id'));

		if (!Number.isSafeInteger(requestId) || requestId <= 0) {
			return fail(400, { error: 'Invalid friend request.' });
		} else {
			const res = await serverAPIFetch(fetch, 'PATCH', `/friends/requests/${requestId}`, {
				action: 'ACCEPTED'
			});

			if (!res.ok) {
				return fail(res.status, {
					error: await errorMessage(res, `Could not accept the request (HTTP ${res.status}).`)
				});
			} else {
				return { accepted: true };
			}
		}
	}
};
