<script lang="ts">
	import GlyphFace from '#lib/components/arena/GlyphFace.svelte';
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import type { MatchCast, MatchDetail, MatchPlayer } from './+page.server.ts';

	const END_REASONS: Record<string, string> = {
		HEALTH_DEPLETED: 'health went to zero',
		TIMEOUT: 'run out of time',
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

{#snippet playerCard(
	player: MatchPlayer,
	hp: number | null,
	eloBefore: number | null,
	eloAfter: number | null
)}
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
			{hp ?? 0} HP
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

{#snippet castCard(cast: MatchCast, alignRight: boolean)}
	{@const statuses = cast.status_effects_applied ? Object.entries(cast.status_effects_applied) : []}
	{@const hasEffects =
		cast.damage_dealt > 0 || cast.heal_amount > 0 || cast.defense_gained > 0 || statuses.length > 0}

	<div class="rounded-sm border border-bronze/40 bg-ink-950/75 p-4 shadow-md">
		<p
			class={[
				'text-sm font-semibold tracking-widest uppercase',
				alignRight ? 'text-warning-light md:text-right' : 'text-danger-light'
			]}
		>
			Turn {cast.turn_number}
		</p>
		<div
			class={[
				'mt-1 px-1 font-display text-3xl tracking-wider text-bone',
				alignRight && 'md:text-right'
			]}
		>
			{cast.word_played}
		</div>
		<div class={['mt-2.5 flex flex-wrap gap-2 text-base', alignRight && 'md:justify-end']}>
			{#if cast.damage_dealt > 0}
				<span class="rounded-sm bg-danger/25 px-2.5 py-0.5 text-danger-light">
					{cast.damage_dealt} damage
				</span>
			{/if}
			{#if cast.heal_amount > 0}
				<span class="rounded-sm bg-success/25 px-2.5 py-0.5 text-success-light">
					+{cast.heal_amount} HP
				</span>
			{/if}
			{#if cast.defense_gained > 0}
				<span class="rounded-sm bg-info/25 px-2.5 py-0.5 text-info-light">
					+{cast.defense_gained} defense
				</span>
			{/if}
			{#each statuses as [name, turns]}
				<span
					class={[
						'rounded-sm px-2.5 py-0.5 capitalize',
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
	</div>
{/snippet}

<div class="mx-auto w-full max-w-4xl space-y-8 px-3 py-8 font-body text-bone sm:px-6">
	<Frame class="fade-in text-center">
		{#if match.status === 'ABANDONED'}
			<h1 class="font-display text-6xl text-ash sm:text-7xl">Abandoned</h1>
		{:else if iAmInMatch}
			<h1
				class={[
					'font-display text-6xl sm:text-7xl',
					iWon
						? 'text-warning-light text-shadow-green-200/50 text-shadow-lg'
						: 'text-danger-light text-shadow-lg text-shadow-red-400/50'
				]}
			>
				{iWon ? 'Victory' : 'Defeat'}
			</h1>
		{:else}
			<h1
				class="font-display text-6xl text-warning-light drop-shadow-[0_4px_18px_rgba(0,0,0,0.85)] sm:text-7xl"
			>
				{match.winner_id === match.player1.id ? match.player1.username : match.player2?.username} Wins
			</h1>
		{/if}

		<p class="mt-2 text-xl text-ash">
			{#if match.status === 'ABANDONED'}
				Ended before a winner was decided.
			{:else}
				In turn #{match.total_turns}
				{#if match.end_reason}
					<span class=" text-shadow-danger/40 text-shadow-lg"
						>{match.winner_id !== match.player1.id
							? match.player1.username
							: match.player2?.username}</span
					>
					{END_REASONS[match.end_reason] ?? match.end_reason}!
				{/if}
			{/if}
		</p>

		<!-- Players -->
		<div class="mt-8 grid grid-cols-[1fr_auto_1fr] items-center gap-4">
			{@render playerCard(
				match.player1,
				match.player1_final_hp,
				match.player1_elo_before,
				match.player1_elo_after
			)}

			<span class="font-display text-2xl text-ash uppercase">vs</span>

			{#if match.player2}
				{@render playerCard(
					match.player2,
					match.player2_final_hp,
					match.player2_elo_before,
					match.player2_elo_after
				)}
			{/if}
		</div>

		<Divider class="my-7" />

		<div class="grid grid-cols-3 gap-4">
			<div>
				<p class="font-display text-3xl text-bone tabular-nums sm:text-4xl">{casts.length}</p>
				<p class="text-base text-ash">Words cast</p>
			</div>
			<div>
				<p class="font-display text-3xl text-bone tabular-nums sm:text-4xl">
					{formatDuration(match.duration_seconds)}
				</p>
				<p class="text-base text-ash">Duration</p>
			</div>
			<div>
				<p class="font-display text-3xl text-bone tabular-nums sm:text-4xl">
					{Math.floor(match.time_control_seconds / 60)} min
				</p>
				<p class="text-base text-ash">Time control</p>
			</div>
		</div>

		{#if bestCast !== null}
			<Divider class="my-7" />

			<Frame variant="border" class="mx-auto my-4 w-fit p-8">
				<p class="mb-6 text-base text-lg tracking-[0.2em] uppercase">Word of the Battle</p>
				<p class="font-display text-4xl tracking-widest text-warning-light sm:text-5xl">
					{bestCast.word_played}
				</p>
				<p class="mt-1 text-base">
					<span class="font-semibold text-danger-light tabular-nums"
						>{bestCast.damage_dealt} damage</span
					>
					on turn #{bestCast.turn_number}
				</p>
				<p class="mt-1 text-lg text-ash">
					By {bestCast.player_id === match.player1.id
						? match.player1.username
						: match.player2?.username}
				</p>
			</Frame>
		{/if}

		<Divider class="my-7" />

		<Button href="/play" variant="primary" size="lg">New Battle</Button>
	</Frame>

	<!-- The History -->
	<Frame>
		<h2 class="text-center font-display text-4xl text-bone">The History</h2>

		{#if casts.length === 0}
			<p class="mt-6 text-center text-xl text-secondary-light">
				The battle ended before it began...
			</p>
		{:else}
			<div class="mt-6 grid-cols-[1fr_2.5rem_1fr] items-center font-display text-3xl md:grid">
				<span class="pr-6 text-right text-warning-light">{match.player1.username}</span>
				<span></span>
				<span class="pl-6 text-left text-danger-light">
					{match.player2?.username ?? 'Opponent'}
				</span>
			</div>

			<div class="relative mt-6">
				<div
					class="absolute top-0 bottom-0 left-4 w-px bg-bronze/60 md:left-1/2 md:-translate-x-1/2"
				></div>

				<ol class="space-y-5">
					{#each casts as cast (cast.id)}
						{@const isPlayer1 = cast.player_id === match.player1.id}
						<li
							class="relative grid grid-cols-[2rem_1fr] items-center gap-3 md:grid-cols-[1fr_2.5rem_1fr] md:gap-0"
						>
							<div class="hidden md:block md:pr-6">
								{#if isPlayer1}
									{@render castCard(cast, true)}
								{/if}
							</div>

							<div class="flex justify-center">
								<span
									class={[
										'relative z-10 size-3.5 rounded-full border-2 border-ink-950 ring-2',
										isPlayer1
											? 'bg-warning-light ring-warning-light/40'
											: 'bg-danger-light ring-danger-light/40'
									]}
								></span>
							</div>

							<div class="md:pl-6">
								<div class={isPlayer1 ? 'md:hidden' : ''}>
									{@render castCard(cast, false)}
								</div>
							</div>
						</li>
					{/each}
				</ol>
			</div>
			<div class="mt-6 text-center font-body text-xl text-secondary-light">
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
