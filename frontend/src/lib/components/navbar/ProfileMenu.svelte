<script lang="ts">
	import { APIFetch } from '#lib/utils/APIFetch.ts';
	import { goto, refreshAll } from '$app/navigation';
	import Avatar from '../ui/Avatar.svelte';
	import Divider from '../ui/Divider.svelte';

	let {
		open = $bindable(false),
		username,
		avatarUrl,
		gameMaster = false,
		ontoggle
	}: {
		open?: boolean;
		username: string;
		avatarUrl?: string; // without one the Avatar shows the default
		gameMaster?: boolean;
		ontoggle: () => void;
	} = $props();

	let profileControls: HTMLDivElement;

	const menuLinks = $derived([
		{ href: '/profile', label: 'Profile' },
		{ href: '/inbox', label: 'Inbox' },
		{ href: '/settings', label: 'Settings' },
		...(gameMaster ? [{ href: '/admin', label: 'Admin' }] : [])
	]);

	function closeMenu() {
		open = false;
	}

	function handleDocumentClick(event: MouseEvent) {
		if (!open || !profileControls) {
			return;
		}

		if (event.target instanceof Node && !profileControls.contains(event.target)) {
			closeMenu();
		}
	}
	async function logout() {
		await APIFetch('POST', '/auth/logout');
		await refreshAll();
		await goto('/login');
	}
</script>

<svelte:document onclick={handleDocumentClick} />

<div bind:this={profileControls} class="relative shrink-0">
	<button
		type="button"
		aria-label="Open profile menu"
		aria-expanded={open}
		class="group flex items-center gap-2 rounded-md py-2
			text-text-primary/80 transition-colors hover:text-accent sm:gap-2"
		onclick={ontoggle}
	>
		<!-- Username -->
		<span class="hidden max-w-32 truncate text-base sm:block">
			{username}
		</span>

		<!-- Avatar -->
		<Avatar name={username} src={avatarUrl} class="size-8 text-lg outline-offset-2" />

		<!-- Dropdown arrow -->
		<svg
			viewBox="0 0 24 24"
			class={`size-4 shrink-0 transition-transform duration-200
				${open ? 'rotate-180' : ''}`}
			fill="none"
			stroke="currentColor"
			stroke-width="2"
			stroke-linecap="round"
			stroke-linejoin="round"
			aria-hidden="true"
		>
			<path d="m6 9 6 6 6-6" />
		</svg>
	</button>

	{#if open}
		<div
			class="absolute top-full right-0 z-70 mt-3 w-52 border border-bronze/50 bg-ink-900
				[background-image:var(--grain)] py-2 font-body text-lg text-bone shadow-2xl shadow-black/60"
		>
			{#each menuLinks as link (link.href)}
				<a href={link.href} class="row py-2" onclick={closeMenu}>{link.label}</a>
			{/each}

			<Divider class="my-2" />

			<button
				type="button"
				class="row w-full py-2 text-left text-danger-light hover:bg-danger hover:text-bone"
				onclick={logout}
			>
				Log out
			</button>
		</div>
	{/if}
</div>
