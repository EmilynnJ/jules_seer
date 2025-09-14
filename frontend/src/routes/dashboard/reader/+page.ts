import type { PageLoad } from './$types';
import { getToken } from 'svelte-clerk/client';

export const load: PageLoad = async ({ fetch }) => {
    const token = await getToken();

    const [userRes, sessionsRes] = await Promise.all([
        fetch('/api/users/me', {
            headers: { 'Authorization': `Bearer ${token}` }
        }),
        fetch('/api/readers/pending-sessions', {
            headers: { 'Authorization': `Bearer ${token}` }
        })
    ]);

    if (!userRes.ok) {
        return { user: null, pendingSessions: [], error: "Could not load user data." };
    }

    const user = await userRes.json();
    const pendingSessions = sessionsRes.ok ? await sessionsRes.json() : [];

    return {
        user,
        pendingSessions
    };
};
