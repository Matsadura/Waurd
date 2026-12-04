<script lang="ts">
	import { device } from '#lib/components/arena/device.svelte.ts';
	import PerkFace from '#lib/components/arena/PerkFace.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import { FEEL, getArena } from '#lib/utils/arena.svelte.ts';
	import { cubicInOut } from 'svelte/easing';
	import { fly } from 'svelte/transition';

	const arena = getArena();

	let pageIndex = $state(0);
	let isLeftActive = $state(false);
	let isRightActive = $state(false);

	const perPage = $derived(device.isMobile ? 1 : 3);
	const totalPages = $derived(Math.max(1, Math.ceil(arena.perks.length / perPage)));
	const currentPage = $derived(Math.min(pageIndex, totalPages - 1));
	const startIndex = $derived(currentPage * perPage);
	const visiblePerks = $derived(arena.perks.slice(startIndex, startIndex + perPage));

	function prevPage() {
		if (currentPage > 0) {
			isLeftActive = true;
			pageIndex = currentPage - 1;
		}
	}

	function nextPage() {
		if (currentPage < totalPages - 1) {
			isRightActive = true;
			pageIndex = currentPage + 1;
		}
	}
</script>

<div
	transition:fly={{ y: '100%', duration: 300, easing: cubicInOut }}
	class="absolute inset-0 z-10 flex flex-col items-center bg-ink-950/90 font-body text-bone"
>
	<h2
		class="mt-10 mb-3 px-4 text-center font-display text-2xl text-bone sm:text-3xl md:mt-14 md:text-4xl"
	>
		Drag and drop a glyph onto a Perk to use
	</h2>

	{#if arena.battle.error}
		{#key arena.battle.error}
			<div class="error-flicker mb-2 shrink-0 px-4 text-center">
				<Notice variant="danger">{arena.battle.error}</Notice>
			</div>
		{/key}
	{/if}

	<div
		class="grid min-h-0 w-full flex-1 grid-cols-1 grid-rows-[minmax(0,1fr)_auto] gap-3 px-3 sm:px-6 md:grid-cols-[7rem_minmax(0,1fr)_7rem] md:grid-rows-1 md:items-center md:gap-6 md:px-10 lg:px-16"
	>
		<div class="hidden md:block" aria-hidden="true"></div>
		<!-- Perks pages -->
		{#if arena.perks.length === 0}
			<div
				class="flex h-full min-h-0 flex-col items-center justify-center border-y border-bronze/30 px-4 text-center"
			>
				<p class="font-display text-3xl text-ash">No perks yet</p>
				<p class="mt-2 text-lg text-ash/80">Cast a word to draft your first perk.</p>
			</div>
		{:else}
			<div class="flex h-full min-h-0 min-w-0 flex-col items-center gap-2">
				<div class="flex min-h-0 w-full flex-1 items-center gap-2 sm:gap-4">
					{#if totalPages > 1}
						<button
							type="button"
							aria-label="Previous perks"
							disabled={currentPage === 0}
							onclick={prevPage}
							onanimationend={() => {
								isLeftActive = false;
							}}
							class="flex shrink-0 cursor-pointer text-3xl text-ash transition-colors select-none hover:text-warning-light disabled:cursor-not-allowed disabled:opacity-25 md:text-5xl"
							class:click-animation={isLeftActive}
							style="--dir: -12px;"
						>
							◁
						</button>
					{/if}

					<div
						class="rack-stage flex h-full min-h-0 min-w-0 flex-1 items-center justify-center gap-(--gap) border-y border-bronze/30 p-3 select-none md:p-6"
						style="--cols: {perPage};"
					>
						{#each visiblePerks as perk, offset (perk.instance_id)}
							{@const index = startIndex + offset}
							<div
								class={[
									'fade-in perk-slot flex shrink-0 items-center justify-center',
									arena.overIndex === index ? 'suspanse-pulse' : ''
								]}
								{@attach arena.perkEl(index)}
							>
								<PerkFace {perk} className="w-full" />
							</div>
						{/each}
					</div>

					{#if totalPages > 1}
						<button
							type="button"
							aria-label="Next perks"
							disabled={currentPage >= totalPages - 1}
							onclick={nextPage}
							onanimationend={() => {
								isRightActive = false;
							}}
							class="flex shrink-0 cursor-pointer text-3xl text-ash transition-colors select-none hover:text-warning-light disabled:cursor-not-allowed disabled:opacity-25 md:text-5xl"
							class:click-animation={isRightActive}
							style="--dir: 12px;"
						>
							▷
						</button>
					{/if}
				</div>

				{#if totalPages > 1}
					<p class="shrink-0 text-sm text-ash tabular-nums">
						{currentPage + 1} / {totalPages}
					</p>
				{/if}
			</div>
		{/if}

		<Button
			variant="secondary"
			outline
			size="lg"
			class="mb-2 justify-self-center md:mb-4 md:self-end md:justify-self-end"
			onclick={() => {
				arena.currentView = 'slots';
			}}
		>
			Back
		</Button>
	</div>

	<div
		class={['pointer-events-none invisible shrink-0 touch-none', FEEL.CardWidth]}
		style:aspect-ratio={FEEL.glyphAspectRatio}
	></div>
</div>

<style>
	.rack-stage {
		container-type: size;
		--gap: 1.25rem;
	}

	@media (min-width: 768px) {
		.rack-stage {
			--gap: 2rem;
		}
	}

	.perk-slot {
		width: min(
			calc((100cqw - (var(--cols) - 1) * var(--gap)) / var(--cols)),
			calc(100cqh * 13 / 21),
			320px
		);
		aspect-ratio: 13 / 21;
	}

	.click-animation {
		animation: spring 0.2s cubic-bezier(0.34, 1.56, 0.64, 1);
	}

	.error-flicker {
		animation: error-flicker 450ms ease-in-out;
	}

	@keyframes error-flicker {
		0%,
		50%,
		100% {
			opacity: 1;
		}
		25%,
		75% {
			opacity: 0.15;
		}
	}

	@keyframes spring {
		0%,
		100% {
			transform: scale(1) translateX(0);
		}
		40% {
			transform: scale(0.65) translateX(var(--dir));
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.error-flicker {
			animation: none;
		}
	}
</style>
