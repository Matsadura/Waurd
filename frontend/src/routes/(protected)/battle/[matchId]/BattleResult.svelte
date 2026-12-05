<script lang="ts">
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import type { MatchCast, MatchDetail, MatchPlayer } from './+page.server.ts';

	const END_REASONS: Record<string, string> = {
		HEALTH_DEPLETED: 'health went to zero',
		TIMEOUT: 'ran out of time',
		RESIGNATION: 'resigned',
		DISCONNECT: 'disconnected'
	};

	let {
		match,
		casts,
		myId
	}: {
		match: MatchDetail;
		casts: MatchCast[];
		myId: string;
	} = $props();

	const iAmInMatch = $derived(myId === match.player1.id || myId === match.player2?.id);
	const iWon = $derived(match.winner_id === myId);

	type Side = {
		player: MatchPlayer;
		hp: number | null;
		eloBefore: number | null;
		eloAfter: number | null;
	};

	// you on the left, like on the duel screen
	const sides = $derived.by((): [Side, Side | null] => {
		const one: Side = {
			player: match.player1,
			hp: match.player1_final_hp,
			eloBefore: match.player1_elo_before,
			eloAfter: match.player1_elo_after
		};
		const two: Side | null = match.player2
			? {
					player: match.player2,
					hp: match.player2_final_hp,
					eloBefore: match.player2_elo_before,
					eloAfter: match.player2_elo_after
				}
			: null;
		return two !== null && myId === two.player.id ? [two, one] : [one, two];
	});

	const bestCast = $derived.by(() => {
		let best: MatchCast | null = null;
		for (const cast of casts) {
			if (best === null || cast.damage_dealt > best.damage_dealt) {
				best = cast;
			}
		}
		return best;
	});

	function formatDuration(seconds: number): string {
		const mins = Math.floor(seconds / 60);
		const secs = seconds % 60;
		return `${mins}:${String(secs).padStart(2, '0')}`;
	}
</script>

{#snippet playerCard({ player, hp, eloBefore, eloAfter }: Side)}
	{@const isWinner = match.winner_id === player.id}
	<div class="flex flex-col items-center">
		<Avatar
			name={player.username}
			src={player.avatar_url || undefined}
			class={isWinner
				? 'size-20 text-3xl ring-2 ring-warning-light'
				: 'size-20 text-3xl opacity-75'}
		/>
		<p
			class={[
				'mt-3 font-display text-2xl sm:text-3xl',
				isWinner ? 'text-warning-light' : 'text-bone'
			]}
		>
			{player.username}
		</p>
		{#if isWinner}
			<span class="text-sm font-semibold tracking-widest text-warning-light uppercase">Winner</span>
		{/if}
		<p class="mt-1 text-base text-ash tabular-nums">
			<!-- a duel abandoned before it began has no final HP -->
			{#if hp !== null}{hp} HP{/if}
			<span class="text-xl font-bold">
				{#if eloBefore !== null && eloAfter !== null}
					{@const delta = eloAfter - eloBefore}
					/ {eloAfter}
					<span class={delta >= 0 ? 'text-success-light' : 'text-danger-light'}>
						({delta >= 0 ? `+${delta}` : delta})
					</span>
				{/if}
			</span>
		</p>
	</div>
{/snippet}

<div
	class="mx-auto grid w-full max-w-7xl grid-cols-1 gap-5 px-3 py-5 font-body text-bone sm:px-6 lg:h-dvh lg:grid-cols-[1.05fr_1fr] lg:items-stretch lg:overflow-hidden"
>
	<Frame class="flex flex-col justify-center text-center">
		{#if match.status === 'ABANDONED'}
			<h1 class="font-display text-5xl text-ash sm:text-6xl">Abandoned</h1>
		{:else if iAmInMatch}
			<h1
				class={[
					'font-display text-5xl sm:text-6xl',
					iWon
						? 'text-warning-light text-shadow-green-200/50 text-shadow-lg'
						: 'text-danger-light text-shadow-lg text-shadow-red-400/50'
				]}
			>
				{iWon ? 'Victory' : 'Defeat'}
			</h1>
		{:else}
			<h1 class="font-display text-5xl text-warning-light drop-shadow-lg sm:text-6xl">
				{match.winner_id === match.player1.id ? match.player1.username : match.player2?.username} Wins
			</h1>
		{/if}

		<p class="mt-1.5 text-lg text-ash">
			{#if match.status === 'ABANDONED'}
				Ended before a winner was decided.
			{:else}
				In turn #{match.total_turns}
				{#if match.end_reason}
					<span class="text-shadow-danger/40 text-shadow-lg"
						>{match.winner_id !== match.player1.id
							? match.player1.username
							: match.player2?.username}</span
					>
					{END_REASONS[match.end_reason] ?? match.end_reason}!
				{/if}
			{/if}
		</p>

		<!-- Players -->
		<div class="mt-5 grid grid-cols-[1fr_auto_1fr] items-center gap-4">
			{@render playerCard(sides[0])}

			<span class="font-display text-2xl text-ash uppercase">vs</span>

			{#if sides[1]}
				{@render playerCard(sides[1])}
			{/if}
		</div>

		<Divider class="my-4" />

		<div class="grid grid-cols-3 gap-4">
			<div>
				<p class="font-display text-3xl text-bone tabular-nums">{casts.length}</p>
				<p class="text-sm text-ash">Words cast</p>
			</div>
			<div>
				<p class="font-display text-3xl text-bone tabular-nums">
					{formatDuration(match.duration_seconds)}
				</p>
				<p class="text-sm text-ash">Duration</p>
			</div>
			<div>
				<p class="font-display text-3xl text-bone tabular-nums">
					{Math.floor(match.time_control_seconds / 60)} min
				</p>
				<p class="text-sm text-ash">Time control</p>
			</div>
		</div>

		{#if bestCast !== null}
			<Divider class="my-4" />

			<Frame variant="border" class="mx-auto my-2 w-fit px-8 py-4">
				<p class="mb-2 text-sm tracking-[0.2em] text-ash uppercase">Word of the Battle</p>
				<p class="font-display text-3xl tracking-widest text-warning-light sm:text-4xl">
					{bestCast.word_played}
				</p>
				<p class="mt-1 text-base">
					<span class="font-semibold text-danger-light tabular-nums"
						>{bestCast.damage_dealt} damage</span
					>
					on turn #{bestCast.turn_number}
					<span class="text-ash">
						· {bestCast.player_id === match.player1.id
							? match.player1.username
							: match.player2?.username}
					</span>
				</p>
			</Frame>
		{/if}

		<Divider class="my-4" />

		<div>
			<Button href="/play" variant="primary" size="lg">New Battle</Button>
		</div>
	</Frame>

	<!-- The History -->
	<Frame class="flex min-h-0 flex-col">
		<h2 class="shrink-0 text-center font-display text-3xl text-bone sm:text-4xl">The History</h2>

		{#if casts.length === 0}
			<p class="my-auto py-8 text-center text-xl text-secondary-light">
				The battle ended before it began...
			</p>
		{:else}
			<ol
				class="history-scroll mt-4 max-h-96 min-h-0 flex-1 divide-y divide-bronze/20 overflow-y-auto border border-bronze/40 bg-ink-950/75 font-body text-sm lg:max-h-none"
			>
				{#each casts as cast (cast.id)}
					{@const isPlayer1 = cast.player_id === match.player1.id}
					{@const casterName = isPlayer1
						? match.player1.username
						: (match.player2?.username ?? 'Opponent')}
					{@const statuses = cast.status_effects_applied
						? Object.entries(cast.status_effects_applied)
						: []}
					{@const hasEffects =
						cast.damage_dealt > 0 ||
						cast.heal_amount > 0 ||
						cast.defense_gained > 0 ||
						statuses.length > 0}

					<li
						class="flex flex-wrap items-center gap-x-2 gap-y-1 px-3 py-1.5 transition-colors hover:bg-ink-900/80 sm:flex-nowrap"
					>
						<span class="w-7 shrink-0 text-xs text-ash tabular-nums">
							#{String(cast.turn_number).padStart(2, '0')}
						</span>
						<span
							class={[
								'max-w-28 shrink-0 truncate font-semibold',
								isPlayer1 ? 'text-warning-light' : 'text-info-light'
							]}
						>
							{casterName}
						</span>
						<span class="shrink-0 font-display text-base tracking-wider text-bone">
							[{cast.word_played}]
						</span>
						<div class="flex flex-wrap items-center gap-1 text-xs sm:ml-auto sm:justify-end">
							{#if cast.damage_dealt > 0}
								<span
									class="rounded-sm bg-danger/25 px-2 py-0.5 whitespace-nowrap text-danger-light"
								>
									{cast.damage_dealt} damage
								</span>
							{/if}
							{#if cast.heal_amount > 0}
								<span
									class="rounded-sm bg-success/25 px-2 py-0.5 whitespace-nowrap text-success-light"
								>
									+{cast.heal_amount} HP
								</span>
							{/if}
							{#if cast.defense_gained > 0}
								<span class="rounded-sm bg-info/25 px-2 py-0.5 whitespace-nowrap text-info-light">
									+{cast.defense_gained} defense
								</span>
							{/if}
							{#each statuses as [name, turns]}
								<span
									class={[
										'rounded-sm px-2 py-0.5 whitespace-nowrap capitalize',
										name === 'vulnerable'
											? 'bg-purple-900/40 text-purple-300'
											: 'bg-warning/25 text-warning-light'
									]}
								>
									{name} ({turns}t)
								</span>
							{/each}
							{#if !hasEffects}
								<span class="text-ash">Blocked</span>
							{/if}
						</div>
					</li>
				{/each}
			</ol>
			<div class="mt-4 shrink-0 text-center font-body text-base text-secondary-light sm:text-lg">
				{#if match.end_reason}
					<span>Let the history forever hold that</span>
					&rdquo;<span class="text-shadow-danger/40 text-shadow-lg"
						>{match.winner_id !== match.player1.id
							? match.player1.username
							: match.player2?.username}</span
					>&rdquo;
					{END_REASONS[match.end_reason] ?? match.end_reason}...
				{/if}
			</div>
		{/if}
	</Frame>
</div>

<style>
	.history-scroll {
		scrollbar-width: thin;
		scrollbar-color: var(--color-bronze) var(--color-ink-950);
	}

	.history-scroll::-webkit-scrollbar {
		width: 6px;
	}

	.history-scroll::-webkit-scrollbar-track {
		background: var(--color-ink-950);
	}

	.history-scroll::-webkit-scrollbar-thumb {
		background: color-mix(in srgb, var(--color-bronze) 65%, transparent);
		border-radius: 2px;
	}

	.history-scroll::-webkit-scrollbar-thumb:hover {
		background: var(--color-warning-light);
	}
</style>
