<script lang="ts">
	import { enhance } from '$app/forms';
	import PerkCard from '#lib/components/profile/PerkCard.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Filter from '#lib/components/ui/Filter.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import type { ActionData, PageData } from './$types';

	let { data, form }: { data: PageData; form: ActionData | null } = $props();

	const filters = [
		{ label: 'All', value: 'all' },
		{ label: 'Common', value: 'common' },
		{ label: 'Uncommon', value: 'uncommon' },
		{ label: 'Rare', value: 'rare' },
		{ label: 'Legendary', value: 'legendary' }
	];

	let rarity = $state('all');
	let saving = $state(false);

	const full = $derived(data.equipped.length >= data.slots);
	const slots = $derived(
		Array.from({ length: data.slots }, (_, i) => data.perks.find((p) => p.id === data.equipped[i]))
	);
	const shown = $derived(data.perks.filter((p) => rarity === 'all' || p.rarity === rarity));
	const ownedCount = $derived(data.perks.filter((p) => p.owned).length);

	// the loadout after equipping or unequipping one perk; the form sends it whole
	const without = (id: string) => data.equipped.filter((e) => e !== id);
	const withPerk = (id: string) => [...data.equipped, id];

	function submit() {
		saving = true;
		return async ({ update }: { update: () => Promise<void> }) => {
			await update();
			saving = false;
		};
	}
</script>

{#snippet loadoutForm(
	ids: string[],
	label: string,
	outline: 'secondary' | 'primary',
	disabled = false
)}
	<form method="POST" action="?/save" use:enhance={submit}>
		{#each ids as id (id)}
			<input type="hidden" name="perk_id" value={id} />
		{/each}
		<Button type="submit" size="sm" outline variant={outline} disabled={disabled || saving}
			>{label}</Button
		>
	</form>
{/snippet}

<svelte:head>
	<title>Perks · Profile · Waurd</title>
</svelte:head>

<section aria-labelledby="loadout">
	<h2 id="loadout" class="font-display text-2xl">
		Loadout <span class="text-lg text-ash">({data.equipped.length} / {data.slots})</span>
	</h2>
	<p class="text-ash italic">The perks you carry into every duel.</p>
	{#if form?.error}
		<Notice class="mt-3">{form.error}</Notice>
	{/if}

	<ul class="mt-4 grid gap-4 sm:grid-cols-3">
		{#each slots as perk, i (i)}
			<li class="flex">
				{#if perk}
					<Frame
						variant="double-border"
						class="flex w-full items-center justify-between gap-3 px-4 py-3"
					>
						<span class="min-w-0">
							<span class="block truncate font-display text-xl">{perk.name}</span>
							<span class="block text-base text-ash capitalize">{perk.rarity}</span>
						</span>
						{@render loadoutForm(without(perk.id), 'Unequip', 'secondary')}
					</Frame>
				{:else}
					<div
						class="flex min-h-18 w-full items-center justify-center border border-dashed border-bronze/40 px-4 py-3 text-ash italic"
					>
						Empty slot
					</div>
				{/if}
			</li>
		{/each}
	</ul>
</section>

<Divider class="my-6" />

<section aria-labelledby="codex">
	<h2 id="codex" class="font-display text-2xl">
		Codex of perks <span class="text-lg text-ash">({ownedCount} / {data.perks.length})</span>
	</h2>

	<Filter
		bind:value={rarity}
		options={filters}
		label="Filter perks by rarity"
		class="mt-4 text-lg"
	/>

	{#if shown.length}
		<ul class="mt-4 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
			{#each shown as perk (perk.id)}
				<li>
					<PerkCard {perk}>
						{#if data.equipped.includes(perk.id)}
							{@render loadoutForm(without(perk.id), 'Unequip', 'secondary')}
						{:else}
							{@render loadoutForm(
								withPerk(perk.id),
								full ? 'Loadout full' : 'Equip',
								'primary',
								full
							)}
						{/if}
					</PerkCard>
				</li>
			{/each}
		</ul>
	{:else}
		<p class="mt-6 text-ash italic">No perks of this rarity.</p>
	{/if}
</section>
