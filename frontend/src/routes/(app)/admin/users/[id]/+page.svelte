<script lang="ts">
	import FormField from '#lib/components/auth/FormField.svelte';
	import SettingsSection from '#lib/components/settings/SettingsSection.svelte';
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import Presence from '#lib/components/ui/Presence.svelte';
	import Stat from '#lib/components/ui/Stat.svelte';
	import type { ActionData, PageData } from './$types';

	let { data, form }: { data: PageData; form: ActionData | null } = $props();

	// After a failed save the form shows what was typed, otherwise the saved values
	let username = $derived(form?.values?.username ?? data.player.username);
	let email = $derived(form?.values?.email ?? data.player.email);
	let confirm = $state('');
</script>

<svelte:head>
	<title>{data.player.username} · Admin</title>
</svelte:head>

<div class="mx-auto w-full max-w-4xl px-3 py-6 font-body text-bone sm:px-4">
	<Frame class="fade-in">
		<header class="flex flex-wrap items-center justify-between gap-x-8 gap-y-5">
			<div class="flex min-w-0 items-center gap-5">
				<Avatar
					name={data.player.username}
					src={data.player.avatarUrl}
					alt=""
					class="size-16 shrink-0 sm:size-20 sm:text-4xl"
				/>

				<div class="min-w-0">
					<h1 class="text-2xl wrap-break-word sm:text-3xl">
						{data.player.username}
						{#if data.isSelf}
							<span class="text-lg text-ash">(you)</span>
						{/if}
					</h1>
					<p class="text-lg text-ash">
						{data.player.gameMaster ? 'Game master' : 'Player'} · Level {data.player.level}
					</p>
				</div>
			</div>

			<Button href="/admin" outline variant="secondary" size="sm">Back to players</Button>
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
			</SettingsSection>

			<Divider />

			<SettingsSection title="Profile" description="Fix a name or an address.">
				<form method="POST" action="?/updateProfile" class="flex flex-col gap-5">
					<input type="hidden" name="current-username" value={data.player.username} />
					<input type="hidden" name="current-email" value={data.player.email} />

					<FormField label="Username" name="username" autocomplete="off" bind:value={username} />
					<FormField
						label="Email"
						name="email"
						type="email"
						autocomplete="off"
						bind:value={email}
					/>

					<div>
						<Button type="submit">Save changes</Button>
					</div>

					{#if form?.section === 'profile'}
						{#if form.error}
							<Notice>{form.error}</Notice>
						{:else if form.message}
							<Notice variant="success">{form.message}</Notice>
						{/if}
					{/if}
				</form>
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

				{#if form?.section === 'avatar'}
					{#if form.error}
						<Notice class="mt-3">{form.error}</Notice>
					{:else if form.message}
						<Notice variant="success" class="mt-3">{form.message}</Notice>
					{/if}
				{/if}
			</SettingsSection>

			<Divider />

			<SettingsSection title="Role" description="Game masters can open this page.">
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
						<input
							type="hidden"
							name="role"
							value={data.player.gameMaster ? 'USER' : 'GAME_MASTER'}
						/>
						<Button
							type="submit"
							outline={data.player.gameMaster}
							variant={data.player.gameMaster ? 'secondary' : 'warning'}
						>
							{data.player.gameMaster ? 'Make regular player' : 'Make game master'}
						</Button>
					</form>
				{/if}

				{#if form?.section === 'role'}
					{#if form.error}
						<Notice class="mt-4">{form.error}</Notice>
					{:else if form.message}
						<Notice variant="success" class="mt-4">{form.message}</Notice>
					{/if}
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
							everywhere. This cannot be undone.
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
							<Button
								type="submit"
								variant="danger"
								disabled={confirm.trim() !== data.player.username}
							>
								Delete player
							</Button>
						</div>

						{#if form?.section === 'delete' && form.error}
							<Notice>{form.error}</Notice>
						{/if}
					</form>
				{/if}
			</SettingsSection>
		</div>
	</Frame>
</div>
