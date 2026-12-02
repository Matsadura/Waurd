<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import { refreshAll } from '$app/navigation';
	import { FEEL, getArena, setArena } from '#lib/utils/arena.svelte.ts';
	import './layout.css';

	import BattleResult from './BattleResult.svelte';
	import Slots from './Slots.svelte';
	import Hand from './Hand.svelte';
	import PileButton from './PileButton.svelte';
	import CastButton from './CastButton.svelte';
	import PassButton from './PassButton.svelte';
	import PerksRack from '#lib/components/arena/PerksRack.svelte';
	import PerksButton from './PerksButton.svelte';
	import PlayerHUD from './PlayerHUD.svelte';
	import TurnBanner from './TurnBanner.svelte';
	import GlyphsList from '#lib/components/arena/GlyphsList.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';

	let { data, form } = $props();

	setArena();
	const arena = getArena();

	$effect(() => {
		if (data.match.status === 'ACTIVE') {
			return arena.battle.connect(data.match.id);
		}
	});

	let showDebugInfo = $state(false);
	let abandoning = $state(false);
	const isBattleOver = $derived(
		arena.battle.aborted || (arena.battle.state !== null && arena.battle.state.winner !== null)
	);

	$effect(() => {
		if (data.match.status === 'ACTIVE' && isBattleOver) {
			const first = setTimeout(() => {
				refreshAll();
			}, 700);
			const retry = setTimeout(() => {
				if (data.match.status === 'ACTIVE') {
					refreshAll();
				}
			}, 2000);

			return () => {
				clearTimeout(first);
				clearTimeout(retry);
			};
		}
	});

	const handleAbandon: SubmitFunction = () => {
		abandoning = true;
		return async ({ update }) => {
			try {
				await update();
			} finally {
				abandoning = false;
			}
		};
	};
</script>

{#if data.match.status === 'ACTIVE'}
	<div
		class="arena-bg relative flex h-dvh flex-col justify-end gap-3 overflow-hidden font-body text-bone select-none md:gap-0"
	>
		<Hand />
		<div class="contents" inert={arena.currentView === 'perks'}>
			<div
				class="mb-auto grid grid-cols-2 items-start gap-2 px-2 pt-12 md:flex md:justify-between md:px-10 md:pt-4"
			>
				<PlayerHUD
					name={data.players.me.name}
					avatar={data.players.me.avatar || undefined}
					label="You"
					side="right"
					hp={arena.battle.state?.you.hp ?? 100}
					defense={arena.battle.state?.you.defense ?? 0}
					statuses={arena.battle.state?.you.statuses ?? {}}
					timeLeft={arena.battle.state === null ? data.timeControlSeconds : arena.myTime}
					isTurn={arena.turn === 'me'}
				/>
				<PlayerHUD
					name={data.players.opponent.name}
					avatar={data.players.opponent.avatar || undefined}
					label="Opponent"
					side="left"
					hp={arena.battle.state?.opponent.hp ?? 100}
					defense={arena.battle.state?.opponent.defense ?? 0}
					statuses={arena.battle.state?.opponent.statuses ?? {}}
					timeLeft={arena.battle.state === null ? data.timeControlSeconds : arena.opponentTime}
					graceSeconds={arena.battle.opponentGraceSeconds}
					isTurn={arena.turn === 'opponent'}
				/>
			</div>

			{#if form?.error}
				<div class="error-flicker mb-4 text-center">
					<Notice variant="danger" class="mx-auto mt-2">{form.error}</Notice>
				</div>
			{:else if arena.battle.error}
				{#key arena.battle.error}
					<div class="error-flicker mb-4 text-center">
						<Notice variant="danger" class="mx-auto mt-2">{arena.battle.error}</Notice>
					</div>
				{/key}
			{/if}

			<Slots />

			<div
				class="mt-5 flex flex-wrap items-center justify-center gap-2 px-3 md:mt-4 md:mr-10 md:justify-end md:gap-3 lg:mr-32"
			>
				<CastButton />
				<PassButton />
				<PerksButton />
			</div>

			<div class="flex w-dvw items-end justify-between px-3 pb-2 sm:px-6 md:px-8 md:pb-5">
				<PileButton
					onclick={() => arena.setCurrentView('draw')}
					number={arena.drawPile.length}
					label="Draw pile"
					type="draw"
				/>
				<!-- Keeps slots lifted cleanly above the hand fan -->
				<div
					class={['pointer-events-none invisible touch-none', FEEL.CardWidth]}
					style:aspect-ratio={FEEL.glyphAspectRatio}
				></div>

				<PileButton
					onclick={() => arena.setCurrentView('discard')}
					number={arena.discardPile.length}
					label="Discard pile"
					type="discard"
				/>
			</div>
		</div>

		{#if arena.currentView === 'perks'}
			<PerksRack />
		{:else if arena.currentView === 'draw'}
			<GlyphsList title="Draw pile" glyphs={arena.drawPile} />
		{:else if arena.currentView === 'discard'}
			<GlyphsList title="Discard pile" glyphs={arena.discardPile} />
		{/if}

		<TurnBanner myName={data.players.me.name} opponentName={data.players.opponent.name} />

		<form
			method="POST"
			use:enhance={handleAbandon}
			class="absolute top-2 left-1/2 z-50 -translate-x-1/2 md:top-4"
		>
			<Button
				type="submit"
				variant={isBattleOver ? 'secondary' : 'danger'}
				outline
				size="sm"
				loading={abandoning}
			>
				{isBattleOver ? 'Back to Play' : 'Abandon'}
			</Button>
		</form>

		<button
			class="absolute bottom-2 left-2 z-50 rounded-sm border border-bronze/40 bg-ink-950/80 px-2 py-1 text-xs text-ash hover:text-bone md:bottom-4 md:left-4"
			onclick={() => (showDebugInfo = !showDebugInfo)}
		>
			Debug
		</button>

		{#if showDebugInfo}
			<pre
				class="absolute inset-x-2 top-14 z-50 max-h-[60%] overflow-auto rounded-sm border border-bronze/40 bg-ink-950/95 p-3 text-left text-xs text-success-light select-text md:inset-x-6">{JSON.stringify(
					{
						battleId: data.match.id,
						status: arena.battle.status,
						error: arena.battle.error,
						aborted: arena.battle.aborted,
						opponentGraceSeconds: arena.battle.opponentGraceSeconds,
						state: arena.battle.state
					},
					null,
					2
				)}</pre>
		{/if}
	</div>
{:else}
	<BattleResult match={data.match} casts={data.casts} myId={data.user.id} />
{/if}

<style>
	.arena-bg {
		background:
			var(--grain),
			radial-gradient(
				ellipse 75% 60% at 50% 40%,
				#332014 0%,
				#19100a 55%,
				var(--color-ink-950) 100%
			);
	}

	.error-flicker {
		animation: error-flicker 450ms ease-in-out;
	}

	@keyframes error-flicker {
		0%,
		50%,
		100% {
			opacity: 1;
		}
		25%,
		75% {
			opacity: 0.15;
		}
	}

	@media (prefers-reduced-motion: reduce) {
		.error-flicker {
			animation: none;
		}
	}
</style>
