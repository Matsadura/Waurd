<script lang="ts">
	import Avatar from '#lib/components/ui/Avatar.svelte';

	export type TopPlayerCard = {
		rank: 1 | 2 | 3;
		userId: string;
		username: string;
		avatarUrl: string | null;
		value: string;
		valueLabel: string;
		matchesPlayed: number;
		isCurrentUser: boolean;
		href: string;
	};

	let { items }: { items: TopPlayerCard[] } = $props();

	const cardStyle: Record<
		1 | 2 | 3,
		{
			order: string;
			frame: string;
			avatar: string;
			pill: string;
			value: string;
			rankText: string;
		}
	> = {
		1: {
			order: 'order-1 md:order-2 md:mb-4',
			frame:
				'border-warning-light/70! bg-ink-800/75 shadow-[0_0_24px_-8px_rgba(214,179,106,0.3)] hover:border-warning-light!',
			avatar: 'size-16 text-3xl sm:size-18 sm:text-4xl outline-warning-light!',
			pill: 'border-warning-light/45 bg-warning/25 text-warning-light',
			value: 'text-warning-light',
			rankText: 'text-warning-light'
		},
		2: {
			order: 'order-2 md:order-1',
			frame: 'bg-ink-900/55 hover:border-bronze!',
			avatar: 'size-14 text-2xl sm:size-16 sm:text-3xl outline-[#c8d0d8]!',
			pill: 'border-bronze/35 bg-ink-900/80 text-ash',
			value: 'text-bone',
			rankText: 'text-[#c8d0d8]'
		},
		3: {
			order: 'order-3 md:order-3',
			frame: 'bg-ink-900/55 hover:border-bronze!',
			avatar: 'size-14 text-2xl sm:size-16 sm:text-3xl outline-primary-light!',
			pill: 'border-bronze/35 bg-ink-900/80 text-ash',
			value: 'text-bone',
			rankText: 'text-primary-light'
		}
	};
</script>

<section aria-label="Top three duelists" class="py-2">
	<ol
		class={[
			'grid grid-cols-1 gap-4 md:items-end',
			items.length === 3
				? 'md:grid-cols-3'
				: items.length === 2
					? 'mx-auto max-w-2xl md:grid-cols-2'
					: 'mx-auto max-w-sm'
		]}
	>
		{#each items as player (player.userId)}
			{@const style = cardStyle[player.rank]}
			<li class={['min-w-0', style.order]}>
				<a
					href={player.href}
					data-variant="double-border"
					class={[
						'frame group flex flex-col items-center px-5 pt-6 pb-5 text-center transition-all duration-150 hover:-translate-y-0.5 hover:bg-primary/15 focus-visible:ring-1 focus-visible:ring-bone focus-visible:outline-none',
						style.frame,
						player.isCurrentUser && 'bg-bronze/15'
					]}
				>
					<Avatar
						name={player.username}
						src={player.avatarUrl ?? undefined}
						alt=""
						class={style.avatar}
					/>

					<h2 class="mt-4 max-w-full truncate font-display text-xl text-bone sm:text-2xl">
						{player.username}
						{#if player.isCurrentUser}
							<span class="font-body text-sm text-ash">(you)</span>
						{/if}
					</h2>

					<span
						class={['mt-2 inline-block rounded-full border px-3 py-0.5 text-sm italic', style.pill]}
					>
						{player.matchesPlayed}
						{player.matchesPlayed === 1 ? 'duel' : 'duels'}
					</span>

					<div
						class="mt-5 flex w-full items-baseline justify-between gap-3 border-t border-bronze/25 pt-3"
					>
						<span class="text-left text-sm text-ash">
							{player.valueLabel}
							<strong
								class={[
									'ml-1 font-display text-lg font-normal tabular-nums sm:text-xl',
									style.value
								]}
							>
								{player.value}
							</strong>
						</span>

						<span class="text-right text-sm text-ash">
							Rank
							<strong
								class={[
									'ml-1 font-display text-lg font-normal tabular-nums sm:text-xl',
									style.rankText
								]}
							>
								#{player.rank}
							</strong>
						</span>
					</div>
				</a>
			</li>
		{/each}
	</ol>
</section>
