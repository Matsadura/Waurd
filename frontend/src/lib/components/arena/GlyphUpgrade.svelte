<script lang="ts">
	import { onMount } from 'svelte';
	import { fade, fly } from 'svelte/transition';
	import GlyphFace from '#lib/components/arena/GlyphFace.svelte';
	import type { ServerGlyph } from '#lib/utils/battleSocket.svelte.ts';
	import { cubicIn, cubicOut } from 'svelte/easing';

	let {
		before,
		after,
		ondone
	}: {
		before: ServerGlyph;
		after: ServerGlyph;
		ondone: () => void;
	} = $props();

	let applied = $state(false);
	let visible = $state(true);
	const current = $derived(applied ? after : before);

	const effectChange = $derived.by(() => {
		return after.effect_value - before.effect_value;
	});

	function handleKeydown(event: KeyboardEvent) {
		if (event.key === 'Escape' || event.key === 'Enter' || event.key === ' ') {
			event.preventDefault();
			visible = false;
		}
	}

	onMount(() => {
		const applyTimer = setTimeout(() => {
			applied = true;
		}, 320);

		const closeTimer = setTimeout(() => {
			visible = false;
		}, 1650);

		return () => {
			clearTimeout(applyTimer);
			clearTimeout(closeTimer);
		};
	});
</script>

<svelte:window onkeydown={handleKeydown} />

{#if visible}
	<div
		role="dialog"
		aria-modal="true"
		aria-label="Glyph upgraded"
		tabindex="-1"
		onclick={() => {
			visible = false;
		}}
		onkeydown={handleKeydown}
		in:fade={{ duration: 220 }}
		out:fade={{ duration: 320 }}
		onoutroend={ondone}
		class="fixed inset-0 z-60 flex cursor-pointer flex-col items-center justify-center bg-ink-950/75 px-4 font-body text-bone select-none"
	>
		<div
			class={['w-52 sm:w-64 md:w-72', applied && 'pulse']}
			in:fly={{ y: 240, duration: 260, easing: cubicOut }}
			out:fly={{ y: 200, duration: 320, easing: cubicIn }}
		>
			<GlyphFace glyph={current} animate />
		</div>

		<ul class="mt-6 flex min-h-10 flex-wrap items-center justify-center gap-2">
			{#if effectChange}
				<li
					class={[
						'border bg-ink-900/95 px-3.5 py-1 font-body text-xl capitalize',
						effectChange < 0
							? 'border-danger-light text-danger-light'
							: 'border-warning-light text-warning-light'
					]}
				>
					{effectChange > 0 ? '+' : ''}{effectChange}
				</li>
			{/if}
		</ul>
	</div>
{/if}
