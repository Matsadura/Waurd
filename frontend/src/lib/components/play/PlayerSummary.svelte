<script lang="ts">
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Meter from '#lib/components/ui/Meter.svelte';
	import type { PlayStats } from '#lib/types/play.ts';

	type Props = {
		username: string;
		avatarUrl?: string;
		level: number;
		xpIntoLevel: number;
		xpForNextLevel: number;
		stats: PlayStats | null; // null when the stats could not be loaded
	};

	let { username, avatarUrl, level, xpIntoLevel, xpForNextLevel, stats }: Props = $props();

	// A name for the player's standing, from their level
	function levelTitle(level: number): string {
		let title = 'Apprentice';
		if (level >= 30) {
			title = 'Grand Scribe';
		} else if (level >= 20) {
			title = 'Loremaster';
		} else if (level >= 10) {
			title = 'Wordsmith';
		} else if (level >= 5) {
			title = 'Scribe';
		}
		return title;
	}
</script>

<div class="flex items-center gap-4">
	<Avatar name={username} src={avatarUrl} class="size-16 text-3xl" />
	<div>
		<h2 id="you" class="font-display text-2xl">{username}</h2>
		<p class="text-ash">Level {level}, {levelTitle(level)}</p>
	</div>
</div>

<div class="mt-4 flex justify-between text-sm text-ash">
	<span>Experience</span>
	<span class="tabular-nums">{xpIntoLevel} / {xpForNextLevel}</span>
</div>
<Meter value={xpIntoLevel} max={xpForNextLevel} label="Experience" class="mt-1" />

{#if stats !== null}
	<dl class="mt-5 grid grid-cols-3 gap-2 text-center">
		<Frame variant="double-border" class="px-1 py-2">
			<dd class="font-display text-2xl tabular-nums">{stats.elo}</dd>
			<dt class="text-sm text-ash">Elo</dt>
		</Frame>
		<Frame variant="double-border" class="px-1 py-2">
			<dd class="font-display text-2xl tabular-nums">{stats.streak}</dd>
			<dt class="text-sm text-ash">Streak</dt>
		</Frame>
		<Frame variant="double-border" class="px-1 py-2">
			<dd class="font-display text-2xl tabular-nums">
				{stats.winRate === null ? '-' : `${stats.winRate}%`}
			</dd>
			<dt class="text-sm text-ash">Wins</dt>
		</Frame>
	</dl>
{/if}
