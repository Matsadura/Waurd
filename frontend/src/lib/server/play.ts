import { toFriend, type FriendResponse } from '#lib/server/profile-friends.ts';
import type {
	Challenge,
	DeclinedChallenge,
	FriendRequestItem,
	Loadout,
	Overview,
	PlayFriend,
	PlayStats
} from '#lib/types/play.ts';
import type { MatchMode } from '#lib/utils/matchmaking.ts';

export type StatsResponse = {
	matches_played: number;
	wins: number;
	rating_elo: number;
	win_streak: number;
};

export type LoadoutResponse = {
	max_slots: number;
	equipped_perks: { id: string; name: string; description: string; rarity: string }[];
};

export type FriendListResponse = FriendResponse & {
	in_match?: boolean;
	match_turn?: number | null;
};

export type PendingRequestResponse = FriendResponse & { request_id: number };

export type OverviewResponse = {
	players_online: number;
	typical_wait_seconds: Record<MatchMode, number | null>;
};

export type NotificationResponse = {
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

export function toPlayStats(stats: StatsResponse): PlayStats {
	return {
		elo: stats.rating_elo,
		streak: stats.win_streak,
		winRate: stats.matches_played > 0 ? Math.round((stats.wins / stats.matches_played) * 100) : null
	};
}

export function toLoadout(loadout: LoadoutResponse): Loadout {
	return {
		slots: loadout.max_slots,
		perks: loadout.equipped_perks.map((perk) => ({
			id: perk.id,
			name: perk.name,
			description: perk.description,
			rarity: perk.rarity.toLowerCase()
		}))
	};
}

export function toPlayFriend(friend: FriendListResponse): PlayFriend {
	return {
		...toFriend(friend),
		inMatch: friend.in_match ?? false,
		matchTurn: friend.match_turn ?? null
	};
}

export function toFriendRequest(request: PendingRequestResponse): FriendRequestItem {
	return {
		...toFriend(request),
		requestId: request.request_id
	};
}

export function toOverview(overview: OverviewResponse): Overview {
	return {
		playersOnline: overview.players_online,
		typicalWaitSeconds: overview.typical_wait_seconds
	};
}

// Challenges still waiting for you: the backend lists them only while the lobby waits,
// so a challenge marked read (by dismissing a newer notice) is still shown
export function toChallenges(notifications: NotificationResponse[]): Challenge[] {
	const challenges: Challenge[] = [];

	for (const n of notifications) {
		if (n.kind === 'MATCH_CHALLENGE' && n.challenge !== null) {
			challenges.push({
				notificationId: n.id,
				from: n.user.username,
				fromId: n.user.id,
				matchId: n.challenge.match_id,
				inviteCode: n.challenge.invite_code,
				seconds: n.challenge.time_control_seconds,
				mode: n.challenge.mode
			});
		}
	}

	return challenges;
}

// Your challenges that were turned down, until you dismiss them
export function toDeclined(notifications: NotificationResponse[]): DeclinedChallenge[] {
	return notifications
		.filter((n) => n.kind === 'CHALLENGE_DECLINED' && !n.is_read)
		.map((n) => ({ notificationId: n.id, by: n.user.username }));
}
