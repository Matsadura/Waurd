<script lang="ts">
	import { goto } from '$app/navigation';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import { enhance, type SubmitFunction } from '$app/forms';
	import Spinner from '#lib/components/ui/Spinner.svelte';
	import { APIFetch } from '#lib/utils/APIFetch.js';
	import {
		MODE_NAMES,
		QUEUE_TICKET_SECONDS,
		routeForTicket,
		type MatchmakingTicket
	} from '#lib/utils/matchmaking.ts';

	let { data, form } = $props();
	let pollError = $state('');

	// seconds since joining the queue, from the ticket so a reload keeps counting
	const queuedAt = $derived(new Date(data.ticket.queued_at).getTime());
	let now = $state(Date.now());
	const waited = $derived(Math.max(0, Math.floor((now - queuedAt) / 1000)));

	$effect(() => {
		const tick = setInterval(() => (now = Date.now()), 1000);
		return () => clearInterval(tick);
	});

	$effect(() => {
		let cancelled = false;

		async function poll() {
			try {
				const res = await APIFetch('GET', '/matchmaking/status');

				if (!cancelled) {
					if (res.status === 404) {
						// the ticket is gone: it ran out, or the queue was left elsewhere
						const expired = (Date.now() - queuedAt) / 1000 >= QUEUE_TICKET_SECONDS - 15;
						await goto(expired ? '/play?search=expired' : '/play');
					} else if (res.status === 401) {
						// signed out (or the session expired) while waiting
						await goto('/login');
					} else if (!res.ok) {
						pollError = `Connection issue (HTTP ${res.status})`;
					} else {
						pollError = '';
						const ticket = (await res.json()) as MatchmakingTicket;
						const target = routeForTicket(ticket);

						if (target !== '/play/online') {
							await goto(target);
						}
					}
				}
			} catch {
				if (!cancelled) {
					pollError = 'Cannot reach the server. Retrying...';
				}
			}
		}

		const interval = setInterval(poll, 2000);
		return () => {
			cancelled = true;
			clearInterval(interval);
		};
	});

	let leaving = $state(false);
	function submit(): SubmitFunction {
		return () => {
			leaving = true;
			return async ({ update }) => {
				await update();
				// still here only when leaving failed: let them try again
				leaving = false;
			};
		};
	}

	function clock(seconds: number): string {
		return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, '0')}`;
	}

	function about(seconds: number): string {
		return seconds < 60
			? `${Math.max(5, Math.round(seconds / 5) * 5)} seconds`
			: `${Math.round(seconds / 60)} min`;
	}
</script>

<svelte:head>
	<title>Searching for an opponent · Waurd</title>
</svelte:head>

<div class="mx-auto w-full max-w-md px-3 py-10 font-body text-bone sm:px-4">
	<Frame class="fade-in text-center">
		<h1 class="font-display text-3xl">Searching for an opponent</h1>
		<p class="mt-3 text-lg">
			<span class="text-primary-light">{MODE_NAMES[data.ticket.mode]}</span>
			&middot; {Math.floor(data.ticket.time_control_seconds / 60)} min
		</p>

		<Spinner disabled={leaving} size="lg" class="mt-6 border-primary-light" />

		<p class="mt-4 text-lg tabular-nums" role="timer">Waiting {clock(waited)}</p>
		{#if data.typicalWait !== null}
			<p class="text-ash">
				{MODE_NAMES[data.ticket.mode]} duels usually start in about {about(data.typicalWait)}.
			</p>
		{/if}
		{#if data.ticket.mode === 'RANKED' && waited >= 20}
			<p class="mt-2 text-ash italic">
				The longer you wait, the wider the range of Elo you can be matched with.
			</p>
		{/if}

		{#if form?.error}
			<Notice variant="danger" class="mt-4 text-left">{form.error}</Notice>
		{:else if pollError}
			<Notice variant="warning" class="mt-4 text-left">{pollError}</Notice>
		{/if}

		<Divider class="my-6" />

		<form method="POST" use:enhance={submit()}>
			<input type="hidden" name="time_control_seconds" value={data.ticket.time_control_seconds} />
			<Button variant="danger" loading={leaving} outline type="submit" class="w-full">
				Leave Queue
			</Button>
		</form>
	</Frame>
</div>
