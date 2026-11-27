<script lang="ts">
	import RankTrophy from '#lib/components/leaderboard/RankTrophy.svelte';
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import Tabs from '#lib/components/ui/Tabs.svelte';
	import type { LeaderboardFilter } from './+page.server';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	type BoardMeta = {
		label: string;
		subtitle: string;
		valueColumn: string;
		unit: (value: number) => string;
	};

	const boardMeta: Record<LeaderboardFilter, BoardMeta> = {
		elo: {
			label: 'Elo',
			subtitle: 'Duelists ranked by competitive Elo rating.',
			valueColumn: 'Elo',
			unit: () => 'Elo'
		},
		damage: {
			label: 'Damage',
			subtitle: 'Lifetime damage dealt across finished duels.',
			valueColumn: 'Damage',
			unit: () => 'dmg'
		},
		words: {
			label: 'Words',
			subtitle: 'Highest-scoring words cast in finished duels.',
			valueColumn: 'Score',
			unit: () => 'dmg'
		},
		win_streak: {
			label: 'Win Streak',
			subtitle: 'Longest consecutive victory streaks.',
			valueColumn: 'Best Streak',
			unit: (n) => (n === 1 ? 'win' : 'wins')
		},
		heal: {
			label: 'Heal',
			subtitle: 'Most health restored by a single cast.',
			valueColumn: 'Best Heal',
			unit: () => 'HP'
		}
	};

	const filterOrder: LeaderboardFilter[] = ['elo', 'damage', 'words', 'win_streak', 'heal'];

	let meta = $derived(boardMeta[data.filterBy]);
	let isWords = $derived(data.filterBy === 'words');

	let tabs = $derived(
		filterOrder.map((filter) => ({
			label: boardMeta[filter].label,
			href: filter === 'elo' ? '/leaderboard' : `/leaderboard?filter_by=${filter}`,
			active: data.filterBy === filter
		}))
	);

	let itemCount = $derived(isWords ? data.wordItems.length : data.playerItems.length);
	let totalPages = $derived(Math.max(1, Math.ceil(data.total / data.limit)));
	let hasPrev = $derived(data.currentPage > 1);
	let hasNext = $derived(data.offset + itemCount < data.total);
	let rangeStart = $derived(itemCount > 0 ? data.offset + 1 : 0);
	let rangeEnd = $derived(data.offset + itemCount);

	function pageHref(targetPage: number): string {
		const params = new URLSearchParams();
		if (data.filterBy !== 'elo') {
			params.set('filter_by', data.filterBy);
		}
		if (targetPage > 1) {
			params.set('page', String(targetPage));
		}
		const query = params.toString();
		return query ? `/leaderboard?${query}` : '/leaderboard';
	}

	function formatNumber(n: number): string {
		return n.toLocaleString('en-US');
	}
</script>

<svelte:head>
	<title>Leaderboard — {meta.label}</title>
</svelte:head>

<div class="mx-auto w-full max-w-5xl px-3 py-6 font-body text-bone sm:px-4">
	<Frame class="fade-in">
		<header class="flex flex-wrap items-end justify-between gap-x-8 gap-y-4">
			<div>
				<h1 class="font-display text-3xl sm:text-4xl">Leaderboard</h1>
				<p class="text-lg text-ash italic">{meta.subtitle}</p>
			</div>

			<Tabs items={tabs} label="Leaderboard categories" class="text-lg" />
		</header>

		<Divider class="my-6" />

		{#if data.error}
			<Notice>{data.error}</Notice>
		{:else if itemCount === 0}
			<div class="py-10 text-center">
				<p class="text-lg text-ash italic">
					{#if data.total > 0}
						No entries on page {data.currentPage}.
					{:else if isWords}
						No words have been cast in finished duels yet.
					{:else}
						No duelists recorded yet.
					{/if}
				</p>
				{#if data.total > 0}
					<Button href={pageHref(1)} outline variant="secondary" size="sm" class="mt-4">
						Back to page 1
					</Button>
				{/if}
			</div>
		{:else}
			<div
				class="flex items-center gap-4 px-4 pb-2 text-sm tracking-wider text-ash uppercase"
				aria-hidden="true"
			>
				<span class="w-10 shrink-0 text-center">Rank</span>
				<span class="min-w-0 flex-1">{isWords ? 'Word' : 'Player'}</span>
				<span class="shrink-0 text-right">{meta.valueColumn}</span>
			</div>

			{#if isWords}
				<ol class="divide-y divide-bronze/20 border-t border-bronze/30">
					{#each data.wordItems as entry (`${entry.match_id}-${entry.rank}`)}
						{@const isCurrentUser = entry.user_id === data.currentUserId}
						<li class={['row group', isCurrentUser && 'bg-bronze/10']}>
							<span class="flex w-10 shrink-0 items-center justify-center">
								<RankTrophy rank={entry.rank} />
							</span>

							<span class="min-w-0 flex-1">
								<span
									class="block truncate font-display text-xl tracking-wide text-bone uppercase sm:text-2xl"
								>
									{entry.word}
								</span>
								<span class="row-sub block truncate text-base italic">
									Cast by {entry.username}{#if isCurrentUser}
										<span> (you)</span>
									{/if}{#if entry.playedAt}
										· {entry.playedAt}
									{/if}
								</span>
							</span>

							<span class="shrink-0 text-right tabular-nums">
								<span
									class={[
										'block text-xl group-hover:text-bone sm:text-2xl',
										entry.rank === 1 ? 'text-warning-light' : 'text-bone'
									]}
								>
									{formatNumber(entry.score)}
								</span>
								<span class="row-note block text-sm">{meta.unit(entry.score)}</span>
							</span>
						</li>
					{/each}
				</ol>
			{:else}
				<ol class="divide-y divide-bronze/20 border-t border-bronze/30">
					{#each data.playerItems as entry (entry.user_id)}
						{@const isCurrentUser = entry.user_id === data.currentUserId}
						<li class={['row group', isCurrentUser && 'bg-bronze/10']}>
							<span class="flex w-10 shrink-0 items-center justify-center">
								<RankTrophy rank={entry.rank} />
							</span>

							<div class="flex min-w-0 flex-1 items-center gap-4">
								<Avatar
									name={entry.username}
									src={entry.avatarUrl ?? undefined}
									alt=""
									class="size-10 text-xl"
								/>
								<span class="min-w-0">
									<span class="block truncate text-xl sm:text-2xl">
										{entry.username}
										{#if isCurrentUser}
											<span class="row-note text-base">(you)</span>
										{/if}
									</span>
									<span class="row-sub block text-base italic">
										{entry.matches_played}
										{entry.matches_played === 1 ? 'duel' : 'duels'}
									</span>
								</span>
							</div>

							<span class="shrink-0 text-right tabular-nums">
								<span
									class={[
										'block text-xl group-hover:text-bone sm:text-2xl',
										entry.rank === 1 ? 'text-warning-light' : 'text-bone'
									]}
								>
									{formatNumber(entry.value)}
								</span>
								<span class="row-note block text-sm">{meta.unit(entry.value)}</span>
							</span>
						</li>
					{/each}
				</ol>
			{/if}

			{#if data.total > 0}
				<Divider class="my-6" />

				<footer class="flex flex-wrap items-center justify-between gap-4">
					<p class="text-base text-ash tabular-nums">
						Showing {rangeStart}–{rangeEnd} of {formatNumber(data.total)}
						{#if totalPages > 1}
							<span class="ml-2">· Page {data.currentPage} of {totalPages}</span>
						{/if}
					</p>

					{#if totalPages > 1}
						<div class="flex items-center gap-3">
							{#if hasPrev}
								<Button href={pageHref(data.currentPage - 1)} outline variant="secondary" size="sm">
									Previous
								</Button>
							{:else}
								<Button outline variant="secondary" size="sm" disabled>Previous</Button>
							{/if}

							{#if hasNext}
								<Button href={pageHref(data.currentPage + 1)} outline variant="secondary" size="sm">
									Next
								</Button>
							{:else}
								<Button outline variant="secondary" size="sm" disabled>Next</Button>
							{/if}
						</div>
					{/if}
				</footer>
			{/if}
		{/if}
	</Frame>
</div>
