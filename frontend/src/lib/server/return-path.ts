import type { Cookies } from '@sveltejs/kit';

// Where a signed-out player was heading. A cookie, not a query parameter,
// so it survives the 2FA step and the Google round trip.
const RETURN_COOKIE = 'return_to';

export function rememberReturnPath(cookies: Cookies, url: URL) {
	cookies.set(RETURN_COOKIE, url.pathname + url.search, {
		path: '/',
		httpOnly: true,
		sameSite: 'lax',
		maxAge: 600
	});
}

// Read once, then forget it. Only paths on this site: '//evil.com' would leave it.
export function takeReturnPath(cookies: Cookies): string {
	const path = cookies.get(RETURN_COOKIE);
	cookies.delete(RETURN_COOKIE, { path: '/' });
	return path?.startsWith('/') && !path.startsWith('//') ? path : '/play';
}
