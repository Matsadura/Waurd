<script lang="ts">
	import { enhance, type SubmitFunction } from '$app/forms';
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Checkbox from '#lib/components/ui/Checkbox.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Meter from '#lib/components/ui/Meter.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import Presence from '#lib/components/ui/Presence.svelte';
	import Row from '#lib/components/ui/Row.svelte';
	import type { MatchMode } from '#lib/utils/matchmaking.ts';
	import { fade } from 'svelte/transition';

	let { data, form } = $props();
	let pending = $state<string | null>(null);

	const modes: { value: MatchMode; label: string; about: string }[] = [
		{ value: 'RANKED', label: 'Ranked', about: 'Perks in play, and your Elo moves.' },
		{ value: 'CASUAL', label: 'Casual', about: 'Perks in play, no Elo at stake.' },
		{
			value: 'CASUAL_NO_PERKS',
			label: 'No perks',
			about: 'Every glyph deals damage. No perks, no Elo.'
		}
	];

	const timeControls = [
		{ seconds: 180, label: '3 min', pace: 'Blitz' },
		{ seconds: 300, label: '5 min', pace: 'Standard' },
		{ seconds: 600, label: '10 min', pace: 'Relaxed' }
	];

	let mode = $state<MatchMode>('RANKED');
	let seconds = $state(300);
	let privateWithPerks = $state(true);

	const about = $derived(modes.find((m) => m.value === mode)?.about ?? '');
	const clockLabel = $derived(timeControls.find((tc) => tc.seconds === seconds)?.label ?? '');
	const onlineFriends = $derived((data.friends ?? []).filter((friend) => friend.online).length);

	const modeLabel: Record<MatchMode, string> = {
		RANKED: 'Ranked',
		CASUAL: 'Casual',
		CASUAL_NO_PERKS: 'No-perks'
	};

	// A name for the player's standing, from their level
	function levelTitle(level: number): string {
		let title = 'Apprentice';
		if (level >= 30) {
			title = 'Grand Scribe';
		} else if (level >= 20) {
			title = 'Loremaster';
		} else if (level >= 10) {
			title = 'Wordsmith';
		} else if (level >= 5) {
			title = 'Scribe';
		}
		return title;
	}

	// "Casual duels usually start in about 20 seconds", or nothing before any match
	function waitText(wait: number | null | undefined): string {
		let text = '';
		if (wait !== null && wait !== undefined) {
			const about =
				wait < 60
					? `${Math.max(5, Math.round(wait / 5) * 5)} seconds`
					: `${Math.round(wait / 60)} min`;
			text = ` ${modeLabel[mode]} duels usually start in about ${about}.`;
		}
		return text;
	}

	const clockName = (secs: number) => `${Math.round(secs / 60)} min`;

	const rarityColor: Record<string, string> = {
		common: 'text-ash',
		uncommon: 'text-success-light',
		rare: 'text-info-light',
		legendary: 'text-warning-light'
	};

	function submit(key: string): SubmitFunction {
		return () => {
			pending = key;
			return async ({ update }) => {
				try {
					await update();
				} finally {
					pending = null;
				}
			};
		};
	}
</script>

<svelte:head>
	<title>Play</title>
</svelte:head>

<div class="mx-auto w-full max-w-7xl px-3 py-6 font-body text-bone sm:px-4">
	<Frame>
		{#if data.statusError}
			<div in:fade>
				<Notice variant="danger" class="mb-6">{data.statusError}</Notice>
			</div>
		{:else if form?.error}
			<div in:fade>
				<Notice variant="danger" class="mb-6">{form.error}</Notice>
			</div>
		{/if}

		{#each data.declined as notice (notice.notificationId)}
			<div in:fade class="mb-6 flex items-center gap-3">
				<Notice variant="info" class="flex-1">{notice.by} declined your challenge.</Notice>
				<form
					method="POST"
					action="?/dismissNotice"
					use:enhance={submit(`dismiss-${notice.notificationId}`)}
				>
					<input type="hidden" name="notification_id" value={notice.notificationId} />
					<Button
						type="submit"
						size="sm"
						variant="secondary"
						outline
						loading={pending === `dismiss-${notice.notificationId}`}
						disabled={pending !== null}
					>
						Dismiss
					</Button>
				</form>
			</div>
		{/each}

		<div class="grid items-start gap-10 lg:grid-cols-[17rem_1fr_19rem]">
			<!-- On phones the duel comes first, then you, then your friends -->
			<section aria-labelledby="arena" class="lg:order-2">
				<h1 id="arena" class="font-display text-4xl">Enter the arena</h1>
				<p class="mt-1 text-lg text-ash">
					Pick a mode and a clock. Each player gets the whole time.
				</p>

				<fieldset class="mt-6">
					<legend class="sr-only">Mode</legend>
					<div class="grid grid-cols-3 gap-3">
						{#each modes as option (option.value)}
							<label
								class="cursor-pointer border border-secondary px-2 py-2 text-center font-display text-lg whitespace-nowrap text-ash transition-colors hover:text-bone has-checked:border-primary-light has-checked:bg-primary/25 has-checked:text-bone has-focus-visible:outline-2 has-focus-visible:outline-bone sm:text-xl"
							>
								<input
									type="radio"
									name="mode-choice"
									value={option.value}
									bind:group={mode}
									class="sr-only"
								/>
								{option.label}
							</label>
						{/each}
					</div>
					<p class="mt-2 text-ash italic">{about}</p>
				</fieldset>

				<fieldset class="mt-5">
					<legend class="sr-only">Clock</legend>
					<div class="grid grid-cols-3 gap-3">
						{#each timeControls as tc (tc.seconds)}
							<label
								class="flex h-28 cursor-pointer flex-col items-center justify-center border border-secondary transition-colors hover:border-bronze has-checked:border-primary-light has-checked:bg-primary/25 has-focus-visible:outline-2 has-focus-visible:outline-bone"
							>
								<input
									type="radio"
									name="clock-choice"
									value={tc.seconds}
									bind:group={seconds}
									class="sr-only"
								/>
								<span class="font-display text-3xl">{tc.label}</span>
								<span class="text-sm text-ash">{tc.pace}</span>
							</label>
						{/each}
					</div>
				</fieldset>

				<form method="POST" action="?/queue" use:enhance={submit('queue')} class="mt-5">
					<input type="hidden" name="mode" value={mode} />
					<input type="hidden" name="time_control_seconds" value={seconds} />
					<Button
						type="submit"
						size="lg"
						loading={pending === 'queue'}
						disabled={pending !== null}
						class="w-full py-4 text-2xl"
					>
						Find a duel
					</Button>
				</form>
				{#if data.overview !== null}
					<p class="mt-2 text-center text-ash">
						{data.overview.players_online}
						{data.overview.players_online === 1 ? 'player' : 'players'} online.{waitText(
							data.overview.typical_wait_seconds[mode]
						)}
					</p>
				{/if}

				<Divider class="my-8" />

				<h2 class="font-display text-2xl">Play a friend</h2>
				<div class="mt-4 grid gap-4 sm:grid-cols-2">
					<Frame variant="double-border">
						<h3 class="font-display text-xl">Create a private duel</h3>
						<p class="mt-1 text-ash">
							Send the code, or press Challenge next to a friend. Uses the {clockLabel} clock, and never
							changes Elo.
						</p>
						<form method="POST" action="?/private" use:enhance={submit('private')} class="mt-4">
							<input type="hidden" name="time_control_seconds" value={seconds} />
							<Checkbox name="perks" bind:checked={privateWithPerks}>With perks</Checkbox>
							<Button
								type="submit"
								variant="primary"
								outline
								loading={pending === 'private'}
								disabled={pending !== null}
								class="mt-4"
							>
								Create a code
							</Button>
						</form>
					</Frame>

					<Frame variant="double-border">
						<h3 class="font-display text-xl">Join with a code</h3>
						<form method="POST" action="?/join" use:enhance={submit('join')} class="mt-3">
							<label for="invite-code" class="sr-only">Invite code</label>
							<div class="flex gap-2">
								<input
									id="invite-code"
									type="text"
									name="invite_code"
									placeholder="TCA999"
									maxlength="6"
									required
									class="field min-w-0 flex-1 font-mono tracking-widest uppercase placeholder:tracking-normal"
								/>
								<Button type="submit" loading={pending === 'join'} disabled={pending !== null}>
									Join
								</Button>
							</div>
						</form>
					</Frame>
				</div>

				<section aria-labelledby="last-duels" class="mt-10">
					<h2 id="last-duels" class="font-display text-2xl">Last duels</h2>
					{#if data.lastDuels === null}
						<p class="mt-3 text-ash italic">Your last duels could not be loaded.</p>
					{:else if data.lastDuels.length === 0}
						<p class="mt-3 text-ash italic">No duels yet. Your first one shows up here.</p>
					{:else}
						<ul class="mt-2 divide-y divide-bronze/20">
							{#each data.lastDuels as duel (duel.id)}
								<li>
									<Row
										titleHref="/battle/{duel.id}"
										title={duel.opponent}
										subtitle="{duel.mode} clock, {duel.turns ?? 0} turns{duel.matchMode ===
										'CASUAL_NO_PERKS'
											? ', no perks'
											: ''}{duel.bestWord
											? `, best word ${duel.bestWord} for ${duel.bestWordScore}`
											: ''}"
									>
										<!-- stacked on phones so the duel's details keep their width -->
										<div class="flex flex-col items-end gap-1 sm:flex-row sm:items-center">
											<span class="whitespace-nowrap">
												<span
													class={duel.result === 'win' ? 'text-success-light' : 'text-danger-light'}
												>
													{duel.result === 'win' ? 'Victory' : 'Defeat'}
												</span>
												{#if duel.eloChange !== null}
													<span class="ml-2 text-ash tabular-nums">
														{duel.eloChange >= 0 ? `+${duel.eloChange}` : duel.eloChange}
													</span>
												{:else if duel.matchMode !== undefined && duel.matchMode !== 'RANKED'}
													<span class="ml-2 text-ash">Casual</span>
												{/if}
											</span>
											{#if duel.opponentId !== null}
												<form
													method="POST"
													action="?/challenge"
													use:enhance={submit(`rematch-${duel.id}`)}
													class="sm:ml-3"
												>
													<input type="hidden" name="user_id" value={duel.opponentId} />
													<input type="hidden" name="time_control_seconds" value={duel.seconds} />
													<input type="hidden" name="mode" value={duel.matchMode ?? 'CASUAL'} />
													<Button
														type="submit"
														size="sm"
														variant="secondary"
														outline
														loading={pending === `rematch-${duel.id}`}
														disabled={pending !== null}
													>
														Rematch
													</Button>
												</form>
											{/if}
										</div>
									</Row>
								</li>
							{/each}
						</ul>
					{/if}
				</section>
			</section>

			<aside aria-labelledby="you" class="lg:order-1">
				<div class="flex items-center gap-4">
					<Avatar name={data.me.username} src={data.me.avatarUrl} class="size-16 text-3xl" />
					<div>
						<h2 id="you" class="font-display text-2xl">{data.me.username}</h2>
						<p class="text-ash">Level {data.me.level}, {levelTitle(data.me.level)}</p>
					</div>
				</div>

				<div class="mt-4 flex justify-between text-sm text-ash">
					<span>Experience</span>
					<span class="tabular-nums">{data.me.xpIntoLevel} / {data.me.xpForNextLevel}</span>
				</div>
				<Meter
					value={data.me.xpIntoLevel}
					max={data.me.xpForNextLevel}
					label="Experience"
					class="mt-1"
				/>

				{#if data.stats !== null}
					<dl class="mt-5 grid grid-cols-3 gap-2 text-center">
						<Frame variant="double-border" class="px-1 py-2">
							<dd class="font-display text-2xl tabular-nums">{data.stats.elo}</dd>
							<dt class="text-sm text-ash">Elo</dt>
						</Frame>
						<Frame variant="double-border" class="px-1 py-2">
							<dd class="font-display text-2xl tabular-nums">{data.stats.streak}</dd>
							<dt class="text-sm text-ash">Streak</dt>
						</Frame>
						<Frame variant="double-border" class="px-1 py-2">
							<dd class="font-display text-2xl tabular-nums">
								{data.stats.winRate === null ? '-' : `${data.stats.winRate}%`}
							</dd>
							<dt class="text-sm text-ash">Wins</dt>
						</Frame>
					</dl>
				{/if}

				<Divider class="my-6" />

				<div class="flex items-baseline justify-between">
					<h2 class="font-display text-2xl">Loadout</h2>
					<a
						href="/profile/perks"
						class="text-bronze underline-offset-4 hover:text-bone hover:underline">Change</a
					>
				</div>
				{#if mode === 'CASUAL_NO_PERKS'}
					<p class="text-ash italic">Not used in duels without perks.</p>
				{:else}
					<p class="text-ash italic">In your hand at the start of every duel.</p>
				{/if}

				{#if data.loadout === null}
					<p class="mt-3 text-ash italic">Your loadout could not be loaded.</p>
				{:else}
					<ul
						class={[
							'mt-3 space-y-2 transition-opacity',
							mode === 'CASUAL_NO_PERKS' && 'opacity-40'
						]}
					>
						{#each data.loadout.perks as perk (perk.id)}
							<li>
								<Frame variant="double-border" class="px-3 py-2">
									<p class="font-display text-lg">{perk.name}</p>
									<p class={['text-sm', rarityColor[perk.rarity]]}>{perk.rarity}</p>
								</Frame>
							</li>
						{/each}
						{#each { length: Math.max(0, data.loadout.slots - data.loadout.perks.length) } as _, i (i)}
							<li class="border border-dashed border-bronze/40 px-3 py-3 text-ash italic">
								Empty slot
							</li>
						{/each}
					</ul>
				{/if}
			</aside>

			<aside aria-labelledby="friends" class="lg:order-3">
				{#if data.challenges.length > 0}
					<Frame variant="double-border" class="mb-8">
						<h2 class="font-display text-xl">
							{data.challenges.length === 1 ? 'A challenge' : 'Challenges'} for you
						</h2>
						<ul class="mt-2 space-y-4">
							{#each data.challenges as challenge (challenge.notificationId)}
								<li>
									<p>
										<a href="/players/{challenge.fromId}" class="hover:text-accent"
											>{challenge.from}</a
										>
										<span class="text-ash">
											wants a {clockName(challenge.seconds)} duel{challenge.mode ===
											'CASUAL_NO_PERKS'
												? ' without perks'
												: ''}.
										</span>
									</p>
									<div class="mt-2 flex gap-2">
										<form
											method="POST"
											action="?/join"
											use:enhance={submit(`accept-${challenge.notificationId}`)}
										>
											<input type="hidden" name="invite_code" value={challenge.inviteCode} />
											<Button
												type="submit"
												size="sm"
												loading={pending === `accept-${challenge.notificationId}`}
												disabled={pending !== null}
											>
												Accept
											</Button>
										</form>
										<form
											method="POST"
											action="?/declineChallenge"
											use:enhance={submit(`decline-${challenge.notificationId}`)}
										>
											<input type="hidden" name="match_id" value={challenge.matchId} />
											<Button
												type="submit"
												size="sm"
												variant="secondary"
												outline
												loading={pending === `decline-${challenge.notificationId}`}
												disabled={pending !== null}
											>
												Decline
											</Button>
										</form>
									</div>
								</li>
							{/each}
						</ul>
					</Frame>
				{/if}

				<h2 id="friends" class="font-display text-2xl">
					Friends <span class="text-lg text-ash">({onlineFriends} online)</span>
				</h2>

				{#if data.friends === null}
					<p class="mt-3 text-ash italic">Your friends could not be loaded.</p>
				{:else if data.friends.length === 0}
					<p class="mt-3 text-ash italic">
						No friends yet. Find players with the search at the top.
					</p>
				{:else}
					<ul class="mt-2 divide-y divide-bronze/20">
						{#each data.friends as friend (friend.id)}
							<li>
								<Row titleHref="/players/{friend.id}" title={friend.username}>
									{#snippet lead()}
										<Avatar name={friend.username} src={friend.avatarUrl} class="size-10 text-xl" />
									{/snippet}
									{#snippet subtitle()}
										{#if friend.inMatch}
											<span class="text-warning-light italic">
												In a duel{friend.matchTurn !== null ? `, turn ${friend.matchTurn}` : ''}
											</span>
										{:else}
											<Presence online={friend.online} lastSeen={friend.lastSeen} />
										{/if}
									{/snippet}
									{#if friend.online && !friend.inMatch}
										<form
											method="POST"
											action="?/challenge"
											use:enhance={submit(`challenge-${friend.id}`)}
										>
											<input type="hidden" name="user_id" value={friend.id} />
											<input type="hidden" name="time_control_seconds" value={seconds} />
											<input
												type="hidden"
												name="mode"
												value={privateWithPerks ? 'CASUAL' : 'CASUAL_NO_PERKS'}
											/>
											<Button
												type="submit"
												size="sm"
												outline
												loading={pending === `challenge-${friend.id}`}
												disabled={pending !== null}
											>
												Challenge
											</Button>
										</form>
									{/if}
								</Row>
							</li>
						{/each}
					</ul>
					<a
						href="/profile/friends"
						class="mt-2 inline-block text-bronze underline-offset-4 hover:text-bone hover:underline"
					>
						All friends
					</a>
				{/if}

				{#if data.requests !== null && data.requests.total > 0}
					<Frame variant="double-border" class="mt-8">
						<h3 class="font-display text-xl">
							Friend requests <span class="text-ash">({data.requests.total})</span>
						</h3>
						<ul class="mt-2 space-y-3">
							{#each data.requests.items as request (request.requestId)}
								<li class="flex items-center justify-between gap-3">
									<a href="/players/{request.id}" class="truncate hover:text-accent"
										>{request.username}</a
									>
									<form
										method="POST"
										action="?/acceptRequest"
										use:enhance={submit(`accept-${request.requestId}`)}
									>
										<input type="hidden" name="request_id" value={request.requestId} />
										<Button
											type="submit"
											size="sm"
											loading={pending === `accept-${request.requestId}`}
											disabled={pending !== null}
										>
											Accept
										</Button>
									</form>
								</li>
							{/each}
						</ul>
						{#if data.requests.total > data.requests.items.length}
							<a
								href="/profile/friends/requests"
								class="mt-3 inline-block text-bronze underline-offset-4 hover:text-bone hover:underline"
							>
								See all requests
							</a>
						{/if}
					</Frame>
				{/if}
			</aside>
		</div>
	</Frame>
</div>
