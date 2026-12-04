export type MatchmakingTicket = {
	ticket_id: string;
	status: 'QUEUED' | 'CLAIMING' | 'FOUND' | 'WAITING' | 'MATCHED' | 'ACTIVE';
	time_control_seconds: number;
	mode: MatchMode;
	queued_at: string;
	matched_match_id: string | null;
	// FOUND only: both players must accept before this time
	ready_deadline?: string | null;
	you_accepted?: boolean | null;
	opponent_accepted?: boolean | null;
};

// The backend drops a queue ticket after this long without a match
export const QUEUE_TICKET_SECONDS = 600;

// Both players must accept a found match within this many seconds
export const READY_CHECK_SECONDS = 10;

export const MODE_NAMES: Record<MatchMode, string> = {
	RANKED: 'Ranked',
	CASUAL: 'Casual',
	CASUAL_NO_PERKS: 'No perks'
};

export type MatchStatus = 'WAITING' | 'ACTIVE' | 'FINISHED' | 'ABANDONED';

// RANKED: perks and Elo. CASUAL: perks, no Elo. CASUAL_NO_PERKS: no perks, no Elo,
// every glyph deals damage. Private duels are always casual.
export type MatchMode = 'RANKED' | 'CASUAL' | 'CASUAL_NO_PERKS';
export const MATCH_MODES: MatchMode[] = ['RANKED', 'CASUAL', 'CASUAL_NO_PERKS'];

// Where the player belongs based on their matchmaking ticket:
//   null               -> idle (pick a mode)             -> /play
//   QUEUED / CLAIMING  -> searching for random opponent  -> /play/online
//   FOUND              -> match found, accept or decline -> /play/online
//   WAITING            -> hosting a private invite lobby -> /play/friend
//   MATCHED / ACTIVE   -> live battle                    -> /battle/:id
export function routeForTicket(ticket: MatchmakingTicket | null): string {
	let route = '/play';

	if (ticket !== null) {
		if (ticket.status === 'QUEUED' || ticket.status === 'CLAIMING' || ticket.status === 'FOUND') {
			route = '/play/online';
		} else if (ticket.status === 'WAITING') {
			route = '/play/friend';
		} else if (
			(ticket.status === 'MATCHED' || ticket.status === 'ACTIVE') &&
			ticket.matched_match_id
		) {
			route = `/battle/${ticket.matched_match_id}`;
		}
	}

	return route;
}

// Where the player belongs based on a private lobby match's status:
//   WAITING -> still waiting for a friend -> /play/friend
//   ACTIVE  -> friend joined, battle live -> /battle/:id
//   other   -> cancelled / finished       -> /play
export function routeForLobbyMatch(match: { id: string; status: MatchStatus }): string {
	let route = '/play';

	if (match.status === 'WAITING') {
		route = '/play/friend';
	} else if (match.status === 'ACTIVE') {
		route = `/battle/${match.id}`;
	}

	return route;
}
