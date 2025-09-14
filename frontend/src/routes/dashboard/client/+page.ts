import type { PageLoad } from './$types';
import { getToken } from 'svelte-clerk/client';

export const load: PageLoad = async ({ fetch }) => {
    const token = await getToken();

    const res = await fetch('/api/users/me', {
        headers: {
            'Authorization': `Bearer ${token}`
        }
    });

    if (!res.ok) {
        return {
            user: null,
            error: "Could not load user data."
        }
    }

    const user = await res.json();

    return {
        user
    };
};
