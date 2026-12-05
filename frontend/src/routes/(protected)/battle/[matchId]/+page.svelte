<script lang="ts">
	import { refreshAll } from '$app/navigation';
	import { FEEL, getArena, setArena } from '#lib/utils/arena.svelte.ts';
	import './layout.css';

	import BattleResult from './BattleResult.svelte';
	import Slots from './Slots.svelte';
	import Hand from './Hand.svelte';
	import PileButton from './PileButton.svelte';
	import AbandonButton from './AbandonButton.svelte';
	import CastButton from './CastButton.svelte';
	import PassButton from './PassButton.svelte';
	import PerksRack from '#lib/components/arena/PerksRack.svelte';
	import PerkDraft from '#lib/components/arena/PerkDraft.svelte';
	import GlyphUpgrade from '#lib/components/arena/GlyphUpgrade.svelte';
	import PerksButton from './PerksButton.svelte';
	import OpponentDraft from './OpponentDraft.svelte';
	import PlayerHUD from './PlayerHUD.svelte';
	import TurnBanner from './TurnBanner.svelte';
	import GlyphsList from '#lib/components/arena/GlyphsList.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';

	let { data } = $props();

	setArena();
	const arena = getArena();

	$effect(() => {
		if (data.match.status === 'ACTIVE') {
			return arena.battle.connect(data.match.id);
		}
	});

	let showDebugInfo = $state(false);
	const isBattleOver = $derived(
		arena.battle.aborted || (arena.battle.state !== null && arena.battle.state.winner !== null)
	);
	// turn 0 until both players are in (an empty hand also means the opponent's turn)
	const notStarted = $derived(arena.battle.state === null || arena.battle.state.turn === 0);
	const hasDraft = $derived(arena.draft !== null && !isBattleOver);
	let showDraft = $state(false);

	$effect(() => {
		if (hasDraft) {
			const timer = setTimeout(() => {
				showDraft = true;
			}, FEEL.draftDelay);

			return () => {
				clearTimeout(timer);
			};
		} else {
			showDraft = false;
		}
	});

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
</script>

<svelte:head>
	<title>Battle arena</title>
</svelte:head>

{#if data.match.status === 'ACTIVE'}
	<div
		class="arena-bg fade-in relative flex h-dvh flex-col justify-end gap-3 overflow-hidden font-body text-bone select-none md:gap-0"
	>
		<div class="contents" inert={showDraft || arena.glyphUpgrade !== null}>
			<Hand />
		</div>
		<div class="contents" inert={arena.currentView === 'perks' || showDraft || arena.glyphUpgrade !== null}>
			<div
				class="mb-auto grid grid-cols-2 items-start gap-2 px-2 pt-4 md:flex md:justify-between md:px-10"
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

			{#if arena.battle.error}
				{#key arena.battle.error}
					<div class="error-flicker mb-4 text-center">
						<Notice variant="danger" class="mx-auto mt-2">{arena.battle.error}</Notice>
					</div>
				{/key}
			{/if}

			<!-- the hand stays empty until both players are in, so say why -->
			{#if !isBattleOver && arena.battle.status === 'connected'}
				{#if notStarted}
					<p class="mb-4 px-4 text-center text-lg text-ash italic" role="status">
						Waiting for {data.players.opponent.name} to join the duel{arena.battle
							.opponentGraceSeconds !== null
							? `. It is called off in ${arena.battle.opponentGraceSeconds}s if they don't.`
							: '...'}
					</p>
				{:else if arena.battle.opponentGraceSeconds !== null}
					<p class="mb-4 px-4 text-center text-lg text-ash italic" role="status">
						{data.players.opponent.name} lost the connection and has {arena.battle
							.opponentGraceSeconds}s to come back.
					</p>
				{/if}
			{/if}

			{#if !isBattleOver && arena.turn === 'opponent'}
				<OpponentDraft name={data.players.opponent.name} />
			{:else}
				<Slots />
			{/if}

			<div
				class="mx-auto mt-5 flex w-full max-w-7xl flex-wrap items-center justify-between gap-2 px-3 md:mt-4 md:gap-3 md:px-4"
			>
				<div class="flex items-center gap-2 md:gap-3">
					<AbandonButton {isBattleOver} />
					<PassButton />
				</div>
				<div class="ml-auto flex items-center gap-2 md:gap-3">
					<CastButton />
					<!-- duels without perks never draft any -->
					{#if arena.battle.state?.perks !== false}
						<PerksButton />
					{/if}
				</div>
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

		{#if showDraft}
			<PerkDraft />
		{/if}

		{#if arena.glyphUpgrade !== null}
			<GlyphUpgrade
				before={arena.glyphUpgrade.before}
				after={arena.glyphUpgrade.after}
				ondone={() => {
					arena.glyphUpgrade = null;
				}}
			/>
		{/if}

		<TurnBanner myName={data.players.me.name} opponentName={data.players.opponent.name} />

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
	<BattleResult match={data.match} casts={data.casts} myId={data.user?.id ?? ''} />
{/if}

<style>
	.arena-bg {
		/* background:
			var(--grain),
			radial-gradient(
				ellipse 75% 60% at 50% 40%,
				#332014 0%,
				#19100a 55%,
				var(--color-ink-950) 100%
			); */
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
