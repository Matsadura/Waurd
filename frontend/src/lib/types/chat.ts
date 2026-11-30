export type ChatChannel = 'GLOBAL' | 'DIRECT' | 'MATCH';

export type ChatMessage = {
	id: number;
	channel: ChatChannel;
	sender_id: string;
	sender_username: string;
	receiver_id: string | null;
	match_id: string | null;
	text: string;
	created_at: string;
};

export type ChatPayload =
	| { type: 'GLOBAL'; text: string }
	| { type: 'DIRECT'; to: string; text: string }
	| { type: 'MATCH'; match_id: string; text: string };

export type ChatEvent =
	| ({ type: 'CHAT_MESSAGE' } & ChatMessage)
	| {
			type: 'CHAT_REJECTED';
			reason: string;
	  }
	| {
			type: 'CHAT_DELETED';
			id: number;
			channel: ChatChannel;
	  }
	| {
			type: 'PRESENCE_UPDATE';
			user_id: string;
			is_online: boolean;
			last_seen_at: string | null;
	  }
	| {
			type: 'SOCIAL_NOTIFICATION';
			notification_id: number;
			kind: 'FRIEND_REQUEST' | 'FRIEND_ACCEPTED';
			request_id: number;
			user: {
				id: string;
				username: string;
				avatar_url: string | null;
			};
	  };
