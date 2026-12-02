/// <reference types="unplugin-icons/types/svelte" />

// See https://svelte.dev/docs/kit/types#app.d.ts
// for information about these interfaces
declare global {
	namespace App {
		// interface Error {}
		// interface Locals {}
		// interface PageData {}
		// interface PageState {}
		// interface Platform {}
		interface User {
			id: string;
			username: string;
			email: string;
			avatar_url: string | null;
			xp: number;
			level: number;
			xp_into_level: number;
			xp_for_next_level: number;
			avatar_url: string | null;
			created_at: string;
			level: number;
			xp_into_level: number;
			xp_for_next_level: number;
			role: 'USER' | 'GAME_MASTER';
		}

		interface Locals {
			user: User | null;
		}
	}
}

export {};
