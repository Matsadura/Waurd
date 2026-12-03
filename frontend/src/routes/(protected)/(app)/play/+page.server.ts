import { error, fail, redirect } from '@sveltejs/kit';
import { errorMessage, serverAPIFetch } from '#lib/server/api.ts';
import { avatarSrc } from '#lib/server/format.ts';
import {
	toChallenges,
	toDeclined,
	toFriendRequest,
	toLoadout,
	toOverview,
	toPlayFriend,
	toPlayStats,
	type FriendListResponse,
	type LoadoutResponse,
	type NotificationResponse,
	type OverviewResponse,
	type PendingRequestResponse,
	type StatsResponse
} from '#lib/server/play.ts';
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

export const load: PageServerLoad = async ({ fetch, locals, depends }) => {
	// reloaded by the root layout when a challenge, friend request or presence change arrives
	depends('app:social');

	if (!locals.user) {
		redirect(303, '/login');
	}

	const me = locals.user;
	let responses: Response[];

	try {
		responses = await Promise.all([
			serverAPIFetch(fetch, 'GET', `/users/${me.id}/stats`),
			serverAPIFetch(fetch, 'GET', '/users/me/loadout'),
			serverAPIFetch(fetch, 'GET', '/friends?page=1&size=5'),
			serverAPIFetch(fetch, 'GET', '/friends/requests?direction=incoming&page=1&size=3'),
			serverAPIFetch(fetch, 'GET', `/users/${me.id}/matches?status=FINISHED&page=1&size=4`),
			serverAPIFetch(fetch, 'GET', '/matchmaking/overview'),
			serverAPIFetch(
				fetch,
				'GET',
				'/notifications?kind=MATCH_CHALLENGE&kind=CHALLENGE_DECLINED&page=1&size=20'
			)
		]);
	} catch {
		error(502, 'Cannot connect to the backend.');
	}

	const [statsRes, loadoutRes, friendsRes, requestsRes, matchesRes, overviewRes, notificationsRes] =
		responses;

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
		stats: stats === null ? null : toPlayStats(stats),
		loadout: loadout === null ? null : toLoadout(loadout),
		// online friends come first in /friends
		friends: friends === null ? null : friends.items.map(toPlayFriend),
		requests:
			requests === null
				? null
				: { total: requests.total, items: requests.items.map(toFriendRequest) },
		lastDuels: matches === null ? null : matches.items.map((match) => toProfileMatch(match, me.id)),
		overview: overview === null ? null : toOverview(overview),
		challenges: notifications === null ? [] : toChallenges(notifications.items),
		declined: notifications === null ? [] : toDeclined(notifications.items)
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
		const mode = readMode(formData);

		const res = await serverAPIFetch(fetch, 'POST', '/matchmaking/matches/custom', {
			time_control_seconds: seconds,
			mode: mode === 'RANKED' ? 'CASUAL' : mode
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
