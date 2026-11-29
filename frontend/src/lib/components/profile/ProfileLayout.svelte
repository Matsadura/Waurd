<script lang="ts">
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Tabs from '#lib/components/ui/Tabs.svelte';
	import Presence from '#lib/components/ui/Presence.svelte';
	import type { Snippet } from 'svelte';

	type Props = {
		player: {
			username: string;
			level: number;
			avatarUrl?: string | null;
			online?: boolean | null;
			actions?: Snippet;
		};
		tabs: { label: string; href: string }[];
		match?: 'exact' | 'prefix';
		children: Snippet;
	};

	let { player, tabs, match = 'exact', actions, children }: Props = $props();
</script>

<div class="mx-auto w-full max-w-5xl px-3 py-6 font-body text-bone sm:px-4">
	<Frame class="fade-in">
		<header class="flex flex-wrap items-center justify-between gap-x-8 gap-y-5">
			<div class="flex min-w-0 items-center gap-5">
				<Avatar
					name={player.username}
					src={player.avatarUrl ?? undefined}
					alt=""
					class="size-16 shrink-0 sm:size-20 sm:text-4xl"
				/>

				<div class="min-w-0">
					<h1 class="text-2xl wrap-break-word sm:text-3xl">
						{player.username}
					</h1>

					<p class="text-lg text-ash">
						Level {player.level}
					</p>

					{#if player.online !== null && player.online !== undefined}
						<Presence online={player.online} />
					{/if}
				</div>
			</div>

			<Tabs items={tabs} {match} label="Profile sections" class="text-lg" />
		</header>

		{#if actions}
			<div class="mt-4 flex flex-wrap items-center gap-2">
				{@render actions()}
			</div>
		{/if}

		<Divider class="my-6" />

		{@render children()}
	</Frame>
</div>
