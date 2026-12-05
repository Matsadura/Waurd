<script lang="ts">
	import RankTrophy from '#lib/components/leaderboard/RankTrophy.svelte';
	import TopThreeCards, {
		type TopPlayerCard
	} from '#lib/components/leaderboard/TopThreeCards.svelte';
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import Pagination from '#lib/components/ui/Pagination.svelte';
	import Row from '#lib/components/ui/Row.svelte';
	import Tabs from '#lib/components/ui/Tabs.svelte';
	import type { LeaderboardFilter } from './+page.server';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	type BoardMeta = {
		label: string;
		subtitle: string;
		valueColumn: string;
	};

	const boardMeta: Record<LeaderboardFilter, BoardMeta> = {
		elo: {
			label: 'Elo',
			subtitle: 'Duelists ranked by competitive Elo rating.',
			valueColumn: 'Elo'
		},
		level: {
			label: 'Level',
			subtitle: 'Duelists ranked by experience level.',
			valueColumn: 'Level'
		},
		damage: {
			label: 'Damage',
			subtitle: 'Lifetime damage dealt across finished duels.',
			valueColumn: 'Damage'
		},
		words: {
			label: 'Words',
			subtitle: 'Highest-scoring words cast in finished duels.',
			valueColumn: 'Score'
		},
		win_streak: {
			label: 'Win Streak',
			subtitle: 'Longest consecutive victory streaks.',
			valueColumn: 'Best Streak'
		},
		heal: {
			label: 'Heal',
			subtitle: 'Most health restored by a single cast.',
			valueColumn: 'Best Heal'
		}
	};

	const filterOrder: LeaderboardFilter[] = [
		'elo',
		'level',
		'damage',
		'words',
		'win_streak',
		'heal'
	];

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
	let rangeStart = $derived(itemCount > 0 ? data.offset + 1 : 0);
	let rangeEnd = $derived(data.offset + itemCount);

	let showTopThree = $derived(!isWords && data.currentPage === 1 && data.playerItems.length > 0);

	function playerHref(userId: string): string {
		return userId === data.currentUserId ? '/profile' : `/players/${userId}`;
	}

	let topThreePlayers = $derived.by((): TopPlayerCard[] => {
		if (!showTopThree) return [];

		return data.playerItems.slice(0, 3).map((entry) => ({
			rank: entry.rank as 1 | 2 | 3,
			userId: entry.user_id,
			username: entry.username,
			avatarUrl: entry.avatarUrl,
			value: formatNumber(entry.value),
			valueLabel: meta.valueColumn,
			matchesPlayed: entry.matches_played,
			isCurrentUser: entry.user_id === data.currentUserId,
			href: playerHref(entry.user_id)
		}));
	});

	let listPlayerItems = $derived(showTopThree ? data.playerItems.slice(3) : data.playerItems);
	let hasListRows = $derived(isWords ? data.wordItems.length > 0 : listPlayerItems.length > 0);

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
	<title>Leaderboard · {meta.label} · Waurd</title>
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
			{#if showTopThree}
				<TopThreeCards items={topThreePlayers} />
			{/if}

			{#if hasListRows}
				{#if showTopThree}
					<Divider class="my-5" />
				{/if}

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
							<li>
								<Row
									href={playerHref(entry.user_id)}
									title={entry.word.toUpperCase()}
									class={isCurrentUser ? 'bg-bronze/10 py-2.5' : 'py-2.5'}
								>
									{#snippet lead()}
										<span class="flex w-10 shrink-0 items-center justify-center">
											<RankTrophy rank={entry.rank} />
										</span>
									{/snippet}

									{#snippet subtitle()}
										Cast by {entry.username}{#if isCurrentUser}
											{' '}(you)
										{/if}{#if entry.playedAt}
											{' '}· {entry.playedAt}
										{/if}
									{/snippet}

									<span
										class={[
											'text-lg tabular-nums group-hover:text-bone sm:text-xl',
											entry.rank === 1 ? 'text-warning-light' : 'text-bone'
										]}
									>
										{formatNumber(entry.score)}
									</span>
								</Row>
							</li>
						{/each}
					</ol>
				{:else}
					<ol class="divide-y divide-bronze/20 border-t border-bronze/30">
						{#each listPlayerItems as entry (entry.user_id)}
							{@const isCurrentUser = entry.user_id === data.currentUserId}
							<li>
								<Row
									href={playerHref(entry.user_id)}
									title={entry.username}
									note={isCurrentUser ? 'you' : undefined}
									subtitle="{entry.matches_played} {entry.matches_played === 1 ? 'duel' : 'duels'}"
									class={isCurrentUser ? 'bg-bronze/10 py-2.5' : 'py-2.5'}
								>
									{#snippet lead()}
										<span class="flex w-10 shrink-0 items-center justify-center">
											<RankTrophy rank={entry.rank} />
										</span>
										<Avatar
											name={entry.username}
											src={entry.avatarUrl ?? undefined}
											alt=""
											class="size-9 text-lg"
										/>
									{/snippet}

									<span class="text-lg text-bone tabular-nums group-hover:text-bone sm:text-xl">
										{formatNumber(entry.value)}
									</span>
								</Row>
							</li>
						{/each}
					</ol>
				{/if}
			{/if}

			{#if data.total > 0}
				<Divider class="my-6" />

				<footer class="text-center">
					<p class="text-base text-ash tabular-nums">
						Showing {rangeStart}–{rangeEnd} of {formatNumber(data.total)}
						{#if totalPages > 1}
							<span class="ml-2">· Page {data.currentPage} of {totalPages}</span>
						{/if}
					</p>

					<Pagination
						page={data.currentPage}
						pages={totalPages}
						{pageHref}
						label="Leaderboard pagination"
					/>
				</footer>
			{/if}
		{/if}
	</Frame>
</div>
