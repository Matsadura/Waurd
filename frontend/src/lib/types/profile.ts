// Shapes of the data shown on the profile pages. They follow the backend schemas
// (MatchResponse, FriendUserResponse, UserAchievementResponse, PerkResponse), in camelCase.

export type MatchResult = 'win' | 'loss' | 'draw'; // TODO: Confirm whether draws will be supported by the game.

export type Match = {
	id: string | number;
	opponent: string;
	opponentId: string | null;
	opponentElo: number | null;
	result: MatchResult;
	eloChange: number | null;
	mode: string;
	matchMode?: 'RANKED' | 'CASUAL' | 'CASUAL_NO_PERKS'; // missing before match modes existed
	seconds?: number; // the clock, for a rematch on the same one
	bestWord?: string | null; // your highest-scoring word in that duel
	bestWordScore?: number | null;
	turns: number | null;
	date: string;
};

export type Friend = {
	id: string;
	username: string;
	avatarUrl?: string;
	online: boolean;
	lastSeen?: string; // already formatted, like "2 hours ago"
};

export type FriendshipStatus = 'NONE' | 'FRIENDS' | 'REQUEST_SENT' | 'REQUEST_RECEIVED';

export type Achievement = {
	id: string;
	name: string;
	description: string;
	iconUrl?: string;
	xpReward: number;
	progress: number;
	target: number;
	completed: boolean;
	unlockedAt?: string; // set once completed
	rewardPerk?: string; // name of the perk it unlocks
};

export type Rarity = 'common' | 'uncommon' | 'rare' | 'legendary';

export type Perk = {
	id: string;
	name: string;
	description: string;
	quote?: string;
	rarity: Rarity;
	target: 'Damage' | 'Heal or defense' | 'Any';
	durability?: number; // missing means it never breaks
	owned: boolean;
};
