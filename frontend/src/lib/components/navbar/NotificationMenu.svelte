<script lang="ts">
	import { invalidate } from '$app/navigation';
	import { APIFetch } from '#lib/utils/APIFetch.ts';
	import type { NotificationSummary } from '#lib/types/notification.ts';

	let {
		open = $bindable(false),
		notifications,
		ontoggle
	}: {
		open?: boolean;
		notifications: NotificationSummary;
		ontoggle: () => void;
	} = $props();

	let menuControls: HTMLDivElement;

	function closeMenu() {
		open = false;
	}

	function handleDocumentClick(event: MouseEvent) {
		if (open && event.target instanceof Node && !menuControls.contains(event.target)) {
			closeMenu();
		}
	}

	// Opening the menu counts as seeing them; one that arrives later stays unread
	async function toggle() {
		ontoggle();
		const newest = notifications.items[0];
		if (open && notifications.unread > 0 && newest) {
			const response = await APIFetch('POST', '/notifications/read', { up_to: newest.id });
			if (response.ok) {
				await invalidate('app:social');
			}
		}
	}
</script>

<svelte:document onclick={handleDocumentClick} />

<div bind:this={menuControls} class="relative shrink-0">
	<button
		type="button"
		aria-label={notifications.unread > 0
			? `Notifications, ${notifications.unread} unread`
			: 'Notifications'}
		aria-expanded={open}
		class="relative flex size-9 shrink-0 items-center justify-center
			rounded-md text-text-primary/80 transition-colors
			hover:text-accent sm:size-10"
		onclick={toggle}
	>
		<svg
			viewBox="0 0 24 24"
			class="size-5"
			fill="none"
			stroke="currentColor"
			stroke-width="1.8"
			stroke-linecap="round"
			stroke-linejoin="round"
			aria-hidden="true"
		>
			<path d="M18 8a6 6 0 0 0-12 0c0 7-3 7-3 9h18c0-2-3-2-3-9" />
			<path d="M10 21h4" />
		</svg>
		{#if notifications.unread > 0}
			<span class="absolute top-2 right-2 size-1.5 rounded-full bg-accent-red" aria-hidden="true"
			></span>
		{/if}
	</button>

	{#if open}
		<div
			class="absolute top-full right-0 z-70 mt-3 w-72 border border-bronze/50 bg-ink-900
				[background-image:var(--grain)] py-2 font-body text-bone shadow-2xl shadow-black/60"
		>
			{#each notifications.items as item (item.id)}
				<a href={item.href} class="row justify-start py-2" onclick={closeMenu}>
					<span
						class={[
							'size-1.5 shrink-0 rounded-full',
							item.unread ? 'bg-accent-red' : 'bg-transparent'
						]}
						aria-hidden="true"
					></span>
					<span>{item.text}</span>
				</a>
			{:else}
				<p class="px-4 py-2 text-ash italic">Nothing new.</p>
			{/each}
		</div>
	{/if}
</div>
