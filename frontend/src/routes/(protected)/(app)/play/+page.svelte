<script lang="ts">
	import { page } from '$app/state';
	import { enhance, type SubmitFunction } from '$app/forms';
	import { invalidate } from '$app/navigation';
	import ChallengeList from '#lib/components/play/ChallengeList.svelte';
	import FriendsPanel from '#lib/components/play/FriendsPanel.svelte';
	import LastDuels from '#lib/components/play/LastDuels.svelte';
	import LoadoutList from '#lib/components/play/LoadoutList.svelte';
	import PlayerSummary from '#lib/components/play/PlayerSummary.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import type { MatchMode } from '#lib/utils/matchmaking.ts';
	import { fade } from 'svelte/transition';

	let { data, form } = $props();
	let pending = $state<string | null>(null);

	// players online and typical waits are not pushed, so reload them now and then
	$effect(() => {
		const interval = setInterval(() => {
			if (pending === null && !document.hidden) invalidate('app:social');
		}, 15000);
		return () => clearInterval(interval);
	});

	const modes: { value: MatchMode; label: string; about: string }[] = [
		{ value: 'RANKED', label: 'Ranked', about: 'Perks in play, and your Elo moves.' },
		{ value: 'CASUAL', label: 'Casual', about: 'Perks in play, no Elo at stake.' },
		{
			value: 'CASUAL_NO_PERKS',
			label: 'No perks',
			about: 'Every glyph deals damage. No perks, no Elo.'
		}
	];

	const timeControls = [
		{ seconds: 180, label: '3 min', pace: 'Blitz' },
		{ seconds: 300, label: '5 min', pace: 'Standard' },
		{ seconds: 600, label: '10 min', pace: 'Relaxed' }
	];

	const modeLabel: Record<MatchMode, string> = {
		RANKED: 'Ranked',
		CASUAL: 'Casual',
		CASUAL_NO_PERKS: 'No-perks'
	};

	let mode = $state<MatchMode>('RANKED');
	// why a search ended, when it sent the player back here
	const searchEnd = $derived(page.url.searchParams.get('search'));
	const searchNotices: Record<string, string> = {
		expired: 'No opponent was found in 10 minutes. Try again, or try Casual, which pairs anyone.',
		missed: 'The match was not accepted in time, so you left the queue.',
		declined: 'You declined the match and left the queue.'
	};
	let seconds = $state(300);
	// private duels are always casual: the only choice is perks or not
	const privateModes: { value: MatchMode; label: string }[] = [
		{ value: 'CASUAL', label: 'With perks' },
		{ value: 'CASUAL_NO_PERKS', label: 'Without perks' }
	];
	let privateMode = $state<MatchMode>('CASUAL');

	const about = $derived(modes.find((m) => m.value === mode)?.about ?? '');
	const clockLabel = $derived(timeControls.find((tc) => tc.seconds === seconds)?.label ?? '');

	// "Casual duels usually start in about 20 seconds", or nothing before any match
	function waitText(wait: number | null | undefined): string {
		let text = '';
		if (wait !== null && wait !== undefined) {
			const about =
				wait < 60
					? `${Math.max(5, Math.round(wait / 5) * 5)} seconds`
					: `${Math.round(wait / 60)} min`;
			text = ` ${modeLabel[mode]} duels usually start in about ${about}.`;
		}
		return text;
	}

	function submit(key: string): SubmitFunction {
		return () => {
			pending = key;
			return async ({ update }) => {
				try {
					await update();
				} finally {
					pending = null;
				}
			};
		};
	}
</script>

<svelte:head>
	<title>Play · Waurd</title>
</svelte:head>

<div class="mx-auto w-full max-w-7xl px-3 py-6 font-body text-bone sm:px-4">
	<Frame>
		{#if data.statusError}
			<div in:fade>
				<Notice variant="danger" class="mb-6">{data.statusError}</Notice>
			</div>
		{:else if form?.error}
			<div in:fade>
				<Notice variant="danger" class="mb-6">{form.error}</Notice>
			</div>
		{/if}

		{#each data.declined as notice (notice.notificationId)}
			<div in:fade class="mb-6 flex items-center gap-3">
				<Notice variant="info" class="flex-1">{notice.by} declined your challenge.</Notice>
				<form
					method="POST"
					action="?/dismissNotice"
					use:enhance={submit(`dismiss-${notice.notificationId}`)}
				>
					<input type="hidden" name="notification_id" value={notice.notificationId} />
					<Button
						type="submit"
						size="sm"
						variant="secondary"
						outline
						loading={pending === `dismiss-${notice.notificationId}`}
						disabled={pending !== null}
					>
						Dismiss
					</Button>
				</form>
			</div>
		{/each}

		<div
			class="grid items-start gap-10 lg:grid-cols-[1fr_18rem] lg:grid-rows-[auto_1fr] xl:grid-cols-[17rem_1fr_19rem] xl:grid-rows-none"
		>
			<!-- Phones: one column, the duel first, then you, then your friends.
			     Laptops (lg): the duel beside a column with you above your friends.
			     Wide screens (xl): you, the duel, your friends. -->
			<section aria-labelledby="arena" class="lg:row-span-2 xl:order-2 xl:row-span-1">
				<h1 id="arena" class="font-display text-4xl">Enter the arena</h1>
				<p class="mt-1 text-lg text-ash">
					Pick a mode and a clock. Each player gets the whole time.
				</p>

				<fieldset class="mt-6">
					<legend class="sr-only">Mode</legend>
					<div class="grid grid-cols-3 gap-3">
						{#each modes as option (option.value)}
							<label
								class="cursor-pointer border border-secondary px-2 py-2 text-center font-display text-lg whitespace-nowrap text-ash transition-colors hover:text-bone has-checked:border-primary-light has-checked:bg-primary/25 has-checked:text-bone has-focus-visible:outline-2 has-focus-visible:outline-bone sm:text-xl"
							>
								<input
									type="radio"
									name="mode-choice"
									value={option.value}
									bind:group={mode}
									class="sr-only"
								/>
								{option.label}
							</label>
						{/each}
					</div>
					<p class="mt-2 text-ash italic">{about}</p>
				</fieldset>

				<fieldset class="mt-5">
					<legend class="sr-only">Clock</legend>
					<div class="grid grid-cols-3 gap-3">
						{#each timeControls as tc (tc.seconds)}
							<label
								class="flex h-24 cursor-pointer flex-col items-center justify-center border border-secondary transition-colors hover:border-bronze has-checked:border-primary-light has-checked:bg-primary/25 has-focus-visible:outline-2 has-focus-visible:outline-bone"
							>
								<input
									type="radio"
									name="clock-choice"
									value={tc.seconds}
									bind:group={seconds}
									class="sr-only"
								/>
								<span class="font-display text-2xl whitespace-nowrap sm:text-3xl">{tc.label}</span>
								<span class="text-sm text-ash">{tc.pace}</span>
							</label>
						{/each}
					</div>
				</fieldset>

				{#if searchEnd && searchNotices[searchEnd]}
					<Notice variant="warning" class="mt-5">{searchNotices[searchEnd]}</Notice>
				{/if}
				<form method="POST" action="?/queue" use:enhance={submit('queue')} class="mt-5">
					<input type="hidden" name="mode" value={mode} />
					<input type="hidden" name="time_control_seconds" value={seconds} />
					<Button
						type="submit"
						size="lg"
						loading={pending === 'queue'}
						disabled={pending !== null}
						class="w-full py-4 text-2xl"
					>
						Find a duel
					</Button>
				</form>
				{#if data.overview !== null}
					<p class="mt-2 text-center text-ash">
						{data.overview.playersOnline}
						{data.overview.playersOnline === 1 ? 'player' : 'players'} online.{waitText(
							data.overview.typicalWaitSeconds[mode]
						)}
					</p>
				{/if}

				<Divider class="my-8" />

				<section aria-labelledby="private-duel">
					<h2 id="private-duel" class="font-display text-2xl">Private duel</h2>
					<p class="mt-1 text-ash">
						Challenge a friend from your list, or share a code with anyone. Uses the {clockLabel} clock,
						and never changes Elo.
					</p>

					<!-- one choice for every private duel: the code below and the Challenge buttons -->
					<fieldset class="mt-4">
						<legend class="sr-only">Perks in private duels</legend>
						<div class="grid grid-cols-2 gap-3 sm:max-w-sm">
							{#each privateModes as option (option.value)}
								<label
									class="cursor-pointer border border-secondary px-2 py-1.5 text-center whitespace-nowrap text-ash transition-colors hover:text-bone has-checked:border-primary-light has-checked:bg-primary/25 has-checked:text-bone has-focus-visible:outline-2 has-focus-visible:outline-bone"
								>
									<input
										type="radio"
										name="private-choice"
										value={option.value}
										bind:group={privateMode}
										class="sr-only"
									/>
									{option.label}
								</label>
							{/each}
						</div>
					</fieldset>

					<div class="mt-4 grid gap-4 sm:grid-cols-2">
						<Frame variant="double-border">
							<h3 class="font-display text-xl">Share a code</h3>
							<p class="mt-1 text-ash">For someone not on your list, or offline right now.</p>
							<form method="POST" action="?/private" use:enhance={submit('private')} class="mt-4">
								<input type="hidden" name="time_control_seconds" value={seconds} />
								<input type="hidden" name="mode" value={privateMode} />
								<Button
									type="submit"
									variant="primary"
									outline
									loading={pending === 'private'}
									disabled={pending !== null}
								>
									Create a code
								</Button>
							</form>
						</Frame>

						<Frame variant="double-border">
							<h3 class="font-display text-xl">Join with a code</h3>
							<form method="POST" action="?/join" use:enhance={submit('join')} class="mt-3">
								<label for="invite-code" class="sr-only">Invite code</label>
								<div class="flex gap-2">
									<input
										id="invite-code"
										type="text"
										name="invite_code"
										placeholder="TCA999"
										maxlength="6"
										required
										class="field min-w-0 flex-1 font-mono tracking-widest uppercase placeholder:tracking-normal"
									/>
									<Button type="submit" loading={pending === 'join'} disabled={pending !== null}>
										Join
									</Button>
								</div>
							</form>
						</Frame>
					</div>
				</section>

				<LastDuels duels={data.lastDuels} {pending} {submit} />
			</section>

			<aside aria-labelledby="you" class="xl:order-1">
				<PlayerSummary {...data.me} stats={data.stats} />
				<Divider class="my-6" />
				<LoadoutList loadout={data.loadout} unused={mode === 'CASUAL_NO_PERKS'} />
			</aside>

			<aside aria-labelledby="friends" class="xl:order-3">
				<ChallengeList challenges={data.challenges} {pending} {submit} />
				<FriendsPanel
					friends={data.friends}
					requests={data.requests}
					{seconds}
					{clockLabel}
					{privateMode}
					{pending}
					{submit}
				/>
			</aside>
		</div>
	</Frame>
</div>
