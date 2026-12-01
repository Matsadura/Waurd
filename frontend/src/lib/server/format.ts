import { PUBLIC_BACKEND_URL } from '$app/env/public';

export function avatarSrc(url: string | null): string | null {
	return url?.startsWith('/') ? `${PUBLIC_BACKEND_URL}${url}` : url;
}

export function formatDate(value: string): string {
	return new Date(value).toLocaleDateString('en-US', {
		month: 'short',
		day: 'numeric',
		year: 'numeric'
	});
}
