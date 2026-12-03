export type MatchmakingTicket = {
    ticket_id: string;
    status: 'QUEUED' | 'CLAIMING' | 'WAITING' | 'MATCHED' | 'ACTIVE';
    time_control_seconds: number;
    matched_match_id: string | null;
};


export type MatchStatus = 'WAITING' | 'ACTIVE' | 'FINISHED' | 'ABANDONED';

// RANKED: perks and Elo. CASUAL: perks, no Elo. CASUAL_NO_PERKS: no perks, no Elo,
// every glyph deals damage. Private duels are always casual.
export type MatchMode = 'RANKED' | 'CASUAL' | 'CASUAL_NO_PERKS';
export const MATCH_MODES: MatchMode[] = ['RANKED', 'CASUAL', 'CASUAL_NO_PERKS'];

// Where the player belongs based on their matchmaking ticket:
//   null               -> idle (pick a mode)             -> /play
//   QUEUED / CLAIMING  -> searching for random opponent  -> /play/online
//   WAITING            -> hosting a private invite lobby -> /play/friend
//   MATCHED / ACTIVE   -> live battle                    -> /battle/:id
export function routeForTicket(ticket: MatchmakingTicket | null): string {
    let route = '/play';

    if (ticket !== null) {
        if (ticket.status === 'QUEUED' || ticket.status === 'CLAIMING') {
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
