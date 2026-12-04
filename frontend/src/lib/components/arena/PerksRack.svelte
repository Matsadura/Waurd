<script lang="ts">
	import PerkFace from '#lib/components/arena/PerkFace.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import { FEEL, getArena } from '#lib/utils/arena.svelte.ts';
	import { fly } from 'svelte/transition';
	import { cubicInOut } from 'svelte/easing';

	let scrollContainer = $state<HTMLElement | undefined>(undefined);

	let isLeftActive = $state(false);
	let isRightActive = $state(false);

	let arena = getArena();

	function scrollLeft() {
		isLeftActive = true;
		scrollContainer?.scrollBy({
			left: -scrollContainer.clientWidth,
			behavior: 'smooth'
		});
	}

	function scrollRight() {
		isRightActive = true;
		scrollContainer?.scrollBy({
			left: scrollContainer.clientWidth,
			behavior: 'smooth'
		});
	}
</script>

<div
	transition:fly={{ y: '100%', duration: 300, easing: cubicInOut }}
	class="absolute inset-0 z-10 flex flex-col items-center bg-ink-950/90 font-body text-bone"
>
	<h2
		class="mt-14 mb-4 px-4 text-center font-display text-2xl text-bone sm:text-3xl md:mt-20 md:text-4xl"
	>
		Drag and drop a glyph onto a Perk to use
	</h2>

	<div
		class="grid min-h-0 w-full flex-1 grid-cols-1 grid-rows-[minmax(0,1fr)_auto] gap-3 px-3 sm:px-5 md:grid-cols-[minmax(0,1fr)_auto] md:grid-rows-1 md:items-center md:gap-6 md:pr-20 md:pl-40"
	>
		<!-- Perks carousel -->
		{#if arena.perks.length === 0}
			<div
				class="flex h-full min-h-0 flex-col items-center justify-center border-y border-bronze/30 px-4 text-center"
			>
				<p class="font-display text-3xl text-ash">No perks yet</p>
				<p class="mt-2 text-lg text-ash/80">Cast a word to draft your first perk.</p>
			</div>
		{:else}
			<div class="flex h-full min-h-0 min-w-0 items-center gap-2 overflow-hidden sm:gap-3">
				<button
					type="button"
					onclick={scrollLeft}
					onanimationend={() => (isLeftActive = false)}
					class="flex shrink-0 cursor-pointer text-3xl text-ash transition-colors select-none hover:text-warning-light md:text-5xl"
					class:click-animation={isLeftActive}
					style="--dir: -12px;"
				>
					◁
				</button>

				<div
					bind:this={scrollContainer}
					class="flex h-full min-w-0 flex-1 snap-x snap-mandatory gap-6 overflow-x-auto border-y border-bronze/30 p-4 select-none md:gap-8 md:p-8"
				>
					{#each arena.perks as perk, i (perk.instance_id)}
						<div
							class={[
								'flex h-full shrink-0 snap-center items-center justify-center text-4xl first:ml-auto last:mr-auto',
								arena.overIndex === i ? 'suspanse-pulse' : ''
							]}
							{@attach arena.perkEl(i)}
						>
							<PerkFace {perk} />
						</div>
					{/each}
				</div>

				<button
					type="button"
					onclick={scrollRight}
					onanimationend={() => (isRightActive = false)}
					class="flex shrink-0 cursor-pointer text-3xl text-ash transition-colors select-none hover:text-warning-light md:text-5xl"
					class:click-animation={isRightActive}
					style="--dir: 12px;"
				>
					▷
				</button>
			</div>
		{/if}

		<Button
			variant="secondary"
			outline
			size="lg"
			class="mb-2 justify-self-center md:mb-4 md:self-end"
			onclick={() => {
				arena.currentView = 'slots';
			}}
		>
			Back
		</Button>
	</div>

	<div
		class={['pointer-events-none invisible touch-none', FEEL.CardWidth]}
		style:aspect-ratio={FEEL.glyphAspectRatio}
	></div>
</div>

<style>
	.click-animation {
		animation: spring 0.2s cubic-bezier(0.34, 1.56, 0.64, 1);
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
</style>
