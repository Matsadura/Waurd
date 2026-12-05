<script lang="ts">
	import { page } from '$app/state';
	import SearchBar from './SearchBar.svelte';
	import ProfileMenu from './ProfileMenu.svelte';
	import MobileNav from './MobileNav.svelte';
	import NotificationMenu from './NotificationMenu.svelte';
	import type { NotificationSummary } from '#lib/types/notification.ts';
	import Button from '../ui/Button.svelte';

	let {
		user,
		avatarUrl,
		notifications
	}: { user: App.User | null; avatarUrl?: string; notifications: NotificationSummary } = $props();

	const navLinks = [
		{ href: '/play', label: 'PLAY', icon: 'gamepad-2' },
		{ href: '/guide', label: 'GUIDE', icon: 'book-open' },
		{ href: '/leaderboard', label: 'LEADERBOARD', icon: 'trophy' }
	];

	let mobileMenuOpen = $state(false);
	let profileMenuOpen = $state(false);
	let notificationsOpen = $state(false);
	const username = $derived(user?.username ?? '');
	const gameMaster = $derived(user?.role === 'GAME_MASTER');

	function openMobileMenu() {
		profileMenuOpen = false;
		notificationsOpen = false;
		mobileMenuOpen = true;
	}

	function toggleProfileMenu() {
		mobileMenuOpen = false;
		notificationsOpen = false;
		profileMenuOpen = !profileMenuOpen;
	}

	function toggleNotifications() {
		mobileMenuOpen = false;
		profileMenuOpen = false;
		notificationsOpen = !notificationsOpen;
	}

	function closeMenus() {
		mobileMenuOpen = false;
		profileMenuOpen = false;
		notificationsOpen = false;
	}

	function handleKeydown(event: KeyboardEvent) {
		if (event.key === 'Escape') {
			closeMenus();
		}
	}
</script>

<svelte:window onkeydown={handleKeydown} />

<nav
	class="sticky top-0 z-50 w-full min-w-0 border-b border-bronze/30
		bg-ink-900/95 [background-image:var(--grain)] backdrop-blur-sm"
	aria-label="Main navigation"
>
	<div
		class="mx-auto flex min-w-0 items-center justify-between gap-3 px-3 py-3 sm:px-2 lg:container lg:px-4"
	>
		<div class="flex min-w-0 shrink-0 items-center gap-3 lg:gap-6">
			<!-- Mobile hamburger -->
			<button
				type="button"
				class="flex size-10 shrink-0 items-center justify-center rounded-md
					text-text-primary transition-colors hover:bg-white/10 md:hidden"
				aria-label="Open navigation menu"
				aria-expanded={mobileMenuOpen}
				aria-controls="mobile-navigation"
				onclick={openMobileMenu}
			>
				<svg
					viewBox="0 0 24 24"
					class="size-6"
					fill="none"
					stroke="currentColor"
					stroke-width="2"
					stroke-linecap="round"
				>
					<path d="M4 7h16M4 12h16M4 17h16" />
				</svg>
			</button>

			<!-- <WaurdLogo href="/play" size="small" /> -->
			<Button class="font-serif font-bold" href="/" variant="info">WAURD</Button>

			<!-- Desktop navigation -->
			<div class="hidden shrink-0 items-center gap-3 md:flex lg:gap-6">
				{#each navLinks as link (link.href)}
					<a
						href={link.href}
						aria-current={page.url.pathname === link.href ? 'page' : undefined}
						class="desktop-nav-link relative py-2 text-lg text-text-primary
							transition-colors hover:text-accent lg:text-xl"
					>
						{link.label}
					</a>
				{/each}
			</div>
		</div>

		<div class="flex shrink-0 items-center gap-2">
			<div class="hidden md:block">
				<SearchBar />
			</div>

			<NotificationMenu
				bind:open={notificationsOpen}
				{notifications}
				ontoggle={toggleNotifications}
			/>

			<ProfileMenu
				bind:open={profileMenuOpen}
				{username}
				{avatarUrl}
				{gameMaster}
				ontoggle={toggleProfileMenu}
			/>
		</div>
	</div>
</nav>

<MobileNav bind:open={mobileMenuOpen} {navLinks} />

<style>
	.desktop-nav-link[aria-current='page'] {
		color: var(--color-primary-light);
	}

	.desktop-nav-link[aria-current='page']::before {
		content: '';
		position: absolute;
		top: -0.75rem;
		left: 50%;
		transform: translateX(-50%);
		border-top: 0.5rem solid var(--color-primary-light);
		border-left: 0.4rem solid transparent;
		border-right: 0.4rem solid transparent;
	}
</style>
