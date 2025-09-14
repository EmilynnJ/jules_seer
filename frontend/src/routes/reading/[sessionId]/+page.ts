import { getToken } from 'svelte-clerk/client';
import type { PageLoad } from './$types';

export const load: PageLoad = async ({ params, fetch }) => {
    const token = await getToken();
    const res = await fetch('/api/users/me', {
        headers: {
            'Authorization': `Bearer ${token}`
        }
    });

    if (!res.ok) {
        return { sessionId: params.sessionId, user: null };
    }

    const user = await res.json();

    return {
        sessionId: params.sessionId,
        currentUser: user
    };
};
