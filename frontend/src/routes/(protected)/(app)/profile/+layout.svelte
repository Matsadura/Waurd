<script lang="ts">
	import ProfileLayout from '#lib/components/profile/ProfileLayout.svelte';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();

	const tabs = [
		{ label: 'Overview', href: '/profile' },
		{ label: 'Duels', href: '/profile/history' },
		{ label: 'Friends', href: '/profile/friends' },
		{ label: 'Achievements', href: '/profile/achievements' },
		{ label: 'Perks', href: '/profile/perks' }
	];
</script>

<ProfileLayout player={data.profile} {tabs} match="prefix" {children} />
