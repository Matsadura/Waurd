<script lang="ts">
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import Pagination from '#lib/components/ui/Pagination.svelte';
	import Row from '#lib/components/ui/Row.svelte';
	import type { PageProps } from './$types';

	let { data }: PageProps = $props();

	function pageHref(target: number): string {
		const params = new URLSearchParams({ q: data.query });
		if (target > 1) {
			params.set('page', String(target));
		}
		return `/players?${params}`;
	}
</script>

<svelte:head>
	<title>{data.query ? `Players matching “${data.query}”` : 'Find players'} · Waurd</title>
</svelte:head>

<div class="mx-auto w-full max-w-3xl px-3 py-6 font-body text-bone sm:px-4">
	<Frame class="fade-in">
		<header>
			<h1 class="font-display text-3xl sm:text-4xl">Find players</h1>
			<p class="text-lg text-ash italic">
				{#if !data.query}
					Type a name in the search at the top.
				{:else if data.total === 0}
					No players match “{data.query}”.
				{:else if data.total === 1}
					1 player matches “{data.query}”.
				{:else}
					{data.total} players match “{data.query}”.
				{/if}
			</p>
		</header>

		<Divider class="my-6" />

		{#if data.error}
			<Notice>{data.error}</Notice>
		{:else if data.query && data.players.length === 0}
			<p class="py-10 text-center text-lg text-ash italic">
				{data.total > 0
					? `No players on page ${data.page}.`
					: 'No player has that name. Check the spelling, or try part of it.'}
			</p>
		{:else if data.players.length > 0}
			<ul class="divide-y divide-bronze/20 border-t border-bronze/30">
				{#each data.players as player (player.id)}
					<li>
						<Row
							href="/players/{player.id}"
							title={player.username}
							subtitle="Level {player.level}"
						>
							{#snippet lead()}
								<Avatar
									name={player.username}
									src={player.avatarUrl ?? undefined}
									class="size-12 text-2xl"
								/>
							{/snippet}
							{#if player.elo !== null}
								<span class="block text-xl tabular-nums">{player.elo}</span>
								<span class="block text-sm tracking-wider text-ash uppercase">Elo</span>
							{/if}
						</Row>
					</li>
				{/each}
			</ul>

			<Pagination page={data.page} pages={data.pages} {pageHref} label="Search results pages" />
		{/if}
	</Frame>
</div>
