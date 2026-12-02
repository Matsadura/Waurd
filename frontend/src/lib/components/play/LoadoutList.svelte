<script lang="ts">
	import Frame from '#lib/components/ui/Frame.svelte';
	import type { Loadout } from '#lib/types/play.ts';

	// unused = the chosen mode has no perks, so the loadout is dimmed
	let { loadout, unused }: { loadout: Loadout | null; unused: boolean } = $props();

	const rarityColor: Record<string, string> = {
		common: 'text-ash',
		uncommon: 'text-success-light',
		rare: 'text-info-light',
		legendary: 'text-warning-light'
	};
</script>

<div class="flex items-baseline justify-between">
	<h2 class="font-display text-2xl">Loadout</h2>
	<a href="/profile/perks" class="text-bronze underline-offset-4 hover:text-bone hover:underline"
		>Change</a
	>
</div>
{#if unused}
	<p class="text-ash italic">Not used in duels without perks.</p>
{:else}
	<p class="text-ash italic">In your hand at the start of every duel.</p>
{/if}

{#if loadout === null}
	<p class="mt-3 text-ash italic">Your loadout could not be loaded.</p>
{:else}
	<ul class={['mt-3 space-y-2 transition-opacity', unused && 'opacity-40']}>
		{#each loadout.perks as perk (perk.id)}
			<li>
				<Frame variant="double-border" class="px-3 py-2">
					<p class="font-display text-lg">{perk.name}</p>
					<p class={['text-sm', rarityColor[perk.rarity]]}>{perk.rarity}</p>
				</Frame>
			</li>
		{/each}
		{#each { length: Math.max(0, loadout.slots - loadout.perks.length) } as _, i (i)}
			<li class="border border-dashed border-bronze/40 px-3 py-3 text-ash italic">Empty slot</li>
		{/each}
	</ul>
{/if}
