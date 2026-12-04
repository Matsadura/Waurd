<script lang="ts">
	import { fade } from 'svelte/transition';
	import PerkFace from '#lib/components/arena/PerkFace.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import { getArena } from '#lib/utils/arena.svelte.ts';
	import type { PerkRarity } from '#lib/utils/battleSocket.svelte.ts';

	const RARITY_GLOW: Record<PerkRarity, string> = {
		common:
			'hover:drop-shadow-[0_0_10px_rgba(230,220,200,0.45)] focus-visible:drop-shadow-[0_0_18px_rgba(230,220,200,0.65)]',
		uncommon:
			'hover:drop-shadow-[0_0_14px_rgba(155,179,107,0.65)] focus-visible:drop-shadow-[0_0_20px_rgba(155,179,107,0.8)]',
		rare: 'hover:drop-shadow-[0_0_18px_rgba(134,176,186,0.75)] focus-visible:drop-shadow-[0_0_22px_rgba(134,176,186,0.9)]',
		legendary:
			'hover:drop-shadow-[0_0_22px_rgba(214,179,106,0.85)] focus-visible:drop-shadow-[0_0_26px_rgba(214,179,106,1)]'
	};

	const arena = getArena();

	const connected = $derived(arena.battle.status === 'connected');
</script>

{#if arena.draft !== null}
	<div
		transition:fade={{ duration: 180 }}
		class="fixed inset-0 z-50 flex flex-col items-center justify-start overflow-y-auto bg-ink-950/90 px-4 py-6 font-body text-bone sm:justify-center sm:py-8"
	>
		<header class="mb-5 text-center sm:mb-7">
			<h2 class="font-display text-3xl tracking-wide text-bone sm:text-4xl md:text-5xl">
				Choose a Perk
			</h2>
			<p class="text-md text-ash">Click a Perk to add to you draft</p>
		</header>

		{#if arena.battle.error}
			<div class="mb-4 text-center">
				<Notice variant="danger">{arena.battle.error}</Notice>
			</div>
		{/if}

		<div
			class="flex w-full max-w-6xl flex-wrap items-stretch justify-center gap-5 sm:gap-6 md:gap-8"
		>
			{#each arena.draft.options as perk, i (`${arena.draft.rerolls_left}-${perk.perk_id}`)}
				<button
					type="button"
					disabled={!connected}
					onclick={() => arena.selectPerk(perk.perk_id)}
					style="--i: {i}"
					class={[
						'perk-choice group flex w-56 cursor-pointer flex-col items-center transition duration-100 focus-visible:outline-none disabled:cursor-not-allowed disabled:opacity-50 sm:w-52 md:w-60 lg:w-72',
						'hover:-translate-y-1 hover:scale-[1.02] focus-visible:-translate-y-2 focus-visible:scale-[1.02] active:scale-100',
						RARITY_GLOW[perk.rarity]
					]}
				>
					<div class="w-full" style:aspect-ratio="13 / 21">
						<PerkFace {perk} />
					</div>
					<span
						class="text-bold mt-2 font-display text-2xl tracking-wider text-secondary transition-colors group-hover:text-warning-light group-focus-visible:text-warning-light"
					>
						Take
					</span>
				</button>
			{/each}
		</div>

		<div class="mt-6 flex flex-wrap items-center justify-center gap-3 sm:mt-8">
			<Button
				variant="warning"
				outline
				size="md"
				disabled={!connected || arena.draft.rerolls_left <= 0}
				onclick={() => arena.rerollPerks()}
			>
				Reroll ({arena.draft.rerolls_left} left)
			</Button>
			<Button
				variant="secondary"
				outline
				size="md"
				disabled={!connected}
				onclick={() => arena.skipPerk()}
			>
				Skip
			</Button>
		</div>
	</div>
{/if}

<style>
	@keyframes pop-in {
		from {
			opacity: 0;
			transform: translateY(24px) scale(0.92);
		}
	}

	.perk-choice {
		animation: pop-in 0.3s cubic-bezier(0.34, 1.56, 0.64, 1) backwards;
		animation-delay: calc(var(--i) * 70ms);
	}

	@media (prefers-reduced-motion: reduce) {
		.perk-choice {
			animation: none;
		}
	}
</style>
