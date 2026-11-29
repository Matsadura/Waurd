<script lang="ts">
	import ProfileLayout from '#lib/components/profile/ProfileLayout.svelte';
	import type { LayoutProps } from './$types';

	let { data, children }: LayoutProps = $props();

	const tabs = $derived([
		{ label: 'Overview', href: `/players/${data.player.id}` },
		{ label: 'Duels', href: `/players/${data.player.id}/history` },
		{ label: 'Achievements', href: `/players/${data.player.id}/achievements` }
	]);
</script>

<ProfileLayout player={data.player} {tabs} match="prefix" {children} />
