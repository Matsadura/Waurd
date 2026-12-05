<script lang="ts">
	import Button from '#lib/components/ui/Button.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import Row from '#lib/components/ui/Row.svelte';
	import type { ActionData, PageData } from './$types';

	let { data, form }: { data: PageData; form: ActionData | null } = $props();

	const tiles = $derived([
		{ label: 'Players', value: data.stats.players, href: '/admin/players' },
		{ label: 'Online now', value: data.stats.online, href: '/admin/players?online=true' },
		{ label: 'New this week', value: data.stats.new_players_week, href: '/admin/players' },
		{ label: 'Live matches', value: data.stats.live_matches, href: '#live' },
		{ label: 'Matches today', value: data.stats.matches_today },
		{ label: 'Suspended', value: data.stats.suspended, href: '/admin/players?suspended=true' },
		{
			label: 'Game masters',
			value: data.stats.game_masters,
			href: '/admin/players?role=GAME_MASTER'
		}
	]);
</script>

<svelte:head>
	<title>Overview · Admin · Waurd</title>
</svelte:head>

<section aria-labelledby="realm">
	<h2 id="realm" class="font-display text-2xl">State of the realm</h2>

	<ul class="mt-4 grid grid-cols-2 gap-3 sm:grid-cols-4">
		{#each tiles as tile (tile.label)}
			<li>
				{#if tile.href}
					<a href={tile.href} class="block h-full transition-colors hover:text-accent">
						<Frame variant="double-border" class="h-full">
							<span class="block font-display text-3xl">{tile.value}</span>
							<span class="block text-ash">{tile.label}</span>
						</Frame>
					</a>
				{:else}
					<Frame variant="double-border" class="h-full">
						<span class="block font-display text-3xl">{tile.value}</span>
						<span class="block text-ash">{tile.label}</span>
					</Frame>
				{/if}
			</li>
		{/each}
	</ul>
</section>

<section id="live" aria-labelledby="live-heading" class="mt-10">
	<h2 id="live-heading" class="font-display text-2xl">
		Live matches <span class="text-lg text-ash">({data.stats.live_matches})</span>
	</h2>
	<p class="text-ash italic">
		Oldest first. Ending one gives no winner and no Elo change, and frees both players.
	</p>

	{#if form?.section === 'matches'}
		{#if form.error}
			<Notice class="mt-4">{form.error}</Notice>
		{:else if form.message}
			<Notice variant="success" class="mt-4">{form.message}</Notice>
		{/if}
	{/if}

	{#if data.matches.length}
		<ul class="mt-3 divide-y divide-bronze/20">
			{#each data.matches as match (match.id)}
				<li>
					<Row
						title={match.players}
						subtitle={`${match.mode} · started ${match.started} · ${
							match.live ? `turn ${match.turn}` : 'not running on the server'
						}`}
					>
						<form method="POST" action="?/endMatch">
							<input type="hidden" name="matchId" value={match.id} />
							<Button type="submit" size="sm" outline variant="danger">End match</Button>
						</form>
					</Row>
				</li>
			{/each}
		</ul>
		{#if data.moreMatches > 0}
			<p class="mt-3 text-ash italic">And {data.moreMatches} more.</p>
		{/if}
	{:else}
		<p class="mt-4 text-ash italic">No duels are being fought right now.</p>
	{/if}
</section>

<section aria-labelledby="recent" class="mt-10">
	<h2 id="recent" class="font-display text-2xl">Recent actions</h2>

	{#if data.recent.length}
		<ul class="mt-3 divide-y divide-bronze/20">
			{#each data.recent as entry (entry.id)}
				<li class="py-3">
					<p class="text-lg">
						<span class="text-bone">{entry.admin}</span>
						<span class="text-ash">{entry.summary}</span>
						{#if entry.target}
							{#if entry.targetId}
								<a href="/admin/players/{entry.targetId}" class="underline hover:text-accent"
									>{entry.target}</a
								>
							{:else}
								{entry.target}
							{/if}
						{/if}
					</p>
					<p class="text-base text-ash italic">
						{#if entry.note}{entry.note} ·{' '}{/if}<span title={entry.when}>{entry.ago}</span>
					</p>
				</li>
			{/each}
		</ul>

		<Button href="/admin/audit" outline variant="secondary" size="sm" class="mt-4">
			Show the whole log
		</Button>
	{:else}
		<p class="mt-4 text-ash italic">No game master has acted yet.</p>
	{/if}
</section>
