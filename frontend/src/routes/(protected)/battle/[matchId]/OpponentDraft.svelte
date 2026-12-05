<script lang="ts">
	import GlyphFace from '#lib/components/arena/GlyphFace.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import { getArena } from '#lib/utils/arena.svelte.ts';

	let { name }: { name: string } = $props();

	const arena = getArena();
</script>

<div class="draft-wrap mx-auto w-full max-w-7xl px-3 md:px-4">
	<Frame variant="double-border" class="live-frame flex flex-col items-center gap-3 py-4 sm:py-5">
		<div class="flex items-center gap-2 text-sm tracking-wider uppercase">
			<p class="text-base">
				{arena.opponentDraft
					? `${name} is sharpening his sword...`
					: `Beyond the Wall, ${name} is thinking...`}
			</p>
		</div>

		<div
			class="flex min-h-36 w-full flex-wrap items-center justify-center gap-2 sm:min-h-40 sm:gap-2.5 lg:min-h-48 xl:min-h-52"
			aria-hidden="true"
		>
			{#if arena.opponentDraft.length === 0}
				<p class="font-display text-lg text-ash/75 italic sm:text-xl">
					Winter is coming. So is your Doom Word...
				</p>
			{:else}
				{#each arena.opponentDraft as glyph}
					<div class="w-20 border border-secondary/70 sm:w-24 lg:w-28 xl:w-32">
						<GlyphFace {glyph} />
					</div>
				{/each}
			{/if}
		</div>
	</Frame>
</div>

<style>
	.draft-wrap :global(.live-frame) {
		border-color: color-mix(in srgb, var(--color-warning-light) 65%, transparent);
		outline-color: color-mix(in srgb, var(--color-warning-light) 30%, transparent);
		animation: live-border-glow 3s ease-in-out infinite;
	}

	@keyframes live-border-glow {
		0%,
		100% {
			border-color: color-mix(in srgb, var(--color-bronze) 65%, transparent);
			outline-color: color-mix(in srgb, var(--color-bronze) 30%, transparent);
			box-shadow:
				0 0 12px color-mix(in srgb, var(--color-primary-light) 18%, transparent),
				inset 0 0 18px color-mix(in srgb, var(--color-warning-light) 6%, transparent);
		}
		50% {
			border-color: color-mix(in srgb, var(--color-warning-light) 70%, transparent);
			outline-color: color-mix(in srgb, var(--color-warning-light) 45%, transparent);
			box-shadow:
				0 0 14px color-mix(in srgb, var(--color-warning-light) 35%, transparent),
				inset 0 0 20px color-mix(in srgb, var(--color-warning-light) 14%, transparent);
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.draft-wrap :global(.live-frame) {
			animation: none;
		}
	}
</style>
