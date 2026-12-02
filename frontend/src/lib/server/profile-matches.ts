import type { Match } from '#lib/types/profile.ts';
import { formatDate } from '#lib/server/format.ts';

export type MatchResponse = {
	id: string;
	player1_id: string;
	player2_id: string | null;
	player1_username: string;
	player2_username: string | null;
	winner_id: string | null;
	player1_elo_before: number | null;
	player1_elo_after: number | null;
	player2_elo_before: number | null;
	player2_elo_after: number | null;
	time_control_seconds: number;
	mode?: 'RANKED' | 'CASUAL' | 'CASUAL_NO_PERKS';
	best_word?: string | null; // this player's highest-scoring word in the match
	best_word_score?: number | null;
	total_turns: number | null;
	ended_at: string | null;
};

export function toProfileMatch(match: MatchResponse, userId: string): Match {
	// Determine whether the current user is Player 1 or Player 2 to pick their Elo values and calculate the net change
	const isPlayer1 = match.player1_id === userId;

	const before = isPlayer1 ? match.player1_elo_before : match.player2_elo_before;
	const after = isPlayer1 ? match.player1_elo_after : match.player2_elo_after;

	const opponentElo = isPlayer1 ? match.player2_elo_before : match.player1_elo_before;

	const seconds = match.time_control_seconds;

	return {
		id: match.id,
		opponent: isPlayer1 ? (match.player2_username ?? 'Unknown opponent') : match.player1_username,
		opponentId: isPlayer1 ? match.player2_id : match.player1_id,
		opponentElo,
		result: match.winner_id === null ? 'draw' : match.winner_id === userId ? 'win' : 'loss',
		eloChange: before === null || after === null ? null : after - before,
		mode: seconds % 60 === 0 ? `${seconds / 60} min` : `${seconds} sec`,
		matchMode: match.mode,
		seconds,
		bestWord: match.best_word ?? null,
		bestWordScore: match.best_word_score ?? null,
		turns: match.total_turns,
		date: match.ended_at ? formatDate(match.ended_at) : 'Date unavailable'
	};
}
