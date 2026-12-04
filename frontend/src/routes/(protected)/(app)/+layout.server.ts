import { api } from '#lib/server/api.ts';
import type { NotificationResponse } from '#lib/server/play.ts';
import type { NavNotification, NotificationSummary } from '#lib/types/notification.ts';
import type { LayoutServerLoad } from './$types';

function toNavNotification(n: NotificationResponse): NavNotification {
	const who = n.user.username;
	const lines: Record<NotificationResponse['kind'], [string, string]> = {
		FRIEND_REQUEST: [`${who} sent you a friend request`, '/profile/friends/requests?tab=received'],
		FRIEND_ACCEPTED: [`${who} accepted your friend request`, `/players/${n.user.id}`],
		MATCH_CHALLENGE: [`${who} challenged you to a duel`, '/play'],
		CHALLENGE_DECLINED: [`${who} declined your challenge`, '/play']
	};
	const [text, href] = lines[n.kind];
	return { id: n.id, text, href, unread: !n.is_read };
}

// The bell still works without them, so a failed fetch only leaves it empty
async function loadNotifications(fetch: typeof globalThis.fetch): Promise<NotificationSummary> {
	try {
		const response = await fetch(api('/notifications?page=1&size=8'));
		if (response.ok) {
			const page: { items: NotificationResponse[]; unread: number } = await response.json();
			return { items: page.items.map(toNavNotification), unread: page.unread };
		}
	} catch {
		// fall through to the empty menu
	}
	return { items: [], unread: 0 };
}

// Only the pages with the navbar load these: the duel page must not rerun on every notification
export const load: LayoutServerLoad = async ({ fetch, depends }) => {
	// the chat socket invalidates this when a notification arrives
	depends('app:social');

	return { notifications: await loadNotifications(fetch) };
};
