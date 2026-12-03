<script lang="ts">
	import type { Snippet } from 'svelte';
	import Button from './Button.svelte';
	import Frame from './Frame.svelte';

	type Props = {
		open: boolean;
		title: string;
		message: string;
		cancelLabel?: string;
		loading?: boolean;
		oncancel: () => void;
		children: Snippet;
	};

	let {
		open,
		title,
		message,
		cancelLabel = 'Cancel',
		loading = false,
		oncancel,
		children
	}: Props = $props();

	function handleKeydown(event: KeyboardEvent) {
		if (open && !loading && event.key === 'Escape') {
			oncancel();
		}
	}

	function handleBackdropClick(event: MouseEvent) {
		if (!loading && event.target === event.currentTarget) {
			oncancel();
		}
	}
</script>

<svelte:window onkeydown={handleKeydown} />

{#if open}
	<div
		class="fixed inset-0 z-60 flex items-center justify-center bg-ink-950/80 p-4 font-body text-bone"
		role="presentation"
		onclick={handleBackdropClick}
	>
		<Frame variant="torn" role="dialog" aria-modal="true" class="w-full max-w-md text-center">
			<h2 class="font-display text-2xl text-bone sm:text-3xl">
				{title}
			</h2>
			<p class="mt-3 text-lg text-ash">{message}</p>
			<div class="mt-6 flex flex-wrap items-center justify-center gap-3">
				<Button variant="secondary" outline size="md" disabled={loading} onclick={oncancel}>
					{cancelLabel}
				</Button>
				{@render children()}
			</div>
		</Frame>
	</div>
{/if}
