<script lang="ts">
	import Avatar from '#lib/components/ui/Avatar.svelte';

	type EffectName = 'defense' | 'weak' | 'vulnerable';
	type Effect = { name: EffectName; amount: number };

	const EFFECT_COLOR: Record<EffectName, string> = {
		defense: 'border-info-light/50 text-info-light',
		vulnerable: 'border-danger-light/50 text-danger-light',
		weak: 'border-warning-light/50 text-warning-light'
	};

	const pad = (n: number) => String(n).padStart(2, '0');

	let {
		name,
		avatar,
		label,
		hp,
		maxHp = 100,
		timeLeft,
		graceSeconds = null,
		defense = 0,
		statuses = {},
		side = 'right',
		isTurn = false
	}: {
		name: string;
		avatar?: string;
		label: 'You' | 'Opponent';
		hp: number;
		maxHp?: number;
		timeLeft: number;
		graceSeconds?: number | null;
		defense?: number;
		statuses?: Record<string, number>;
		side?: 'left' | 'right';
		isTurn?: boolean;
	} = $props();

	const mirrored = $derived(side === 'left');
	const seconds = $derived(Math.ceil(Math.max(0, timeLeft)));
	const timer = $derived(`${pad(Math.floor(seconds / 60))}:${pad(seconds % 60)}`);
	const healthBarPercentage = $derived(
		maxHp > 0 ? Math.max(0, Math.min(100, (hp / maxHp) * 100)) : 0
	);
	const effects = $derived.by(() => {
		const list: Effect[] = [];
		if (defense > 0) {
			list.push({ name: 'defense', amount: defense });
		}
		for (const [effectName, amount] of Object.entries(statuses)) {
			if (amount > 0 && (effectName === 'weak' || effectName === 'vulnerable')) {
				list.push({ name: effectName, amount });
			}
		}
		return list;
	});

	let prevHp: number | null = null;
	let changeId = 0;
	let hpChange = $state<{ id: number; delta: number } | null>(null);
	let shaking = $state(false);

	$effect(() => {
		const currentHp = hp;
		let timerId: ReturnType<typeof setTimeout> | undefined;

		if (prevHp !== null && currentHp !== prevHp) {
			const delta = currentHp - prevHp;
			changeId += 1;
			hpChange = { id: changeId, delta };

			if (delta < 0) {
				shaking = true;
				timerId = setTimeout(() => {
					shaking = false;
				}, 1020);
			}
		}
		prevHp = currentHp;

		return () => {
			if (timerId !== undefined) {
				clearTimeout(timerId);
			}
		};
	});
</script>

<section
	class={[
		'relative flex max-w-md min-w-0 flex-1 items-center gap-2 p-1 font-body text-bone md:gap-4 md:p-1.5',
		mirrored && 'flex-row-reverse'
	]}
>
	<div class="hidden shrink-0 flex-col items-center sm:flex">
		<Avatar {name} src={avatar} class="size-12 text-xl md:size-16 md:text-3xl" />
		<span
			class="relative -mt-2 border border-bronze/70 bg-ink-950 px-1.5 text-xs tracking-wider text-warning-light uppercase"
		>
			{label}
		</span>
	</div>

	<div class="flex min-w-0 flex-1 flex-col gap-1.5">
		<header class={['flex items-center justify-between gap-2', mirrored && 'flex-row-reverse']}>
			<h2
				class={[
					'truncate font-display text-base leading-tight sm:text-xl md:text-2xl',
					isTurn ? 'text-warning-light' : 'text-bone'
				]}
			>
				{name}
			</h2>

			<!-- Clock -->
			{#if graceSeconds !== null}
				<span
					class="active-clock-danger shrink-0 border border-danger-light bg-danger px-1.5 py-1 text-xs leading-none font-semibold whitespace-nowrap text-bone tabular-nums md:px-2.5 md:py-1.5 md:text-sm"
					role="status"
				>
					<span class="sm:hidden">Abandon {graceSeconds}s</span>
					<span class="hidden sm:inline">Abandon in {graceSeconds}s</span>
				</span>
			{:else}
				<span
					class={[
						'shrink-0 border px-2 py-0.5 text-sm leading-none font-semibold tabular-nums sm:text-base md:px-3 md:py-1.5 md:text-xl',
						isTurn
							? seconds > 60
								? 'active-clock border-warning-light bg-primary text-bone'
								: 'active-clock-danger border-danger-light bg-danger text-bone'
							: 'border-bronze/50 bg-ink-900/90 text-ash'
					]}
				>
					{timer}
				</span>
			{/if}
		</header>

		<div class="relative">
			<div
				class={[
					'grid h-5 w-full grid-cols-1 overflow-hidden border border-bronze/70 bg-ink-950 md:h-6',
					shaking && 'shake border-danger-light'
				]}
				role="meter"
				aria-label="Health"
				aria-valuemin={0}
				aria-valuemax={maxHp}
				aria-valuenow={hp}
			>
				<!-- Lagging damage trail -->
				<div
					class={[
						'col-start-1 row-start-1 bg-danger-light/50 transition-all delay-300 duration-700 ease-out motion-reduce:transition-none',
						mirrored && 'justify-self-end'
					]}
					style:width="{healthBarPercentage}%"
				></div>

				<!-- Current health -->
				<div
					class={[
						'col-start-1 row-start-1 bg-danger transition-all duration-300 ease-out motion-reduce:transition-none',
						mirrored ? 'justify-self-end' : ''
					]}
					style:width="{healthBarPercentage}%"
				></div>

				<!-- Ticks -->
				<div class="col-start-1 row-start-1 grid grid-cols-4 divide-x divide-ink-950/50">
					<span></span><span></span><span></span><span></span>
				</div>

				<!-- HP text -->
				<span
					class={[
						'col-start-1 row-start-1 self-center px-2 text-xs font-semibold whitespace-nowrap text-bone drop-shadow-sm md:text-sm',
						mirrored && 'justify-self-end'
					]}
				>
					{hp} / {maxHp}
				</span>
			</div>
		</div>

		<!-- Effects -->
		<ul
			class={[
				'flex min-h-5 flex-wrap items-center gap-1 text-xs md:gap-1.5 md:text-sm',
				mirrored && 'flex-row-reverse'
			]}
		>
			{#each effects as effect (effect.name)}
				<li
					class={[
						'badge-pop border bg-ink-950/80 px-1.5 py-0.5 capitalize',
						EFFECT_COLOR[effect.name]
					]}
				>
					{effect.amount}
					{effect.name}
				</li>
			{/each}
		</ul>
	</div>
	{#if hpChange !== null}
		{#key hpChange.id}
			<span
				class={[
					'hp-pop pointer-events-none absolute bottom-2 z-20 font-display text-xl font-bold text-shadow-md md:text-2xl',
					mirrored ? 'left-2' : 'right-2',
					hpChange.delta < 0
						? 'text-red-600 text-shadow-red-400'
						: 'text-green-200 text-shadow-green-400'
				]}
			>
				{hpChange.delta > 0 ? `+${hpChange.delta}` : hpChange.delta}
			</span>
		{/key}
	{/if}
</section>

<style>
	.shake {
		animation: horizontal-shaking 300ms ease-in-out;
	}

	@keyframes horizontal-shaking {
		0%,
		100% {
			transform: translateX(0);
		}
		25% {
			transform: translateX(6px);
		}
		50% {
			transform: translateX(-6px);
		}
		75% {
			transform: translateX(4px);
		}
	}

	.hp-pop {
		animation: hp-pop 1.5s cubic-bezier(0.22, 1, 0.36, 1) forwards;
	}

	@keyframes hp-pop {
		0% {
			opacity: 0;
			transform: translateY(6px) scale(0.75);
		}
		80% {
			opacity: 1;
			transform: translateY(-6px) scale(1.6);
		}
		100% {
			opacity: 0;
			transform: translateY(-30px) scale(0.95);
			visibility: hidden;
		}
	}

	.badge-pop {
		animation: badge-pop 220ms ease-out;
	}

	@keyframes badge-pop {
		from {
			opacity: 0;
			transform: scale(0.85);
		}
		to {
			opacity: 1;
			transform: scale(1);
		}
	}

	.active-clock {
		animation: active-clock 1.2s ease-in-out infinite alternate;
	}

	@keyframes active-clock {
		to {
			background-color: var(--color-ink-800);
			color: var(--color-warning-light);
		}
	}

	.active-clock-danger {
		animation: active-clock-danger 700ms ease-in-out infinite alternate;
	}

	@keyframes active-clock-danger {
		to {
			background-color: var(--color-ink-950);
			color: var(--color-danger-light);
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.shake,
		.hp-pop,
		.badge-pop,
		.active-clock,
		.active-clock-danger {
			animation: none;
		}
	}
</style>
