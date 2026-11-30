<script lang="ts">
	import { tick } from 'svelte';
	import { getChat } from '#lib/utils/chat.svelte.ts';
	import { APIFetch } from '#lib/utils/APIFetch.ts';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import type { ChatMessage, ChatEvent } from '#lib/types/chat.ts';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	const chat = getChat();
	const HISTORY_SIZE = 50;
	const MAX_LENGTH = 500;

	let messages = $state<ChatMessage[]>([]);
	let draft = $state('');
	let loading = $state(false);
	let historyError = $state('');
	let sendError = $state('');
	let historyAttempt = $state(0);

	let messageList = $state<HTMLUListElement>();

	function applyEvent(current: ChatMessage[], event: ChatEvent): ChatMessage[] {
		if (event.type === 'CHAT_DELETED' && event.channel === 'GLOBAL') {
			return current.filter((message) => message.id !== event.id);
		}

		if (event.type !== 'CHAT_MESSAGE' || event.channel !== 'GLOBAL') {
			return current;
		}

		return [...current.filter((message) => message.id !== event.id), event]
			.sort((a, b) => a.id - b.id)
			.slice(-HISTORY_SIZE);
	}

	function formatTime(value: string): string {
		return new Date(value).toLocaleTimeString([], {
			hour: '2-digit',
			minute: '2-digit'
		});
	}

	function sendMessage(event: SubmitEvent) {
		event.preventDefault();

		const text = draft.trim();
		sendError = '';

		if (!text) return;

		if (text.length > MAX_LENGTH) {
			sendError = `Messages are at most ${MAX_LENGTH} characters.`;
			return;
		}

		if (!chat.send({ type: 'GLOBAL', text })) {
			sendError = 'Chat is disconnected. Please try again.';
			return;
		}

		draft = '';
	}

	$effect(() => {
		void historyAttempt;

		if (chat.status !== 'connected') {
			loading = false;
			return;
		}

		let active = true;
		let buffered: ChatEvent[] | null = [];

		const unsubscribe = chat.subscribe((event) => {
			if (event.type === 'CHAT_REJECTED') {
				sendError = event.reason;
				return;
			}

			if (event.type !== 'CHAT_MESSAGE' && event.type !== 'CHAT_DELETED') {
				return;
			}

			if (event.channel !== 'GLOBAL') return;

			buffered?.push(event);
			messages = applyEvent(messages, event);
		});

		async function loadHistory() {
			loading = true;
			historyError = '';

			try {
				const response = await APIFetch('GET', `/chat/global?page=1&size=${HISTORY_SIZE}`);

				if (!response.ok) {
					throw new Error('Could not retrieve messages.');
				}

				const history: { items: ChatMessage[] } = await response.json();

				if (!active) return;

				const initial = history.items.sort((a, b) => a.id - b.id);

				messages = (buffered ?? []).reduce(applyEvent, initial);
			} catch {
				if (active) {
					historyError = 'Could not load chat history.';
				}
			} finally {
				if (active) {
					loading = false;
					buffered = null;
				}
			}
		}

		void loadHistory();

		return () => {
			active = false;
			unsubscribe();
		};
	});

	$effect.pre(() => {
		void messages;

		const list = messageList;

		if (!list) return;

		const nearBottom = list.scrollHeight - list.scrollTop - list.clientHeight < 80;

		if (nearBottom) {
			void tick().then(() => {
				list.scrollTop = list.scrollHeight;
			});
		}
	});
</script>

<svelte:head>
	<title>The Tavern · Waurd</title>
</svelte:head>

<Frame class="mx-auto mt-4 max-w-5xl">
	<header>
		<h1 class="font-display text-3xl sm:text-4xl">The Tavern</h1>

		<p class="mt-1 font-body text-lg text-ash italic">
			Gather, converse, and meet fellow duelists.
		</p>
	</header>

	<Divider class="my-5" />

	<section aria-labelledby="global-chat" class="min-w-0">
		<div class="flex flex-wrap items-center justify-between gap-3">
			<div>
				<h2 id="global-chat" class="font-display text-2xl">Global Chat</h2>

				<p class="text-base text-ash">Open to all travelers</p>
			</div>

			<div class="flex items-center gap-2 text-sm" role="status">
				{#if chat.status === 'connected'}
					<span class="size-2 rounded-full bg-success-light"></span>
					<span class="text-success-light">Connected</span>
				{:else if chat.status === 'disconnected'}
					<span class="size-2 rounded-full bg-danger-light"></span>
					<span class="text-danger-light">Disconnected</span>

					<Button size="sm" outline onclick={() => chat.connect()}>Reconnect</Button>
				{:else}
					<span class="size-2 rounded-full bg-warning-light"></span>
					<span class="text-warning-light">
						{chat.status === 'connecting' ? 'Connecting...' : 'Reconnecting...'}
					</span>
				{/if}
			</div>
		</div>

		{#if historyError}
			<div class="mt-4">
				<Notice>{historyError}</Notice>

				<Button
					class="mt-2"
					size="sm"
					outline
					disabled={chat.status !== 'connected'}
					onclick={() => historyAttempt++}
				>
					Try again
				</Button>
			</div>
		{/if}

		<ul
			bind:this={messageList}
			aria-label="Global chat messages"
			class="mt-4 flex h-[50dvh] min-h-64 flex-col gap-4 overflow-y-auto
				border border-bronze/30 bg-ink-950/60 p-3 sm:h-[55dvh] sm:p-5"
		>
			{#if loading && !messages.length}
				<li class="py-8 text-center text-ash">Loading messages...</li>
			{:else if !messages.length && !historyError}
				<li class="py-8 text-center text-ash">
					{chat.status === 'connected'
						? 'The Tavern is quiet. Be the first to speak.'
						: 'Waiting for a connection...'}
				</li>
			{/if}

			{#each messages as message (message.id)}
				<li class="min-w-0">
					<div class="flex flex-wrap items-center gap-x-3">
						<a
							href={`/players/${message.sender_id}`}
							class="text-lg hover:underline"
							class:text-success-light={message.sender_id === data.user?.id}
							class:text-warning-light={message.sender_id !== data.user?.id}
						>
							{message.sender_username}
						</a>

						<time datetime={message.created_at} class="text-sm text-ash">
							{formatTime(message.created_at)}
						</time>
					</div>

					<p class="font-body text-lg wrap-break-word whitespace-pre-wrap text-bone">
						{message.text}
					</p>
				</li>
			{/each}
		</ul>

		{#if sendError}
			<Notice class="mt-3">{sendError}</Notice>
		{/if}

		<form class="mt-4 flex items-center gap-2 sm:gap-3" onsubmit={sendMessage}>
			<input
				type="text"
				class="field min-w-0 flex-1"
				placeholder="Write your message..."
				aria-label="Chat message"
				maxlength={MAX_LENGTH}
				autocomplete="off"
				bind:value={draft}
			/>

			<Button type="submit" disabled={chat.status !== 'connected'}>Send</Button>
		</form>

		<div class="mt-2 flex flex-wrap justify-between gap-2 text-sm text-ash">
			<p>Keep the Tavern welcoming to everyone.</p>
			<span>{draft.length}/{MAX_LENGTH}</span>
		</div>
	</section>
</Frame>
