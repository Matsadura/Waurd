<script lang="ts">
	import { dev } from '$app/env';
	import { goto } from '$app/navigation';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Meter from '#lib/components/ui/Meter.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import { enhance, type SubmitFunction } from '$app/forms';
	import Spinner from '#lib/components/ui/Spinner.svelte';
	import { APIFetch } from '#lib/utils/APIFetch.js';
	import {
		MODE_NAMES,
		QUEUE_TICKET_SECONDS,
		READY_CHECK_SECONDS,
		routeForTicket,
		type MatchmakingTicket
	} from '#lib/utils/matchmaking.ts';

	let { data, form } = $props();
	let pollError = $state('');
	// the poll updates the ticket; a form action's reload resets it to the server's
	let ticket = $derived<MatchmakingTicket>(data.ticket);
	const found = $derived(ticket.status === 'FOUND');
	// set when a found match fell through and the queue picked up again
	let backInQueue = $state(false);

	// seconds since joining the queue, from the ticket so a reload keeps counting
	const queuedAt = $derived(new Date(ticket.queued_at).getTime());
	let now = $state(Date.now());
	const waited = $derived(Math.max(0, Math.floor((now - queuedAt) / 1000)));
	const secondsLeft = $derived(
		ticket.ready_deadline
			? Math.max(0, Math.ceil((new Date(ticket.ready_deadline).getTime() - now) / 1000))
			: 0
	);

	$effect(() => {
		const tick = setInterval(() => (now = Date.now()), 250);
		return () => clearInterval(tick);
	});

	$effect(() => {
		let cancelled = false;
		let timer: ReturnType<typeof setTimeout>;

		async function poll() {
			try {
				const res = await APIFetch('GET', '/matchmaking/status');

				if (!cancelled) {
					if (res.status === 404) {
						// the ticket is gone: it ran out, the match was missed, or the
						// queue was left elsewhere
						const expired = (Date.now() - queuedAt) / 1000 >= QUEUE_TICKET_SECONDS - 15;
						const reason = found ? '?search=missed' : expired ? '?search=expired' : '';
						await goto(`/play${reason}`);
					} else if (res.status === 401) {
						// signed out (or the session expired) while waiting
						await goto('/login');
					} else if (!res.ok) {
						pollError = `Connection issue (HTTP ${res.status})`;
					} else {
						pollError = '';
						const next = (await res.json()) as MatchmakingTicket;
						if (found && next.status === 'QUEUED') {
							backInQueue = true;
						} else if (next.status === 'FOUND') {
							backInQueue = false;
						}
						ticket = next;
						const target = routeForTicket(next);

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

			// a found match is short: check every second until it starts or ends
			if (!cancelled) {
				timer = setTimeout(poll, found ? 1000 : 2000);
			}
		}

		timer = setTimeout(poll, found ? 1000 : 2000);
		return () => {
			cancelled = true;
			clearTimeout(timer);
		};
	});

	// NOTE(Ali): This will prevents the annoying accept business from happening in dev
	if (dev) {
		async function autoAccept() {
			try {
				const res = await APIFetch('POST', '/matchmaking/ready/accept');
				if (res.ok) {
					ticket = (await res.json()) as MatchmakingTicket;
				} else if (res.status !== 404) {
					pollError = `Could not accept match (HTTP ${res.status})`;
				}
			} catch {
				pollError = 'Cannot reach the server. Retrying...';
			}
		}

		$effect(() => {
			if (found && !ticket.you_accepted) {
				autoAccept();
			}
		});
	}

	let pending = $state<string | null>(null);
	function submit(key: string): SubmitFunction {
		return () => {
			pending = key;
			return async ({ update }) => {
				await update();
				// still here only when it failed (or after an accept): let them act again
				pending = null;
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
	<title>{found ? 'Match found!' : 'Searching for an opponent'} · Waurd</title>
</svelte:head>

<div class="mx-auto w-full max-w-md px-3 py-10 font-body text-bone sm:px-4">
	<Frame class="fade-in text-center">
		{#if found}
			<h1 class="font-display text-3xl text-warning-light">Match found</h1>
			<p class="mt-3 text-lg">
				<span class="text-primary-light">{MODE_NAMES[ticket.mode]}</span>
				&middot; {Math.floor(ticket.time_control_seconds / 60)} min
			</p>

			<p class="mt-5 text-lg tabular-nums" role="timer">
				{secondsLeft}
				{secondsLeft === 1 ? 'second' : 'seconds'} to accept
			</p>
			<Meter
				value={secondsLeft}
				max={READY_CHECK_SECONDS}
				label="Time left to accept"
				class="mt-2"
			/>

			{#if ticket.you_accepted}
				<p class="mt-5 text-lg" aria-live="polite">
					{ticket.opponent_accepted
						? 'Both accepted. Starting the duel...'
						: 'You accepted. Waiting for your opponent...'}
				</p>
			{:else}
				<p class="mt-5 text-ash" aria-live="polite">
					{ticket.opponent_accepted ? 'Your opponent accepted.' : 'Your opponent is deciding.'}
				</p>
				<div class="mt-4 grid grid-cols-2 gap-3">
					<form method="POST" action="?/decline" use:enhance={submit('decline')}>
						<Button
							variant="danger"
							outline
							type="submit"
							class="w-full"
							loading={pending === 'decline'}
							disabled={pending !== null}
						>
							Decline
						</Button>
					</form>
					<form method="POST" action="?/accept" use:enhance={submit('accept')}>
						<Button
							type="submit"
							class="w-full"
							loading={pending === 'accept'}
							disabled={pending !== null}
						>
							Accept
						</Button>
					</form>
				</div>
				{#if ticket.mode === 'RANKED'}
					<p class="mt-3 text-sm text-ash italic">
						Declining or missing a ranked match keeps you out of ranked for 30 seconds.
					</p>
				{/if}
			{/if}

			{#if form?.error}
				<Notice variant="danger" class="mt-4 text-left">{form.error}</Notice>
			{:else if pollError}
				<Notice variant="warning" class="mt-4 text-left">{pollError}</Notice>
			{/if}
		{:else}
			<h1 class="font-display text-3xl">Searching for an opponent</h1>
			<p class="mt-3 text-lg">
				<span class="text-primary-light">{MODE_NAMES[ticket.mode]}</span>
				&middot; {Math.floor(ticket.time_control_seconds / 60)} min
			</p>

			<Spinner disabled={pending === 'leave'} size="lg" class="mt-6 border-primary-light" />

			<p class="mt-4 text-lg tabular-nums" role="timer">Waiting {clock(waited)}</p>
			{#if data.typicalWait !== null}
				<p class="text-ash">
					{MODE_NAMES[ticket.mode]} duels usually start in about {about(data.typicalWait)}.
				</p>
			{/if}
			{#if ticket.mode === 'RANKED' && waited >= 20}
				<p class="mt-2 text-ash italic">
					The longer you wait, the wider the range of Elo you can be matched with.
				</p>
			{/if}

			{#if backInQueue}
				<Notice variant="info" class="mt-4 text-left">
					Your opponent did not accept. You are back in the queue, and your wait time is kept.
				</Notice>
			{/if}
			{#if form?.error}
				<Notice variant="danger" class="mt-4 text-left">{form.error}</Notice>
			{:else if pollError}
				<Notice variant="warning" class="mt-4 text-left">{pollError}</Notice>
			{/if}

			<Divider class="my-6" />

			<form method="POST" action="?/leave" use:enhance={submit('leave')}>
				<input type="hidden" name="time_control_seconds" value={ticket.time_control_seconds} />
				<Button variant="danger" loading={pending === 'leave'} outline type="submit" class="w-full">
					Leave Queue
				</Button>
			</form>
		{/if}
	</Frame>
</div>
