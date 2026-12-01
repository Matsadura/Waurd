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

	// When a live battle finishes over WebSocket, reload server data so BattleResult
	// displays the saved match result and cast chronicle.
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
		class="bg relative flex h-dvh flex-col justify-end gap-10 overflow-hidden select-none md:gap-0"
	>
		<Hand />
		<div class="contents" inert={arena.currentView === 'perks'}>
			<div
				class="mt-4 mb-auto flex flex-col items-stretch gap-2 px-3 md:flex-row md:items-start md:justify-between md:px-10"
			>
				<PlayerHUD
					name={data.players.me.name}
					avatar={data.players.me.avatar}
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
					avatar={data.players.opponent.avatar}
					label="Opponent"
					side="left"
					hp={arena.battle.state?.opponent.hp ?? 100}
					defense={arena.battle.state?.opponent.defense ?? 0}
					statuses={arena.battle.state?.opponent.statuses ?? {}}
					timeLeft={arena.battle.state === null ? data.timeControlSeconds : arena.opponentTime}
					isTurn={arena.turn === 'opponent'}
				/>
			</div>
			<Slots />
			{#if form?.error}
				<Notice variant="danger" class="mx-auto mt-3">{form.error}</Notice>
			{:else if arena.battle.error}
				<Notice variant="danger" class="mx-auto mt-3">{arena.battle.error}</Notice>
			{/if}
			<div class="mt-4 mr-10 flex w-fit gap-4 self-end lg:mr-32">
				<CastButton />
				<PassButton />
				<PerksButton />
			</div>

			<div class="flex w-dvw items-end justify-between px-8 md:pb-5">
				<PileButton
					onclick={() => arena.setCurrentView('draw')}
					number={arena.drawPile.length}
					label="Show draw pile"
					type="draw"
				/>
				<!-- NOTE(ALI): This is a dirty hack to up left the slots and make them not touch the hand, do somthing better! -->
				<div
					class={['invisible cursor-pointer touch-none', FEEL.CardWidth]}
					style:aspect-ratio={FEEL.glyphAspectRatio}
				></div>

				<PileButton
					onclick={() => arena.setCurrentView('discard')}
					number={arena.discardPile.length}
					label="Show discard pile"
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
			class="absolute top-4 left-1/2 z-50 -translate-x-1/2"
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
			class="absolute bottom-10 left-5 rounded-md border border-white/20 bg-black/80 p-3 text-xs text-white"
			onclick={() => (showDebugInfo = !showDebugInfo)}>Toggle debug info</button
		>
		{#if showDebugInfo}
			<pre
				class="absolute inset-0 max-h-[60%] w-full overflow-auto rounded border border-white/20 bg-black/80 p-3 text-left text-xs text-green-200 select-text">{JSON.stringify(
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
	.bg {
		background: radial-gradient(ellipse 75% 65% at 50% 45%, #144434 0%, #0b2b20 55%, #04160f 100%);
	}
</style>
