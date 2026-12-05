<script lang="ts">
	import FormField from '#lib/components/auth/FormField.svelte';
	import MatchRow from '#lib/components/profile/MatchRow.svelte';
	import SettingsSection from '#lib/components/settings/SettingsSection.svelte';
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import Presence from '#lib/components/ui/Presence.svelte';
	import Row from '#lib/components/ui/Row.svelte';
	import Stat from '#lib/components/ui/Stat.svelte';
	import type { ActionData, PageData } from './$types';

	let { data, form }: { data: PageData; form: ActionData | null } = $props();

	// After a failed save the form shows what was typed, otherwise the saved values
	let username = $derived(form?.values?.username ?? data.player.username);
	let email = $derived(form?.values?.email ?? data.player.email);
	let confirm = $state('');
</script>

<svelte:head>
	<title>{data.player.username} · Admin · Waurd</title>
</svelte:head>

{#snippet result(section: string)}
	{#if form?.section === section}
		{#if form.error}
			<Notice class="mt-4">{form.error}</Notice>
		{:else if 'message' in form && form.message}
			<Notice variant="success" class="mt-4">{form.message}</Notice>
		{/if}
	{/if}
{/snippet}

<header class="flex flex-wrap items-center justify-between gap-x-8 gap-y-5">
	<div class="flex min-w-0 items-center gap-5">
		<Avatar
			name={data.player.username}
			src={data.player.avatarUrl}
			alt=""
			class="size-16 shrink-0 sm:size-20 sm:text-4xl"
		/>

		<div class="min-w-0">
			<h2 class="font-display text-2xl wrap-break-word sm:text-3xl">
				{data.player.username}
				{#if data.isSelf}
					<span class="text-lg text-ash">(you)</span>
				{/if}
			</h2>
			<p class="text-lg text-ash">
				{data.player.gameMaster ? 'Game master' : 'Player'} · Level {data.player.level}
				{#if data.player.suspended}
					· <span class="text-danger-light">Suspended</span>
				{/if}
			</p>
		</div>
	</div>

	<Button href="/admin/players" outline variant="secondary" size="sm">Back to players</Button>
</header>

<Divider class="my-6" />

<div class="flex flex-col gap-8">
	<SettingsSection title="Account" description="What only game masters can see.">
		<dl class="text-lg">
			<Stat label="Email"><span class="break-all">{data.player.email}</span></Stat>
			<Stat label="Sign-in">
				{data.player.google ? 'Google' : 'Email and password'}
				{#if data.player.google && data.player.hasPassword}
					<span class="text-ash">+ password</span>
				{/if}
			</Stat>
			<Stat label="Two-factor">
				<span class={data.player.twoFactor ? 'text-success-light' : 'text-ash'}>
					{data.player.twoFactor ? 'Enabled' : 'Disabled'}
				</span>
			</Stat>
			<Stat label="Status">
				<Presence online={data.player.online} lastSeen={data.player.lastSeen} />
			</Stat>
			<Stat label="Joined">{data.player.joined}</Stat>
		</dl>

		<Divider class="my-3" />

		{#if data.stats}
			<dl class="text-lg">
				<Stat label="Elo">{data.stats.elo}</Stat>
				<Stat label="Duels">{data.stats.games}</Stat>
				<Stat label="Victories">{data.stats.wins}</Stat>
				<Stat label="Defeats">{data.stats.losses}</Stat>
				<Stat label="Best Streak">{data.stats.bestWinStreak}</Stat>
				{#if data.stats.bestWord}
					<Stat label="Best Word">{data.stats.bestWord}</Stat>
				{/if}
			</dl>
		{:else}
			<p class="text-ash italic">No duels recorded yet.</p>
		{/if}

		<a
			href="/admin/chat?user_id={data.player.id}"
			class="mt-3 inline-block text-ash underline hover:text-bone"
		>
			Read their messages
		</a>
	</SettingsSection>

	<Divider />

	<SettingsSection title="Standing" description="A suspension blocks sign-in for a while.">
		{#if data.player.suspended}
			<p class="text-lg">
				<span class="text-danger-light">Suspended {data.player.suspendedUntil}</span>
			</p>
			{#if data.player.suspensionReason}
				<p class="text-ash italic">Reason: {data.player.suspensionReason}</p>
			{/if}
		{:else}
			<p class="text-lg">In good standing.</p>
		{/if}

		{#if data.isSelf}
			<p class="mt-3 text-ash italic">You cannot suspend yourself.</p>
		{:else}
			{#if data.player.suspended}
				<form method="POST" action="?/liftSuspension" class="mt-4">
					<Button type="submit" variant="success" outline>Lift suspension</Button>
				</form>
			{/if}

			<form method="POST" action="?/suspend" class="mt-5 flex flex-col gap-4">
				<div class="flex flex-col gap-1.5">
					<label for="suspend-reason" class="field-label">Reason (the player sees it)</label>
					<input
						id="suspend-reason"
						name="reason"
						type="text"
						maxlength="255"
						required
						autocomplete="off"
						class="field"
					/>
				</div>

				<div class="flex flex-col gap-1.5">
					<label for="suspend-duration" class="field-label">For</label>
					<select id="suspend-duration" name="duration" class="field py-1.5">
						<option value="1">1 day</option>
						<option value="3">3 days</option>
						<option value="7" selected>7 days</option>
						<option value="30">30 days</option>
						<option value="forever">Until lifted</option>
					</select>
				</div>

				<div>
					<Button type="submit" variant="danger">
						{data.player.suspended ? 'Change suspension' : 'Suspend player'}
					</Button>
					<p class="mt-2 text-base text-ash italic">They are signed out right away.</p>
				</div>
			</form>
		{/if}

		{@render result('suspension')}
	</SettingsSection>

	<Divider />

	<SettingsSection title="Support" description="When a player is locked out or stuck.">
		<ul class="flex flex-col gap-4">
			<li class="flex flex-wrap items-center justify-between gap-3">
				<span>
					Sign-in lockout:
					{#if data.loginLocked}
						<span class="text-danger-light">locked</span>
					{:else if data.loginFailures}
						<span class="text-warning-light">{data.loginFailures} wrong passwords</span>
					{:else}
						<span class="text-ash">none</span>
					{/if}
				</span>
				{#if data.loginFailures}
					<form method="POST" action="?/clearLockout">
						<Button type="submit" size="sm" outline>Clear lockout</Button>
					</form>
				{/if}
			</li>

			{#if data.player.hasPassword}
				<li class="flex flex-wrap items-center justify-between gap-3">
					<span>Email them a password reset link.</span>
					<form method="POST" action="?/passwordReset">
						<Button type="submit" size="sm" outline>Send reset email</Button>
					</form>
				</li>
			{/if}

			{#if data.player.twoFactor}
				<li class="flex flex-wrap items-center justify-between gap-3">
					<span>Lost access to their email? Turn two-factor off.</span>
					<form method="POST" action="?/disableTwoFactor">
						<Button type="submit" size="sm" outline variant="warning">Turn off two-factor</Button>
					</form>
				</li>
			{/if}

			{#if !data.isSelf}
				<li class="flex flex-wrap items-center justify-between gap-3">
					<span>End every session and close their chat.</span>
					<form method="POST" action="?/signOut">
						<Button type="submit" size="sm" outline variant="secondary">Sign out everywhere</Button>
					</form>
				</li>
			{/if}
		</ul>

		{@render result('support')}
	</SettingsSection>

	<Divider />

	<SettingsSection title="Duels" description="What they are playing, and lately played.">
		{#if data.activeMatches.length}
			<ul class="divide-y divide-bronze/20">
				{#each data.activeMatches as match (match.id)}
					<li>
						<Row
							title={match.players}
							subtitle={`In progress · ${match.mode} · started ${match.started}`}
						>
							<form method="POST" action="?/endMatch">
								<input type="hidden" name="matchId" value={match.id} />
								<Button type="submit" size="sm" outline variant="danger">End match</Button>
							</form>
						</Row>
					</li>
				{/each}
			</ul>
		{/if}

		{@render result('matches')}

		{#if data.duels.length}
			<ol class="divide-y divide-bronze/20">
				{#each data.duels as match (match.id)}
					<li><MatchRow {match} /></li>
				{/each}
			</ol>
			{#if data.duelCount > data.duels.length}
				<p class="mt-2 text-ash italic">The last 5 of {data.duelCount}.</p>
			{/if}
		{:else if !data.activeMatches.length}
			<p class="text-ash italic">No duels yet.</p>
		{/if}
	</SettingsSection>

	<Divider />

	<SettingsSection title="Profile" description="Fix a name or an address.">
		<form method="POST" action="?/updateProfile" class="flex flex-col gap-5">
			<input type="hidden" name="current-username" value={data.player.username} />
			<input type="hidden" name="current-email" value={data.player.email} />

			<FormField label="Username" name="username" autocomplete="off" bind:value={username} />
			<FormField label="Email" name="email" type="email" autocomplete="off" bind:value={email} />

			<div>
				<Button type="submit">Save changes</Button>
			</div>
		</form>

		{@render result('profile')}
	</SettingsSection>

	<Divider />

	<SettingsSection title="Avatar" description="Take down a picture that breaks the rules.">
		<div class="flex items-center gap-4">
			<Avatar
				name={data.player.username}
				src={data.player.avatarUrl}
				alt=""
				class="size-20 shrink-0 text-4xl"
			/>

			{#if data.player.hasAvatar}
				<form method="POST" action="?/removeAvatar">
					<Button type="submit" size="sm" outline variant="danger">Remove avatar</Button>
				</form>
			{:else}
				<p class="text-ash italic">No avatar set. The default image is shown.</p>
			{/if}
		</div>

		{@render result('avatar')}
	</SettingsSection>

	<Divider />

	<SettingsSection title="Role" description="Game masters can open these pages.">
		<p class="text-lg">
			Role:
			<span class={data.player.gameMaster ? 'text-warning-light' : 'text-bone'}>
				{data.player.gameMaster ? 'Game master' : 'Player'}
			</span>
		</p>

		{#if data.isSelf}
			<p class="mt-3 text-ash italic">
				You cannot change your own role, so there is always a game master.
			</p>
		{:else}
			<form method="POST" action="?/setRole" class="mt-4">
				<input type="hidden" name="role" value={data.player.gameMaster ? 'USER' : 'GAME_MASTER'} />
				<Button
					type="submit"
					outline={data.player.gameMaster}
					variant={data.player.gameMaster ? 'secondary' : 'warning'}
				>
					{data.player.gameMaster ? 'Make regular player' : 'Make game master'}
				</Button>
			</form>
		{/if}

		{@render result('role')}
	</SettingsSection>

	<Divider />

	<SettingsSection title="History" description="What game masters did to this account.">
		{#if data.history.length}
			<ul class="divide-y divide-bronze/20">
				{#each data.history as entry (entry.id)}
					<li class="py-2">
						<p>
							<span class="text-bone">{entry.admin}</span>
							<span class="text-ash">{entry.summary}</span>
							{entry.target}
						</p>
						<p class="text-base text-ash italic">
							{#if entry.note}{entry.note} ·{' '}{/if}<span title={entry.when}>{entry.ago}</span>
						</p>
					</li>
				{/each}
			</ul>
			{#if data.historyCount > data.history.length}
				<a href="/admin/audit" class="mt-2 inline-block text-ash underline hover:text-bone">
					All {data.historyCount} entries in the audit log
				</a>
			{/if}
		{:else}
			<p class="text-ash italic">Nothing yet.</p>
		{/if}
	</SettingsSection>

	<Divider />

	<SettingsSection title="Delete" description="Removes the player for good.">
		{#if data.isSelf}
			<p class="text-ash italic">You cannot delete your own account here.</p>
		{:else}
			<form method="POST" action="?/deleteUser" class="flex flex-col gap-5">
				<input type="hidden" name="username" value={data.player.username} />

				<p class="text-ash">
					Their friendships, stats, duels and avatar are deleted too, and they are signed out
					everywhere. This cannot be undone; a suspension can.
				</p>

				<div class="flex flex-col gap-1.5">
					<label for="confirm-delete" class="field-label">
						Type {data.player.username} to confirm
					</label>
					<input
						id="confirm-delete"
						name="confirm"
						type="text"
						autocomplete="off"
						bind:value={confirm}
						class="field"
					/>
				</div>

				<div>
					<Button type="submit" variant="danger" disabled={confirm.trim() !== data.player.username}>
						Delete player
					</Button>
				</div>
			</form>
		{/if}

		{@render result('delete')}
	</SettingsSection>
</div>
