<script lang="ts">
	import type { Snippet } from 'svelte';
	import Row from '#lib/components/ui/Row.svelte';
	import type { Match, MatchResult } from '#lib/types/profile.ts';

	// Pass href once there is a page for a single duel, then the row becomes a link.
	// children = extra actions after the result, like a Rematch button (not with href).
	let { match, href, children }: { match: Match; href?: string; children?: Snippet } = $props();

	const resultWord: Record<MatchResult, string> = {
		win: 'Victory',
		loss: 'Defeat',
		draw: 'Draw'
	};

	const resultColor: Record<MatchResult, string> = {
		win: 'text-warning-light',
		loss: 'text-danger-light',
		draw: 'text-ash'
	};
</script>

<Row
	{href}
	title={match.opponent}
	titleHref={match.opponentId ? `/players/${match.opponentId}` : undefined}
	note={match.opponentElo === null ? undefined : String(match.opponentElo)}
	subtitle={`${match.mode} · ${match.turns === null ? 'Turns unavailable' : `${match.turns} turns`}${match.bestWord ? ` · ${match.bestWord} ${match.bestWordScore}` : ''} · ${match.date}`}
>
	<span
		class={[
			'block text-lg group-hover:text-bone group-focus-visible:text-bone',
			resultColor[match.result]
		]}>{resultWord[match.result]}</span
	>
	{#if match.eloChange !== null}
		<span class="row-sub block text-base">
			{match.eloChange > 0 ? '+' : ''}{match.eloChange} elo
		</span>
	{:else if match.matchMode !== undefined && match.matchMode !== 'RANKED'}
		<span class="row-sub block text-base">casual</span>
	{/if}
	{@render children?.()}
</Row>
