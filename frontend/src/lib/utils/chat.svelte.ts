import { getContext, setContext } from 'svelte';
import { PUBLIC_BACKEND_URL } from '$app/env/public';
import type { ChatEvent, ChatPayload } from '#lib/types/chat.ts';

type ChatStatus = 'disconnected' | 'connecting' | 'connected' | 'reconnecting';

class ChatConnection {
	status = $state<ChatStatus>('disconnected');

	#socket?: WebSocket;
	#retry?: ReturnType<typeof setTimeout>;
	#attempts = 0;
	#listeners = new Set<(event: ChatEvent) => void>();

	connect() {
		this.disconnect();
		this.#open();
	}

	#open() {
		this.status = 'connecting';

		const url = new URL('/ws/chat', PUBLIC_BACKEND_URL);
		url.protocol = url.protocol === 'https:' ? 'wss:' : 'ws:';

		const socket = new WebSocket(url);
		this.#socket = socket;

		socket.onopen = () => {
			if (this.#socket !== socket) return;

			this.#attempts = 0;
			this.status = 'connected';
		};

		socket.onmessage = ({ data }) => {
			if (this.#socket !== socket) return;

			let event: ChatEvent;

			try {
				event = JSON.parse(data) as ChatEvent;
			} catch {
				return;
			}

			if (!event || typeof event.type !== 'string') return;

			for (const listener of this.#listeners) {
				listener(event);
			}
		};

		socket.onclose = ({ code }) => {
			if (this.#socket !== socket) return;

			this.#socket = undefined;

			if (code === 1000 || code === 1008 || code === 4401 || this.#attempts >= 5) {
				this.status = 'disconnected';
				return;
			}

			this.#attempts++;
			this.status = 'reconnecting';

			this.#retry = setTimeout(() => {
				this.#retry = undefined;
				this.#open();
			}, 3000);
		};
	}

	disconnect() {
		clearTimeout(this.#retry);
		this.#retry = undefined;

		const socket = this.#socket;
		this.#socket = undefined;
		socket?.close();

		this.#attempts = 0;
		this.status = 'disconnected';
	}

	send(payload: ChatPayload): boolean {
		if (this.#socket?.readyState !== WebSocket.OPEN) return false;

		this.#socket.send(JSON.stringify(payload));
		return true;
	}

	subscribe(listener: (event: ChatEvent) => void) {
		this.#listeners.add(listener);

		return () => {
			this.#listeners.delete(listener);
		};
	}
}

const KEY = Symbol('chat');

export const setChat = () => setContext(KEY, new ChatConnection());
export const getChat = () => getContext<ChatConnection>(KEY);
