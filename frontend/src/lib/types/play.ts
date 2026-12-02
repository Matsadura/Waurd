// Shapes of the data shown on the play page. They follow the backend schemas
// (UserStatsResponse, LoadoutResponse, FriendListItem, NotificationResponse,
// MatchmakingOverviewResponse), in camelCase.

import type { Friend } from '#lib/types/profile.ts';
import type { MatchMode } from '#lib/utils/matchmaking.ts';

export type PlayStats = {
	elo: number;
	streak: number;
	winRate: number | null; // null before the first duel
};

export type LoadoutPerk = {
	id: string;
	name: string;
	description: string;
	rarity: string; // lowercase, like "rare"
};

export type Loadout = {
	slots: number;
	perks: LoadoutPerk[];
};

export type PlayFriend = Friend & {
	inMatch: boolean;
	matchTurn: number | null; // only while the game runs on this server
};

export type FriendRequestItem = Friend & {
	requestId: number;
};

// A private duel someone opened for you; accept it by joining with the code
export type Challenge = {
	notificationId: number;
	from: string;
	fromId: string;
	matchId: string;
	inviteCode: string;
	seconds: number;
	mode: MatchMode;
};

// One of your challenges that was turned down
export type DeclinedChallenge = {
	notificationId: number;
	by: string;
};

export type Overview = {
	playersOnline: number;
	typicalWaitSeconds: Record<MatchMode, number | null>;
};
