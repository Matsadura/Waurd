<script lang="ts">
	import Avatar from '#lib/components/ui/Avatar.svelte';
	import Button from '#lib/components/ui/Button.svelte';
	import Divider from '#lib/components/ui/Divider.svelte';
	import Frame from '#lib/components/ui/Frame.svelte';
	import Notice from '#lib/components/ui/Notice.svelte';
	import Presence from '#lib/components/ui/Presence.svelte';
	import Row from '#lib/components/ui/Row.svelte';
	import type { PageData } from './$types';

	let { data }: { data: PageData } = $props();

	const pageNumbers = $derived.by(() => {
		const count = Math.min(5, data.pages);
		const start = Math.max(1, Math.min(data.page - 2, data.pages - count + 1));

		return Array.from({ length: count }, (_, i) => start + i);
	});

	function pageHref(page: number): string {
		const params = new URLSearchParams({ page: String(page) });

		if (data.query) {
			params.set('q', data.query);
		}

		return `/admin?${params.toString()}`;
	}
</script>

<svelte:head>
	<title>Admin</title>
</svelte:head>

<div class="mx-auto w-full max-w-5xl px-3 py-6 font-body text-bone sm:px-4">
	<Frame class="fade-in">
		<header class="flex flex-wrap items-center justify-between gap-x-8 gap-y-3">
			<div>
				<h1 class="text-3xl sm:text-4xl">Game master</h1>
				<p class="text-lg text-ash italic">Keep watch over every player in the realm.</p>
			</div>
		</header>

		<Divider class="my-6" />

		{#if data.deleted}
			<Notice variant="success" class="mb-4">{data.deleted} was deleted.</Notice>
		{/if}

		<section aria-labelledby="players">
			<h2 id="players" class="font-display text-2xl">
				Players <span class="text-lg text-ash">({data.total})</span>
			</h2>

			<form method="GET" action="/admin" class="mt-4 flex flex-wrap items-end gap-3">
				<input
					type="search"
					name="q"
					value={data.query}
					maxlength="255"
					aria-label="Search players by username or email"
					class="field w-full max-w-sm"
					placeholder="Search by username or email..."
					autocomplete="off"
				/>

				<Button type="submit" outline>Search</Button>

				{#if data.query}
					<a href="/admin" class="text-ash underline hover:text-bone">Clear</a>
				{/if}
			</form>

			{#if data.users.length}
				<ul class="mt-4 divide-y divide-bronze/20">
					{#each data.users as user (user.id)}
						<li>
							<Row
								href="/admin/users/{user.id}"
								title={user.username}
								note={user.gameMaster ? 'Game master' : undefined}
							>
								{#snippet lead()}
									<Avatar
										name={user.username}
										src={user.avatarUrl}
										alt=""
										class="size-12 shrink-0 text-xl"
									/>
								{/snippet}

								{#snippet subtitle()}
									<span class="block truncate">{user.email}</span>
									<Presence online={user.online} lastSeen={user.lastSeen} />
								{/snippet}

								<span class="row-sub hidden text-base sm:block">
									{user.google ? 'Google' : 'Email'} sign-in{user.twoFactor ? ' · 2FA' : ''}
								</span>
								<span class="row-sub hidden text-base italic sm:block">
									Joined {user.joined}
								</span>
							</Row>
						</li>
					{/each}
				</ul>
			{:else if data.query}
				<p class="mt-6 text-ash italic">No players found matching "{data.query}".</p>
			{:else}
				<p class="mt-6 text-ash italic">No players have joined yet.</p>
			{/if}

			{#if data.pages > 1}
				<nav
					aria-label="Players pagination"
					class="mt-6 flex flex-wrap items-center justify-center gap-2 text-sm"
				>
					{#if data.page > 1}
						<a href={pageHref(1)} class="text-ash hover:text-bone">First</a>
						<a href={pageHref(data.page - 1)} class="text-ash hover:text-bone">Previous</a>
					{:else}
						<span class="text-ash/40">First</span>
						<span class="text-ash/40">Previous</span>
					{/if}

					{#each pageNumbers as number}
						<a
							href={pageHref(number)}
							aria-current={number === data.page ? 'page' : undefined}
							class={[
								'rounded border px-3 py-1',
								number === data.page
									? 'border-bronze text-bone'
									: 'border-bronze/20 text-ash hover:border-bronze hover:text-bone'
							]}
						>
							{number}
						</a>
					{/each}

					{#if data.page < data.pages}
						<a href={pageHref(data.page + 1)} class="text-ash hover:text-bone">Next</a>
						<a href={pageHref(data.pages)} class="text-ash hover:text-bone">Last</a>
					{:else}
						<span class="text-ash/40">Next</span>
						<span class="text-ash/40">Last</span>
					{/if}
				</nav>
			{/if}
		</section>
	</Frame>
</div>
