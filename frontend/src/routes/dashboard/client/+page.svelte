<script lang="ts">
    import type { PageData } from './$types';
    import { loadStripe } from '@stripe/stripe-js';
    import { onMount } from 'svelte';
    import { getToken } from 'svelte-clerk/client';

    export let data: PageData;

    let stripe: any;
    let amount = 1000; // default to $10.00

    onMount(async () => {
        // I need to add the VITE_STRIPE_PUBLIC_KEY to the .env file
        stripe = await loadStripe(import.meta.env.VITE_STRIPE_PUBLIC_KEY);
    });

    async function addFunds() {
        const token = await getToken();
        const res = await fetch('/api/client/deposit', {
            method: 'POST',
            headers: {
                'Content-Type': 'application/json',
                'Authorization': `Bearer ${token}`
            },
            body: JSON.stringify({ amount })
        });

        if (res.ok) {
            const session = await res.json();
            await stripe.redirectToCheckout({ sessionId: session.id });
        } else {
            alert('Failed to start deposit session.');
        }
    }
</script>

<div class="p-8">
    <h1 class="text-2xl font-bold">Client Dashboard</h1>
    {#if data.user}
        <div class="mt-4">
            <p class="text-lg">Welcome, {data.user.name}!</p>
            <p class="text-xl font-bold">Balance: ${data.user.client_profile?.balance.toFixed(2) || '0.00'}</p>
        </div>

        <div class="mt-8">
            <h2 class="text-xl font-bold">Add Funds</h2>
            <div class="flex gap-2 mt-2">
                <input type="number" bind:value={amount} step="100" min="500" class="border p-2" />
                <button on:click={addFunds} class="bg-blue-500 text-white px-4 py-2 rounded">
                    Add ${ (amount / 100).toFixed(2) }
                </button>
            </div>
            <p class="text-sm text-gray-500">Amount is in cents. Minimum is $5.00.</p>
        </div>
    {:else if data.error}
        <p class="text-red-500">{data.error}</p>
    {/if}
</div>
